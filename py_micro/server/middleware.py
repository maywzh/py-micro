"""Server middleware implementations for py-micro."""

from typing import Any, Dict, List, Optional, Callable, Awaitable
import time
import logging
import json
from .server_base import HandlerWrapper, Handler, Request, Response


class LoggingMiddleware(HandlerWrapper):
    """Logging middleware for request/response logging."""
    
    def __init__(self, logger: Optional[logging.Logger] = None, log_level: int = logging.INFO):
        """Initialize logging middleware."""
        self.logger = logger or logging.getLogger(__name__)
        self.log_level = log_level
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Log request and response."""
        start_time = time.time()
        
        # Log request
        self.logger.log(
            self.log_level,
            f"Request: {request.service}.{request.method} - {request.endpoint}"
        )
        
        try:
            # Execute handler
            response = await handler(request)
            
            # Log response
            duration = time.time() - start_time
            self.logger.log(
                self.log_level,
                f"Response: {request.service}.{request.method} - {response.status_code} - {duration:.3f}s"
            )
            
            return response
            
        except Exception as e:
            # Log error
            duration = time.time() - start_time
            self.logger.error(
                f"Error: {request.service}.{request.method} - {str(e)} - {duration:.3f}s"
            )
            raise


class MetricsMiddleware(HandlerWrapper):
    """Metrics middleware for collecting request metrics."""
    
    def __init__(self):
        """Initialize metrics middleware."""
        self.request_count = 0
        self.error_count = 0
        self.total_duration = 0.0
        self.method_stats: Dict[str, Dict[str, Any]] = {}
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Collect metrics for request."""
        start_time = time.time()
        method_key = f"{request.service}.{request.method}"
        
        # Initialize method stats if not exists
        if method_key not in self.method_stats:
            self.method_stats[method_key] = {
                "count": 0,
                "errors": 0,
                "total_duration": 0.0,
                "avg_duration": 0.0
            }
        
        self.request_count += 1
        self.method_stats[method_key]["count"] += 1
        
        try:
            # Execute handler
            response = await handler(request)
            
            # Update metrics
            duration = time.time() - start_time
            self.total_duration += duration
            self.method_stats[method_key]["total_duration"] += duration
            self.method_stats[method_key]["avg_duration"] = (
                self.method_stats[method_key]["total_duration"] / 
                self.method_stats[method_key]["count"]
            )
            
            return response
            
        except Exception as e:
            # Update error metrics
            duration = time.time() - start_time
            self.total_duration += duration
            self.error_count += 1
            self.method_stats[method_key]["errors"] += 1
            self.method_stats[method_key]["total_duration"] += duration
            self.method_stats[method_key]["avg_duration"] = (
                self.method_stats[method_key]["total_duration"] / 
                self.method_stats[method_key]["count"]
            )
            raise
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get collected metrics."""
        avg_duration = self.total_duration / self.request_count if self.request_count > 0 else 0.0
        
        return {
            "total_requests": self.request_count,
            "total_errors": self.error_count,
            "error_rate": self.error_count / self.request_count if self.request_count > 0 else 0.0,
            "avg_duration": avg_duration,
            "total_duration": self.total_duration,
            "method_stats": self.method_stats
        }


class AuthMiddleware(HandlerWrapper):
    """Authentication middleware."""
    
    def __init__(self, auth_func: Callable[[Request], Awaitable[bool]], skip_paths: Optional[List[str]] = None):
        """Initialize auth middleware."""
        self.auth_func = auth_func
        self.skip_paths = skip_paths or []
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Authenticate request."""
        # Skip authentication for certain paths
        if request.endpoint in self.skip_paths:
            return await handler(request)
        
        # Authenticate request
        if not await self.auth_func(request):
            return Response(
                status_code=401,
                body={"error": "Unauthorized"}
            )
        
        return await handler(request)


class RateLimitMiddleware(HandlerWrapper):
    """Rate limiting middleware."""
    
    def __init__(self, max_requests: int = 100, window_seconds: int = 60):
        """Initialize rate limit middleware."""
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: Dict[str, List[float]] = {}
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Apply rate limiting."""
        # Use client IP or service as key (simplified)
        client_key = request.headers.get("X-Forwarded-For", "unknown")
        current_time = time.time()
        
        # Initialize client requests if not exists
        if client_key not in self.requests:
            self.requests[client_key] = []
        
        # Clean old requests outside the window
        self.requests[client_key] = [
            req_time for req_time in self.requests[client_key]
            if current_time - req_time < self.window_seconds
        ]
        
        # Check rate limit
        if len(self.requests[client_key]) >= self.max_requests:
            return Response(
                status_code=429,
                body={"error": "Rate limit exceeded"}
            )
        
        # Add current request
        self.requests[client_key].append(current_time)
        
        return await handler(request)


class CorsMiddleware(HandlerWrapper):
    """CORS middleware."""
    
    def __init__(self, origins: List[str], methods: List[str], headers: List[str]):
        """Initialize CORS middleware."""
        self.origins = origins
        self.methods = methods
        self.headers = headers
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Add CORS headers."""
        response = await handler(request)
        
        # Add CORS headers
        origin = request.headers.get("Origin")
        if origin in self.origins or "*" in self.origins:
            response.headers["Access-Control-Allow-Origin"] = origin or "*"
            response.headers["Access-Control-Allow-Methods"] = ", ".join(self.methods)
            response.headers["Access-Control-Allow-Headers"] = ", ".join(self.headers)
            response.headers["Access-Control-Allow-Credentials"] = "true"
        
        return response


class ValidationMiddleware(HandlerWrapper):
    """Request validation middleware."""
    
    def __init__(self, validators: Dict[str, Callable[[Any], bool]]):
        """Initialize validation middleware."""
        self.validators = validators
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Validate request."""
        method_key = f"{request.service}.{request.method}"
        
        # Check if validator exists for this method
        if method_key in self.validators:
            validator = self.validators[method_key]
            
            # Validate request body
            if not validator(request.body):
                return Response(
                    status_code=400,
                    body={"error": "Invalid request data"}
                )
        
        return await handler(request)


class CompressionMiddleware(HandlerWrapper):
    """Response compression middleware."""
    
    def __init__(self, min_size: int = 1024, compression_level: int = 6):
        """Initialize compression middleware."""
        self.min_size = min_size
        self.compression_level = compression_level
    
    async def __call__(self, handler: Handler, request: Request) -> Response:
        """Compress response if applicable."""
        response = await handler(request)
        
        # Check if client accepts compression
        accept_encoding = request.headers.get("Accept-Encoding", "")
        if "gzip" not in accept_encoding:
            return response
        
        # Check response size
        if isinstance(response.body, (str, bytes)):
            body_size = len(response.body)
        else:
            body_size = len(json.dumps(response.body))
        
        if body_size < self.min_size:
            return response
        
        # Compress response (simplified - would need actual gzip implementation)
        response.headers["Content-Encoding"] = "gzip"
        response.headers["Vary"] = "Accept-Encoding"
        
        return response