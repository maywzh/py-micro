"""Client wrapper implementations for py-micro."""

from typing import Any, Callable, Awaitable, Optional
from abc import ABC, abstractmethod
from functools import wraps
import asyncio
import time
from .client import Client, Request, Response, Stream


# Type definitions
CallFunc = Callable[[Any, Request, Any], Awaitable[Response]]
CallWrapper = Callable[[CallFunc], CallFunc]
ClientWrapper = Callable[[Client], Client]
StreamWrapper = Callable[[Stream], Stream]


class WrappedClient(Client):
    """Client wrapper that delegates to another client."""
    
    def __init__(self, client: Client, wrappers: list[ClientWrapper] = None):
        """Initialize wrapped client.
        
        Args:
            client: The client to wrap
            wrappers: List of wrapper functions to apply
        """
        self._client = client
        if wrappers:
            for wrapper in wrappers:
                self._client = wrapper(self._client)
    
    async def init(self, **kwargs) -> None:
        """Initialize the wrapped client."""
        await self._client.init(**kwargs)
    
    def options(self) -> dict[str, Any]:
        """Get client options."""
        return self._client.options()
    
    def new_message(self, topic: str, body: Any = None, **kwargs):
        """Create a new message."""
        return self._client.new_message(topic, body, **kwargs)
    
    def new_request(self, service: str, method: str, body: Any = None, **kwargs):
        """Create a new request."""
        return self._client.new_request(service, method, body, **kwargs)
    
    async def call(self, service: str, method: str, request: Any = None, **kwargs) -> Response:
        """Call a service method."""
        return await self._client.call(service, method, request, **kwargs)
    
    async def stream(self, service: str, method: str, request: Any = None, **kwargs) -> Stream:
        """Create a stream to a service method."""
        return await self._client.stream(service, method, request, **kwargs)
    
    async def publish(self, topic: str, message: Any, **kwargs) -> None:
        """Publish a message."""
        await self._client.publish(topic, message, **kwargs)
    
    async def close(self) -> None:
        """Close the client."""
        await self._client.close()
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return f"wrapped({self._client.string()})"


class WrappedStream(Stream):
    """Stream wrapper that delegates to another stream."""
    
    def __init__(self, stream: Stream):
        """Initialize wrapped stream."""
        self._stream = stream
    
    async def send(self, message: Any) -> None:
        """Send a message to the stream."""
        await self._stream.send(message)
    
    async def recv(self) -> Any:
        """Receive a message from the stream."""
        return await self._stream.recv()
    
    async def close(self) -> None:
        """Close the stream."""
        await self._stream.close()


# Built-in wrappers

def logging_wrapper(logger: Any = None) -> ClientWrapper:
    """Create a logging wrapper for client calls.
    
    Args:
        logger: Logger instance to use
        
    Returns:
        Client wrapper function
    """
    def wrapper(client: Client) -> Client:
        class LoggingClient(WrappedClient):
            async def call(self, service: str, method: str, request: Any = None, **kwargs) -> Response:
                start_time = time.time()
                if logger:
                    logger.info(f"Calling {service}.{method}")
                
                try:
                    response = await super().call(service, method, request, **kwargs)
                    duration = time.time() - start_time
                    if logger:
                        logger.info(f"Call {service}.{method} completed in {duration:.3f}s")
                    return response
                except Exception as e:
                    duration = time.time() - start_time
                    if logger:
                        logger.error(f"Call {service}.{method} failed after {duration:.3f}s: {e}")
                    raise
        
        return LoggingClient(client)
    return wrapper


def metrics_wrapper(metrics_collector: Any = None) -> ClientWrapper:
    """Create a metrics wrapper for client calls.
    
    Args:
        metrics_collector: Metrics collector instance
        
    Returns:
        Client wrapper function
    """
    def wrapper(client: Client) -> Client:
        class MetricsClient(WrappedClient):
            async def call(self, service: str, method: str, request: Any = None, **kwargs) -> Response:
                start_time = time.time()
                
                try:
                    response = await super().call(service, method, request, **kwargs)
                    duration = time.time() - start_time
                    
                    if metrics_collector:
                        metrics_collector.record_call(
                            service=service,
                            method=method,
                            duration=duration,
                            status="success",
                            status_code=response.status_code
                        )
                    
                    return response
                except Exception as e:
                    duration = time.time() - start_time
                    
                    if metrics_collector:
                        metrics_collector.record_call(
                            service=service,
                            method=method,
                            duration=duration,
                            status="error",
                            error=str(e)
                        )
                    
                    raise
        
        return MetricsClient(client)
    return wrapper


def retry_wrapper(max_retries: int = 3, backoff_func: Callable[[int], float] = None) -> ClientWrapper:
    """Create a retry wrapper for client calls.
    
    Args:
        max_retries: Maximum number of retry attempts
        backoff_func: Function to calculate backoff delay
        
    Returns:
        Client wrapper function
    """
    if backoff_func is None:
        # Default exponential backoff
        backoff_func = lambda attempt: min(2 ** attempt, 60)
    
    def wrapper(client: Client) -> Client:
        class RetryClient(WrappedClient):
            async def call(self, service: str, method: str, request: Any = None, **kwargs) -> Response:
                last_error = None
                
                for attempt in range(max_retries + 1):
                    try:
                        return await super().call(service, method, request, **kwargs)
                    except Exception as e:
                        last_error = e
                        
                        # Don't retry on last attempt
                        if attempt == max_retries:
                            break
                        
                        # Calculate backoff delay
                        delay = backoff_func(attempt)
                        await asyncio.sleep(delay)
                
                # Re-raise the last error
                raise last_error
        
        return RetryClient(client)
    return wrapper


def timeout_wrapper(timeout_seconds: float) -> ClientWrapper:
    """Create a timeout wrapper for client calls.
    
    Args:
        timeout_seconds: Timeout in seconds
        
    Returns:
        Client wrapper function
    """
    def wrapper(client: Client) -> Client:
        class TimeoutClient(WrappedClient):
            async def call(self, service: str, method: str, request: Any = None, **kwargs) -> Response:
                try:
                    return await asyncio.wait_for(
                        super().call(service, method, request, **kwargs),
                        timeout=timeout_seconds
                    )
                except asyncio.TimeoutError:
                    raise TimeoutError(f"Call to {service}.{method} timed out after {timeout_seconds}s")
        
        return TimeoutClient(client)
    return wrapper


def circuit_breaker_wrapper(failure_threshold: int = 5, recovery_timeout: float = 60) -> ClientWrapper:
    """Create a circuit breaker wrapper for client calls.
    
    Args:
        failure_threshold: Number of failures before opening circuit
        recovery_timeout: Time to wait before attempting recovery
        
    Returns:
        Client wrapper function
    """
    def wrapper(client: Client) -> Client:
        class CircuitBreakerClient(WrappedClient):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self._failure_count = 0
                self._last_failure_time = 0
                self._state = "closed"  # closed, open, half-open
            
            async def call(self, service: str, method: str, request: Any = None, **kwargs) -> Response:
                current_time = time.time()
                
                # Check if circuit should transition from open to half-open
                if (self._state == "open" and 
                    current_time - self._last_failure_time > recovery_timeout):
                    self._state = "half-open"
                
                # Reject calls if circuit is open
                if self._state == "open":
                    raise Exception(f"Circuit breaker is open for {service}.{method}")
                
                try:
                    response = await super().call(service, method, request, **kwargs)
                    
                    # Reset on success
                    if self._state == "half-open":
                        self._state = "closed"
                        self._failure_count = 0
                    
                    return response
                    
                except Exception as e:
                    self._failure_count += 1
                    self._last_failure_time = current_time
                    
                    # Open circuit if threshold reached
                    if self._failure_count >= failure_threshold:
                        self._state = "open"
                    
                    raise
        
        return CircuitBreakerClient(client)
    return wrapper


def call_wrapper(wrapper_func: CallWrapper) -> ClientWrapper:
    """Convert a call wrapper to a client wrapper.
    
    Args:
        wrapper_func: Call wrapper function
        
    Returns:
        Client wrapper function
    """
    def client_wrapper(client: Client) -> Client:
        class CallWrappedClient(WrappedClient):
            async def call(self, service: str, method: str, request: Any = None, **kwargs) -> Response:
                # Create wrapped call function
                async def call_func(ctx: Any, req: Request, opts: Any) -> Response:
                    return await super(CallWrappedClient, self).call(service, method, request, **kwargs)
                
                # Apply wrapper
                wrapped_call = wrapper_func(call_func)
                
                # Create request object
                req = self.new_request(service, method, request, **kwargs)
                
                # Call wrapped function
                return await wrapped_call(None, req, None)
        
        return CallWrappedClient(client)
    return client_wrapper


__all__ = [
    'CallFunc', 'CallWrapper', 'ClientWrapper', 'StreamWrapper',
    'WrappedClient', 'WrappedStream',
    'logging_wrapper', 'metrics_wrapper', 'retry_wrapper', 'timeout_wrapper',
    'circuit_breaker_wrapper', 'call_wrapper'
]