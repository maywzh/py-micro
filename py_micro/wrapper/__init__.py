"""Wrapper module for py-micro."""

import asyncio
from typing import Any, Dict, List, Optional, Callable, Awaitable
from abc import ABC, abstractmethod
from ..server import Handler, Request, Response


class Wrapper(ABC):
    """Abstract wrapper interface."""
    
    @abstractmethod
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Wrap handler execution."""
        pass


class HandlerWrapper(Wrapper):
    """Handler wrapper implementation."""
    
    def __init__(self, wrapper_func: Callable[[Handler, Request], Awaitable[Response]]) -> None:
        """Initialize handler wrapper."""
        self.wrapper_func = wrapper_func
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Wrap handler execution."""
        return await self.wrapper_func(handler, request)


class ChainWrapper(Wrapper):
    """Chain multiple wrappers."""
    
    def __init__(self, *wrappers: Wrapper) -> None:
        """Initialize chain wrapper."""
        self.wrappers = list(wrappers)
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Execute wrappers in chain."""
        wrapped_handler = handler
        for wrapper in reversed(self.wrappers):
            async def wrapped(h: Handler, r: Request, w: Wrapper = wrapper) -> Response:
                return await w(h, r)
            wrapped_handler = wrapped
        
        return await wrapped_handler(handler, request)


# Common wrappers
class LoggingWrapper(Wrapper):
    """Logging wrapper."""
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Log request and response."""
        print(f"Request: {request.service}.{request.method}")
        try:
            response = await handler(request)
            print(f"Response: {response.status_code}")
            return response
        except Exception as e:
            print(f"Error: {e}")
            raise


class MetricsWrapper(Wrapper):
    """Metrics wrapper."""
    
    def __init__(self) -> None:
        """Initialize metrics wrapper."""
        self.request_count = 0
        self.error_count = 0
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Collect metrics."""
        self.request_count += 1
        try:
            response = await handler(request)
            if response.status_code >= 400:
                self.error_count += 1
            return response
        except Exception as e:
            self.error_count += 1
            raise
    
    def get_metrics(self) -> Dict[str, int]:
        """Get collected metrics."""
        return {
            "requests": self.request_count,
            "errors": self.error_count
        }


class AuthWrapper(Wrapper):
    """Authentication wrapper."""
    
    def __init__(self, auth_func: Callable[[Request], Awaitable[bool]]) -> None:
        """Initialize auth wrapper."""
        self.auth_func = auth_func
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Check authentication."""
        if await self.auth_func(request):
            return await handler(request)
        else:
            return Response(
                status_code=401,
                body={"error": "Unauthorized"}
            )


class ValidationWrapper(Wrapper):
    """Validation wrapper."""
    
    def __init__(self, validator: Callable[[Request], bool]) -> None:
        """Initialize validation wrapper."""
        self.validator = validator
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Validate request."""
        if self.validator(request):
            return await handler(request)
        else:
            return Response(
                status_code=400,
                body={"error": "Invalid request"}
            )


class RetryWrapper(Wrapper):
    """Retry wrapper."""
    
    def __init__(self, max_retries: int = 3, delay: float = 1.0) -> None:
        """Initialize retry wrapper."""
        self.max_retries = max_retries
        self.delay = delay
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Retry handler execution."""
        last_exception = None
        for attempt in range(self.max_retries + 1):
            try:
                return await handler(request)
            except Exception as e:
                last_exception = e
                if attempt < self.max_retries:
                    await asyncio.sleep(self.delay * (attempt + 1))
        
        return Response(
            status_code=500,
            body={"error": str(last_exception)}
        )


class TimeoutWrapper(Wrapper):
    """Timeout wrapper."""
    
    def __init__(self, timeout: float = 30.0) -> None:
        """Initialize timeout wrapper."""
        self.timeout = timeout
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Apply timeout to handler."""
        try:
            return await asyncio.wait_for(
                handler(request),
                timeout=self.timeout
            )
        except asyncio.TimeoutError:
            return Response(
                status_code=408,
                body={"error": "Request timeout"}
            )


# Utility functions
def new_wrapper(func: Callable[[Handler, Request], Awaitable[Response]]) -> Wrapper:
    """Create a new wrapper from function."""
    return HandlerWrapper(func)


def chain(*wrappers: Wrapper) -> ChainWrapper:
    """Create a chain of wrappers."""
    return ChainWrapper(*wrappers)


# Common wrapper chains
def default_chain() -> ChainWrapper:
    """Create default wrapper chain."""
    return chain(
        LoggingWrapper(),
        MetricsWrapper(),
        TimeoutWrapper()
    )


def secure_chain(auth_func: Callable[[Request], Awaitable[bool]]) -> ChainWrapper:
    """Create secure wrapper chain."""
    return chain(
        AuthWrapper(auth_func),
        LoggingWrapper(),
        MetricsWrapper(),
        TimeoutWrapper()
    )
