"""Server middleware implementations for py-micro.

This module provides various middleware implementations for servers,
including logging, metrics, authentication, rate limiting, and more.
"""

import time
import json
import gzip
import logging
from typing import Any, Dict, List, Optional, Callable, Awaitable, Union
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from collections import defaultdict, deque
from functools import wraps
import asyncio
import hashlib
import uuid

from .server_base import Request, Response, ServerMiddleware


@dataclass
class MiddlewareConfig:
    """Base configuration for middleware."""
    enabled: bool = True
    priority: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


class LoggingMiddleware(ServerMiddleware):
    """Logging middleware for request/response logging."""
    
    def __init__(
        self,
        logger: Optional[logging.Logger] = None,
        log_level: int = logging.INFO,
        include_body: bool = False,
        include_headers: bool = False,
        max_body_size: int = 1024
    ):
        """Initialize logging middleware."""
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self.log_level = log_level
        self.include_body = include_body
        self.include_headers = include_headers
        self.max_body_size = max_body_size
    
    async def process_request(self, request: Request) -> Optional[Request]:
        """Log incoming request."""
        request_id = request.request_id or str(uuid.uuid4())
        request.request_id = request_id
        
        log_data = {
            "request_id": request_id,
            "method": request.method,
            "path": request.path,
            "remote_addr": getattr(request, 'remote_addr', 'unknown')
        }
        
        if self.include_headers:
            log_data["headers"] = dict(request.headers)
        
        if self.include_body and request.body:
            body_str = str(request.body)[:self.max_body_size]
            if len(str(request.body)) > self.max_body_size:
                body_str += "..."
            log_data["body"] = body_str
        
        self.logger.log(
            self.log_level,
            f"Request: {json.dumps(log_data, default=str)}"
        )
        
        return request
    
    async def process_response(self, request: Request, response: Response) -> Response:
        """Log outgoing response."""
        request_id = getattr(request, 'request_id', 'unknown')
        duration = getattr(request, '_start_time', None)
        if duration:
            duration = time.time() - duration
        
        log_data = {
            "request_id": request_id,
            "status_code": response.status_code,
            "duration": f"{duration:.3f}s" if duration else "unknown"
        }
        
        if self.include_headers:
            log_data["headers"] = dict(response.headers)
        
        if self.include_body and response.body:
            body_str = str(response.body)[:self.max_body_size]
            if len(str(response.body)) > self.max_body_size:
                body_str += "..."
            log_data["body"] = body_str
        
        self.logger.log(
            self.log_level,
            f"Response: {json.dumps(log_data, default=str)}"
        )
        
        return response
    
    async def process_exception(self, request: Request, exception: Exception) -> Optional[Response]:
        """Log exception."""
        request_id = getattr(request, 'request_id', 'unknown')
        duration = getattr(request, '_start_time', None)
        if duration:
            duration = time.time() - duration
        
        self.logger.error(
            f"Exception [{request_id}]: {exception.__class__.__name__}: {exception} "
            f"(duration: {duration:.3f}s)" if duration else f"Exception [{request_id}]: {exception.__class__.__name__}: {exception}"
        )
        
        return None


class MetricsMiddleware(ServerMiddleware):
    """Metrics middleware for collecting request metrics."""
    
    def __init__(self, max_response_times: int = 1000):
        """Initialize metrics middleware."""
        self.max_response_times = max_response_times
        self.metrics = {
            "requests_total": 0,
            "requests_by_method": defaultdict(int),
            "requests_by_path": defaultdict(int),
            "requests_by_status": defaultdict(int),
            "response_times": deque(maxlen=max_response_times),
            "errors_total": 0,
            "active_requests": 0
        }
        self._lock = asyncio.Lock()
    
    async def process_request(self, request: Request) -> Optional[Request]:
        """Start metrics collection for request."""
        request._start_time = time.time()
        
        async with self._lock:
            self.metrics["requests_total"] += 1
            self.metrics["active_requests"] += 1
            self.metrics["requests_by_method"][request.method] += 1
            self.metrics["requests_by_path"][request.path] += 1
        
        return request
    
    async def process_response(self, request: Request, response: Response) -> Response:
        """Collect metrics for successful response."""
        duration = time.time() - getattr(request, '_start_time', time.time())
        
        async with self._lock:
            self.metrics["active_requests"] -= 1
            self.metrics["requests_by_status"][response.status_code] += 1
            self.metrics["response_times"].append(duration)
            
            if response.status_code >= 400:
                self.metrics["errors_total"] += 1
        
        return response
    
    async def process_exception(self, request: Request, exception: Exception) -> Optional[Response]:
        """Collect metrics for exception."""
        async with self._lock:
            self.metrics["active_requests"] -= 1
            self.metrics["errors_total"] += 1
            self.metrics["requests_by_status"][500] += 1
        
        return None
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get collected metrics."""
        metrics = {
            "requests_total": self.metrics["requests_total"],
            "requests_by_method": dict(self.metrics["requests_by_method"]),
            "requests_by_path": dict(self.metrics["requests_by_path"]),
            "requests_by_status": dict(self.metrics["requests_by_status"]),
            "errors_total": self.metrics["errors_total"],
            "active_requests": self.metrics["active_requests"]
        }
        
        # Calculate response time statistics
        if self.metrics["response_times"]:
            response_times = list(self.metrics["response_times"])
            metrics["avg_response_time"] = sum(response_times) / len(response_times)
            metrics["min_response_time"] = min(response_times)
            metrics["max_response_time"] = max(response_times)
            metrics["p50_response_time"] = self._percentile(response_times, 50)
            metrics["p95_response_time"] = self._percentile(response_times, 95)
            metrics["p99_response_time"] = self._percentile(response_times, 99)
        else:
            metrics.update({
                "avg_response_time": 0,
                "min_response_time": 0,
                "max_response_time": 0,
                "p50_response_time": 0,
                "p95_response_time": 0,
                "p99_response_time": 0
            })
        
        return metrics
    
    def _percentile(self, data: List[float], percentile: int) -> float:
        """Calculate percentile of data."""
        if not data:
            return 0.0
        
        sorted_data = sorted(data)
        index = (percentile / 100) * (len(sorted_data) - 1)
        
        if index.is_integer():
            return sorted_data[int(index)]
        else:
            lower = sorted_data[int(index)]
            upper = sorted_data[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))


class CorsMiddleware(ServerMiddleware):
    """CORS middleware for handling cross-origin requests."""
    
    def __init__(
        self,
        origins: List[str] = None,
        methods: List[str] = None,
        headers: List[str] = None,
        credentials: bool = False,
        max_age: int = 86400,
        expose_headers: List[str] = None
    ):
        """Initialize CORS middleware."""
        self.origins = set(origins or ["*"])
        self.methods = set(methods or ["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"])
        self.headers = set(headers or ["Content-Type", "Authorization", "X-Requested-With"])
        self.expose_headers = set(expose_headers or [])
        self.credentials = credentials
        self.max_age = max_age
    
    async def process_request(self, request: Request) -> Optional[Request]:
        """Process CORS preflight request."""
        if request.method.upper() == "OPTIONS":
            # This is a preflight request
            request._is_preflight = True
        return request
    
    async def process_response(self, request: Request, response: Response) -> Response:
        """Add CORS headers to response."""
        origin = request.get_header("Origin")
        
        # Handle preflight request
        if getattr(request, '_is_preflight', False):
            response = Response(status_code=200)
        
        # Add CORS headers
        if origin:
            if "*" in self.origins:
                if self.credentials:
                    # Cannot use * with credentials
                    response.set_header("Access-Control-Allow-Origin", origin)
                else:
                    response.set_header("Access-Control-Allow-Origin", "*")
            elif origin in self.origins:
                response.set_header("Access-Control-Allow-Origin", origin)
        
        response.set_header("Access-Control-Allow-Methods", ", ".join(self.methods))
        response.set_header("Access-Control-Allow-Headers", ", ".join(self.headers))
        response.set_header("Access-Control-Max-Age", str(self.max_age))
        
        if self.expose_headers:
            response.set_header("Access-Control-Expose-Headers", ", ".join(self.expose_headers))
        
        if self.credentials:
            response.set_header("Access-Control-Allow-Credentials", "true")
        
        # Add Vary header for proper caching
        response.set_header("Vary", "Origin")
        
        return response


class RateLimitMiddleware(ServerMiddleware):
    """Rate limiting middleware."""
    
    def __init__(
        self,
        max_requests: int = 100,
        window_seconds: int = 60,
        key_func: Optional[Callable[[Request], str]] = None,
        skip_successful_requests: bool = False
    ):
        """Initialize rate limit middleware."""
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.key_func = key_func or self._default_key_func
        self.skip_successful_requests = skip_successful_requests
        self.requests: Dict[str, deque] = defaultdict(lambda: deque())
        self._lock = asyncio.Lock()
    
    def _default_key_func(self, request: Request) -> str:
        """Default key function using client IP."""
        return getattr(request, 'remote_addr', 'unknown')
    
    async def process_request(self, request: Request) -> Optional[Request]:
        """Apply rate limiting."""
        client_id = self.key_func(request)
        current_time = time.time()
        
        async with self._lock:
            # Clean old requests
            client_requests = self.requests[client_id]
            while client_requests and current_time - client_requests[0] >= self.window_seconds:
                client_requests.popleft()
            
            # Check rate limit
            if len(client_requests) >= self.max_requests:
                # Return rate limit response
                from .server_base import Response
                return None  # Will be handled by process_exception
            
            # Add current request
            client_requests.append(current_time)
        
        return request
    
    async def process_response(self, request: Request, response: Response) -> Response:
        """Process response for rate limiting."""
        if self.skip_successful_requests and 200 <= response.status_code < 300:
            # Remove the request from rate limit if successful
            client_id = self.key_func(request)
            async with self._lock:
                client_requests = self.requests[client_id]
                if client_requests:
                    client_requests.pop()
        
        return response


class AuthMiddleware(ServerMiddleware):
    """Authentication middleware."""
    
    def __init__(
        self,
        auth_func: Callable[[Request], Awaitable[bool]],
        skip_paths: List[str] = None,
        auth_header: str = "Authorization",
        realm: str = "Protected"
    ):
        """Initialize auth middleware."""
        self.auth_func = auth_func
        self.skip_paths = set(skip_paths or [])
        self.auth_header = auth_header
        self.realm = realm
    
    async def process_request(self, request: Request) -> Optional[Request]:
        """Apply authentication."""
        # Skip authentication for certain paths
        if request.path in self.skip_paths:
            return request
        
        # Check authentication
        try:
            is_authenticated = await self.auth_func(request)
            if not is_authenticated:
                return None  # Will trigger 401 response
        except Exception as e:
            logging.error(f"Authentication error: {e}")
            return None
        
        return request
    
    async def process_exception(self, request: Request, exception: Exception) -> Optional[Response]:
        """Handle authentication failures."""
        if request.path not in self.skip_paths:
            return Response(
                status_code=401,
                body={"error": "Authentication required"},
                headers={"WWW-Authenticate": f'Bearer realm="{self.realm}"'}
            )
        return None


class TimeoutMiddleware(ServerMiddleware):
    """Timeout middleware for request handling."""
    
    def __init__(self, timeout_seconds: float = 30.0):
        """Initialize timeout middleware."""
        self.timeout_seconds = timeout_seconds
    
    async def process_request(self, request: Request) -> Optional[Request]:
        """Set timeout for request."""
        request._timeout = self.timeout_seconds
        return request


class RequestIdMiddleware(ServerMiddleware):
    """Request ID middleware for adding unique request identifiers."""
    
    def __init__(self, header_name: str = "X-Request-ID", generator: Optional[Callable[[], str]] = None):
        """Initialize request ID middleware."""
        self.header_name = header_name
        self.generator = generator or (lambda: str(uuid.uuid4()))
    
    async def process_request(self, request: Request) -> Optional[Request]:
        """Add request ID to request."""
        # Generate or use existing request ID
        request_id = request.get_header(self.header_name) or self.generator()
        request.request_id = request_id
        request.set_header(self.header_name, request_id)
        return request
    
    async def process_response(self, request: Request, response: Response) -> Response:
        """Add request ID to response."""
        request_id = getattr(request, 'request_id', None)
        if request_id:
            response.set_header(self.header_name, request_id)
        return response


class CompressionMiddleware(ServerMiddleware):
    """Compression middleware for response compression."""
    
    def __init__(
        self,
        min_size: int = 1024,
        compression_level: int = 6,
        content_types: List[str] = None
    ):
        """Initialize compression middleware."""
        self.min_size = min_size
        self.compression_level = compression_level
        self.content_types = set(content_types or [
            "text/html", "text/plain", "text/css", "text/javascript",
            "application/json", "application/xml", "application/javascript"
        ])
    
    async def process_response(self, request: Request, response: Response) -> Response:
        """Apply compression to response."""
        # Check if client accepts compression
        accept_encoding = request.get_header("Accept-Encoding", "")
        if "gzip" not in accept_encoding.lower():
            return response
        
        # Check content type
        content_type = response.get_header("Content-Type", "")
        if not any(ct in content_type for ct in self.content_types):
            return response
        
        # Check response size
        if isinstance(response.body, str):
            body_bytes = response.body.encode('utf-8')
        elif isinstance(response.body, bytes):
            body_bytes = response.body
        else:
            # For other types, skip compression
            return response
        
        if len(body_bytes) < self.min_size:
            return response
        
        # Apply gzip compression
        try:
            compressed_body = gzip.compress(body_bytes, compresslevel=self.compression_level)
            
            response.body = compressed_body
            response.set_header("Content-Encoding", "gzip")
            response.set_header("Content-Length", str(len(compressed_body)))
            response.set_header("Vary", "Accept-Encoding")
            
        except Exception as e:
            logging.warning(f"Compression failed: {e}")
        
        return response


class SecurityHeadersMiddleware(ServerMiddleware):
    """Security headers middleware."""
    
    def __init__(
        self,
        csp: Optional[str] = None,
        hsts_max_age: int = 31536000,
        frame_options: str = "DENY",
        content_type_options: bool = True,
        xss_protection: bool = True
    ):
        """Initialize security headers middleware."""
        self.csp = csp
        self.hsts_max_age = hsts_max_age
        self.frame_options = frame_options
        self.content_type_options = content_type_options
        self.xss_protection = xss_protection
    
    async def process_response(self, request: Request, response: Response) -> Response:
        """Add security headers to response."""
        if self.csp:
            response.set_header("Content-Security-Policy", self.csp)
        
        if self.hsts_max_age > 0:
            response.set_header("Strict-Transport-Security", f"max-age={self.hsts_max_age}; includeSubDomains")
        
        if self.frame_options:
            response.set_header("X-Frame-Options", self.frame_options)
        
        if self.content_type_options:
            response.set_header("X-Content-Type-Options", "nosniff")
        
        if self.xss_protection:
            response.set_header("X-XSS-Protection", "1; mode=block")
        
        response.set_header("Referrer-Policy", "strict-origin-when-cross-origin")
        
        return response


# Factory functions
def new_logging_middleware(
    logger: Optional[logging.Logger] = None,
    log_level: int = logging.INFO,
    include_body: bool = False,
    include_headers: bool = False
) -> LoggingMiddleware:
    """Create a new logging middleware."""
    return LoggingMiddleware(logger, log_level, include_body, include_headers)


def new_metrics_middleware(max_response_times: int = 1000) -> MetricsMiddleware:
    """Create a new metrics middleware."""
    return MetricsMiddleware(max_response_times)


def new_cors_middleware(
    origins: List[str] = None,
    methods: List[str] = None,
    headers: List[str] = None,
    credentials: bool = False,
    max_age: int = 86400,
    expose_headers: List[str] = None
) -> CorsMiddleware:
    """Create a new CORS middleware."""
    return CorsMiddleware(origins, methods, headers, credentials, max_age, expose_headers)


def new_rate_limit_middleware(
    max_requests: int = 100,
    window_seconds: int = 60,
    key_func: Optional[Callable[[Request], str]] = None
) -> RateLimitMiddleware:
    """Create a new rate limit middleware."""
    return RateLimitMiddleware(max_requests, window_seconds, key_func)


def new_auth_middleware(
    auth_func: Callable[[Request], Awaitable[bool]],
    skip_paths: List[str] = None,
    auth_header: str = "Authorization"
) -> AuthMiddleware:
    """Create a new auth middleware."""
    return AuthMiddleware(auth_func, skip_paths, auth_header)


def new_timeout_middleware(timeout_seconds: float = 30.0) -> TimeoutMiddleware:
    """Create a new timeout middleware."""
    return TimeoutMiddleware(timeout_seconds)


def new_request_id_middleware(
    header_name: str = "X-Request-ID",
    generator: Optional[Callable[[], str]] = None
) -> RequestIdMiddleware:
    """Create a new request ID middleware."""
    return RequestIdMiddleware(header_name, generator)


def new_compression_middleware(
    min_size: int = 1024,
    compression_level: int = 6,
    content_types: List[str] = None
) -> CompressionMiddleware:
    """Create a new compression middleware."""
    return CompressionMiddleware(min_size, compression_level, content_types)


def new_security_headers_middleware(
    csp: Optional[str] = None,
    hsts_max_age: int = 31536000,
    frame_options: str = "DENY"
) -> SecurityHeadersMiddleware:
    """Create a new security headers middleware."""
    return SecurityHeadersMiddleware(csp, hsts_max_age, frame_options)


# Export list
__all__ = [
    "MiddlewareConfig",
    "LoggingMiddleware",
    "MetricsMiddleware",
    "CorsMiddleware",
    "RateLimitMiddleware",
    "AuthMiddleware",
    "TimeoutMiddleware",
    "RequestIdMiddleware",
    "CompressionMiddleware",
    "SecurityHeadersMiddleware",
    "new_logging_middleware",
    "new_metrics_middleware",
    "new_cors_middleware",
    "new_rate_limit_middleware",
    "new_auth_middleware",
    "new_timeout_middleware",
    "new_request_id_middleware",
    "new_compression_middleware",
    "new_security_headers_middleware",
]