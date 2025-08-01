"""Server base module for py-micro framework.

This module provides the core server abstractions and base implementations.
"""

import asyncio
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable, Awaitable, Union, Set
from enum import Enum


class ServerState(Enum):
    """Server state enumeration."""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


@dataclass
class Request:
    """Server request model."""
    method: str
    path: str
    headers: Dict[str, str] = field(default_factory=dict)
    body: Optional[Union[str, bytes, Dict[str, Any]]] = None
    query_params: Dict[str, str] = field(default_factory=dict)
    path_params: Dict[str, str] = field(default_factory=dict)
    client_ip: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    request_id: Optional[str] = field(default_factory=lambda: str(uuid.uuid4()))
    
    def get_header(self, name: str, default: Optional[str] = None) -> Optional[str]:
        """Get header value by name (case-insensitive)."""
        name_lower = name.lower()
        for key, value in self.headers.items():
            if key.lower() == name_lower:
                return value
        return default
    
    def set_header(self, name: str, value: str) -> None:
        """Set header value."""
        self.headers[name] = value
    
    def has_header(self, name: str) -> bool:
        """Check if header exists."""
        return self.get_header(name) is not None
    
    def get_content_type(self) -> Optional[str]:
        """Get content type from headers."""
        return self.get_header("Content-Type")
    
    def is_json(self) -> bool:
        """Check if request content type is JSON."""
        content_type = self.get_content_type()
        return content_type is not None and "application/json" in content_type.lower()
    
    def get_json(self) -> Optional[Dict[str, Any]]:
        """Get JSON body if available."""
        if self.is_json() and isinstance(self.body, dict):
            return self.body
        return None


@dataclass
class Response:
    """Server response model."""
    status_code: int = 200
    body: Optional[Union[str, bytes, Dict[str, Any]]] = None
    headers: Dict[str, str] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    
    def get_header(self, name: str, default: Optional[str] = None) -> Optional[str]:
        """Get header value by name (case-insensitive)."""
        name_lower = name.lower()
        for key, value in self.headers.items():
            if key.lower() == name_lower:
                return value
        return default
    
    def set_header(self, name: str, value: str) -> None:
        """Set header value."""
        self.headers[name] = value
    
    def has_header(self, name: str) -> bool:
        """Check if header exists."""
        return self.get_header(name) is not None
    
    def set_json(self, data: Any) -> None:
        """Set JSON response body and content type."""
        import json
        self.body = json.dumps(data)
        self.set_header("Content-Type", "application/json")
    
    def set_text(self, text: str) -> None:
        """Set text response body and content type."""
        self.body = text
        self.set_header("Content-Type", "text/plain")
    
    def set_html(self, html: str) -> None:
        """Set HTML response body and content type."""
        self.body = html
        self.set_header("Content-Type", "text/html")


class ServerError(Exception):
    """Base server error."""
    pass


class ServerStartupError(ServerError):
    """Server startup error."""
    pass


class ServerShutdownError(ServerError):
    """Server shutdown error."""
    pass


class ServerConfigError(ServerError):
    """Server configuration error."""
    pass


class ServerMiddleware(ABC):
    """Abstract server middleware interface."""
    
    @abstractmethod
    async def process_request(self, request: Request) -> Optional[Request]:
        """Process incoming request.
        
        Args:
            request: The incoming request
            
        Returns:
            Modified request or None to stop processing
        """
        pass
    
    async def process_response(self, request: Request, response: Response) -> Response:
        """Process outgoing response.
        
        Args:
            request: The original request
            response: The response to process
            
        Returns:
            Modified response
        """
        return response
    
    async def process_exception(self, request: Request, exception: Exception) -> Optional[Response]:
        """Process exception that occurred during request handling.
        
        Args:
            request: The request that caused the exception
            exception: The exception that occurred
            
        Returns:
            Response to send or None to re-raise exception
        """
        return None


# Type aliases
Handler = Callable[[Request], Awaitable[Response]]
MiddlewareStack = List[ServerMiddleware]


class HandlerWrapper(ABC):
    """Abstract base class for handler wrappers."""
    
    @abstractmethod
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Wrap handler execution.
        
        Args:
            handler: The original handler
            request: The incoming request
            
        Returns:
            Response from the wrapped handler
        """
        pass


@dataclass
class ServerOptions:
    """Server configuration options."""
    host: str = "localhost"
    port: int = 8000
    max_connections: int = 1000
    request_timeout: float = 30.0
    keep_alive_timeout: float = 5.0
    max_request_size: int = 1024 * 1024  # 1MB
    enable_cors: bool = False
    cors_origins: List[str] = field(default_factory=list)
    enable_compression: bool = True
    compression_level: int = 6
    log_level: str = "INFO"
    access_log: bool = True
    debug: bool = False
    ssl_cert_path: Optional[str] = None
    ssl_key_path: Optional[str] = None
    workers: int = 1
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        if self.port < 1 or self.port > 65535:
            raise ServerConfigError(f"Invalid port: {self.port}")
        if self.max_connections < 1:
            raise ServerConfigError(f"Invalid max_connections: {self.max_connections}")
        if self.request_timeout <= 0:
            raise ServerConfigError(f"Invalid request_timeout: {self.request_timeout}")
        if self.compression_level < 0 or self.compression_level > 9:
            raise ServerConfigError(f"Invalid compression_level: {self.compression_level}")


@dataclass
class ServerStats:
    """Server statistics."""
    requests_total: int = 0
    requests_success: int = 0
    requests_error: int = 0
    requests_active: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    connections_total: int = 0
    connections_active: int = 0
    start_time: Optional[float] = None
    uptime: float = 0.0
    
    def get_success_rate(self) -> float:
        """Get request success rate."""
        if self.requests_total == 0:
            return 0.0
        return self.requests_success / self.requests_total
    
    def get_error_rate(self) -> float:
        """Get request error rate."""
        if self.requests_total == 0:
            return 0.0
        return self.requests_error / self.requests_total
    
    def update_uptime(self) -> None:
        """Update uptime based on start time."""
        if self.start_time is not None:
            self.uptime = time.time() - self.start_time


class Server(ABC):
    """Abstract server interface."""
    
    @abstractmethod
    async def start(self) -> None:
        """Start the server."""
        pass
    
    @abstractmethod
    async def stop(self) -> None:
        """Stop the server."""
        pass
    
    @abstractmethod
    async def restart(self) -> None:
        """Restart the server."""
        pass
    
    @abstractmethod
    def add_route(self, method: str, path: str, handler: Handler) -> None:
        """Add a route handler."""
        pass
    
    @abstractmethod
    def remove_route(self, method: str, path: str) -> None:
        """Remove a route handler."""
        pass
    
    @abstractmethod
    def add_middleware(self, middleware: ServerMiddleware) -> None:
        """Add middleware to the server."""
        pass
    
    @abstractmethod
    def remove_middleware(self, middleware: ServerMiddleware) -> None:
        """Remove middleware from the server."""
        pass
    
    @abstractmethod
    async def handle_request(self, request: Request) -> Response:
        """Handle an incoming request."""
        pass
    
    @abstractmethod
    def get_state(self) -> ServerState:
        """Get current server state."""
        pass
    
    @abstractmethod
    def get_stats(self) -> ServerStats:
        """Get server statistics."""
        pass
    
    @abstractmethod
    def get_options(self) -> ServerOptions:
        """Get server options."""
        pass


class BaseServer(Server):
    """Base server implementation providing common functionality."""
    
    def __init__(self, options: Optional[ServerOptions] = None):
        """Initialize base server.
        
        Args:
            options: Server configuration options
        """
        self.options = options or ServerOptions()
        self.state = ServerState.STOPPED
        self.stats = ServerStats()
        self.routes: Dict[str, Dict[str, Handler]] = {}
        self.middleware: MiddlewareStack = []
        self.logger = logging.getLogger(self.__class__.__name__)
        self._setup_logging()
    
    def _setup_logging(self) -> None:
        """Setup logging configuration."""
        level = getattr(logging, self.options.log_level.upper(), logging.INFO)
        self.logger.setLevel(level)
        
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
    
    def add_route(self, method: str, path: str, handler: Handler) -> None:
        """Add a route handler."""
        method = method.upper()
        if method not in self.routes:
            self.routes[method] = {}
        self.routes[method][path] = handler
        self.logger.info(f"Added route: {method} {path}")
    
    def remove_route(self, method: str, path: str) -> None:
        """Remove a route handler."""
        method = method.upper()
        if method in self.routes and path in self.routes[method]:
            del self.routes[method][path]
            self.logger.info(f"Removed route: {method} {path}")
    
    def add_middleware(self, middleware: ServerMiddleware) -> None:
        """Add middleware to the server."""
        self.middleware.append(middleware)
        self.logger.info(f"Added middleware: {middleware.__class__.__name__}")
    
    def remove_middleware(self, middleware: ServerMiddleware) -> None:
        """Remove middleware from the server."""
        if middleware in self.middleware:
            self.middleware.remove(middleware)
            self.logger.info(f"Removed middleware: {middleware.__class__.__name__}")
    
    async def _apply_middleware(self, request: Request) -> Optional[Request]:
        """Apply request middleware."""
        for middleware in self.middleware:
            try:
                request = await middleware.process_request(request)
                if request is None:
                    return None
            except Exception as e:
                self.logger.error(f"Middleware error in {middleware.__class__.__name__}: {e}")
                response = await middleware.process_exception(request, e)
                if response is not None:
                    return None
                raise
        return request
    
    async def _apply_response_middleware(self, request: Request, response: Response) -> Response:
        """Apply response middleware."""
        for middleware in reversed(self.middleware):
            try:
                response = await middleware.process_response(request, response)
            except Exception as e:
                self.logger.error(f"Response middleware error in {middleware.__class__.__name__}: {e}")
        return response
    
    async def _find_handler(self, request: Request) -> Optional[Handler]:
        """Find handler for request."""
        method_routes = self.routes.get(request.method.upper())
        if not method_routes:
            return None
        
        # Simple exact match for now
        return method_routes.get(request.path)
    
    async def handle_request(self, request: Request) -> Response:
        """Handle an incoming request."""
        self.stats.requests_total += 1
        self.stats.requests_active += 1
        
        try:
            # Apply request middleware
            processed_request = await self._apply_middleware(request)
            if processed_request is None:
                # Middleware stopped processing
                self.stats.requests_error += 1
                return Response(status_code=400, body="Request rejected by middleware")
            
            # Find and execute handler
            handler = await self._find_handler(processed_request)
            if handler is None:
                self.stats.requests_error += 1
                response = Response(status_code=404, body="Not Found")
            else:
                try:
                    response = await handler(processed_request)
                    self.stats.requests_success += 1
                except Exception as e:
                    self.logger.error(f"Handler error: {e}")
                    self.stats.requests_error += 1
                    
                    # Try middleware exception handling
                    for middleware in self.middleware:
                        try:
                            middleware_response = await middleware.process_exception(processed_request, e)
                            if middleware_response is not None:
                                response = middleware_response
                                break
                        except Exception:
                            pass
                    else:
                        response = Response(status_code=500, body="Internal Server Error")
            
            # Apply response middleware
            response = await self._apply_response_middleware(processed_request, response)
            return response
            
        except Exception as e:
            self.logger.error(f"Unexpected error handling request: {e}")
            self.stats.requests_error += 1
            return Response(status_code=500, body="Internal Server Error")
        finally:
            self.stats.requests_active -= 1
    
    async def start(self) -> None:
        """Start the server."""
        if self.state != ServerState.STOPPED:
            raise ServerStartupError(f"Cannot start server in state: {self.state}")
        
        self.state = ServerState.STARTING
        self.stats.start_time = time.time()
        self.logger.info(f"Starting server on {self.options.host}:{self.options.port}")
        self.state = ServerState.RUNNING
    
    async def stop(self) -> None:
        """Stop the server."""
        if self.state != ServerState.RUNNING:
            raise ServerShutdownError(f"Cannot stop server in state: {self.state}")
        
        self.state = ServerState.STOPPING
        self.logger.info("Stopping server")
        self.state = ServerState.STOPPED
    
    async def restart(self) -> None:
        """Restart the server."""
        await self.stop()
        await self.start()
    
    def get_state(self) -> ServerState:
        """Get current server state."""
        return self.state
    
    def get_stats(self) -> ServerStats:
        """Get server statistics."""
        self.stats.update_uptime()
        return self.stats
    
    def get_options(self) -> ServerOptions:
         """Get server options."""
         return self.options


# Utility functions
def create_request(
    method: str,
    path: str,
    headers: Optional[Dict[str, str]] = None,
    body: Optional[Union[str, bytes, Dict[str, Any]]] = None,
    query_params: Optional[Dict[str, str]] = None,
    path_params: Optional[Dict[str, str]] = None,
    client_ip: Optional[str] = None
) -> Request:
    """Create a new request instance.
    
    Args:
        method: HTTP method
        path: Request path
        headers: Request headers
        body: Request body
        query_params: Query parameters
        path_params: Path parameters
        client_ip: Client IP address
        
    Returns:
        New request instance
    """
    return Request(
        method=method,
        path=path,
        headers=headers or {},
        body=body,
        query_params=query_params or {},
        path_params=path_params or {},
        client_ip=client_ip
    )


def create_response(
    status_code: int = 200,
    body: Optional[Union[str, bytes, Dict[str, Any]]] = None,
    headers: Optional[Dict[str, str]] = None
) -> Response:
    """Create a new response instance.
    
    Args:
        status_code: HTTP status code
        body: Response body
        headers: Response headers
        
    Returns:
        New response instance
    """
    return Response(
        status_code=status_code,
        body=body,
        headers=headers or {}
    )


def create_json_response(
    data: Any,
    status_code: int = 200,
    headers: Optional[Dict[str, str]] = None
) -> Response:
    """Create a JSON response.
    
    Args:
        data: Data to serialize as JSON
        status_code: HTTP status code
        headers: Additional headers
        
    Returns:
        JSON response
    """
    response = create_response(status_code=status_code, headers=headers)
    response.set_json(data)
    return response


def create_text_response(
    text: str,
    status_code: int = 200,
    headers: Optional[Dict[str, str]] = None
) -> Response:
    """Create a text response.
    
    Args:
        text: Text content
        status_code: HTTP status code
        headers: Additional headers
        
    Returns:
        Text response
    """
    response = create_response(status_code=status_code, headers=headers)
    response.set_text(text)
    return response


def create_html_response(
    html: str,
    status_code: int = 200,
    headers: Optional[Dict[str, str]] = None
) -> Response:
    """Create an HTML response.
    
    Args:
        html: HTML content
        status_code: HTTP status code
        headers: Additional headers
        
    Returns:
        HTML response
    """
    response = create_response(status_code=status_code, headers=headers)
    response.set_html(html)
    return response


def create_error_response(
    message: str,
    status_code: int = 500,
    error_code: Optional[str] = None,
    headers: Optional[Dict[str, str]] = None
) -> Response:
    """Create an error response.
    
    Args:
        message: Error message
        status_code: HTTP status code
        error_code: Optional error code
        headers: Additional headers
        
    Returns:
        Error response
    """
    error_data = {"error": message}
    if error_code:
        error_data["code"] = error_code
    
    return create_json_response(
        error_data,
        status_code=status_code,
        headers=headers
    )


def create_server_options(
    host: str = "localhost",
    port: int = 8000,
    **kwargs
) -> ServerOptions:
    """Create server options with defaults.
    
    Args:
        host: Server host
        port: Server port
        **kwargs: Additional options
        
    Returns:
        Server options instance
    """
    return ServerOptions(host=host, port=port, **kwargs)


# Export list
__all__ = [
    # Enums
    "ServerState",
    
    # Data models
    "Request",
    "Response",
    "ServerOptions",
    "ServerStats",
    
    # Exceptions
    "ServerError",
    "ServerStartupError",
    "ServerShutdownError",
    "ServerConfigError",
    
    # Abstract classes
    "ServerMiddleware",
    "Server",
    
    # Concrete classes
    "BaseServer",
    
    # Type aliases
    "Handler",
    "MiddlewareStack",
    
    # Utility functions
    "create_request",
    "create_response",
    "create_json_response",
    "create_text_response",
    "create_html_response",
    "create_error_response",
    "create_server_options",
]


# Factory functions
def new_request(
    service: str,
    method: str,
    endpoint: str,
    body: Any = None,
    headers: Optional[Dict[str, str]] = None,
    metadata: Optional[Dict[str, Any]] = None,
    request_id: Optional[str] = None
) -> Request:
    """Create a new request."""
    return Request(
        service=service,
        method=method,
        endpoint=endpoint,
        body=body,
        headers=headers or {},
        metadata=metadata or {},
        request_id=request_id
    )


def new_response(
    status_code: int = 200,
    body: Any = None,
    headers: Optional[Dict[str, str]] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> Response:
    """Create a new response."""
    return Response(
        status_code=status_code,
        body=body,
        headers=headers or {},
        metadata=metadata or {}
    )


def new_error_response(
    status_code: int,
    error: str,
    details: Optional[Dict[str, Any]] = None
) -> Response:
    """Create a new error response."""
    body = {"error": error}
    if details:
        body.update(details)
    
    return Response(
        status_code=status_code,
        body=body
    )


# Export list
__all__ = [
    "Handler",
    "Request",
    "Response", 
    "HandlerWrapper",
    "Server",
    "BaseServer",
    "new_request",
    "new_response",
    "new_error_response"
]