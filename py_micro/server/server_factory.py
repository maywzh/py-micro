"""Server factory module for py-micro framework.

This module provides factory functions for creating servers and middleware.
"""

import logging
from typing import Dict, Any, Optional, List, Type, Union

from .server_base import (
    Server, BaseServer, ServerOptions, ServerMiddleware,
    create_server_options
)
from .server_middleware import (
    LoggingMiddleware, MetricsMiddleware, CorsMiddleware,
    RateLimitMiddleware, AuthMiddleware, TimeoutMiddleware,
    RequestIdMiddleware, CompressionMiddleware, SecurityHeadersMiddleware,
    new_logging_middleware, new_metrics_middleware,
    new_cors_middleware, new_rate_limit_middleware,
    new_auth_middleware, new_timeout_middleware,
    new_request_id_middleware, new_compression_middleware,
    new_security_headers_middleware
)


class ServerFactory:
    """Factory for creating different types of servers."""
    
    @staticmethod
    def create_basic_server(
        host: str = "localhost",
        port: int = 8000,
        **kwargs
    ) -> BaseServer:
        """Create a basic server with minimal configuration."""
        options = create_server_options(
            host=host,
            port=port,
            **kwargs
        )
        return BaseServer(options)
    
    @staticmethod
    def create_development_server(
        host: str = "localhost",
        port: int = 8000,
        debug: bool = True,
        **kwargs
    ) -> BaseServer:
        """Create a development server with debugging features."""
        options = create_server_options(
            host=host,
            port=port,
            debug=debug,
            log_level="DEBUG",
            **kwargs
        )
        server = BaseServer(options)
        
        # Add development middlewares
        server.add_middleware(new_logging_middleware(
            level=logging.DEBUG,
            include_body=True,
            include_headers=True
        ))
        server.add_middleware(new_request_id_middleware())
        
        return server
    
    @staticmethod
    def create_production_server(
        host: str = "0.0.0.0",
        port: int = 8000,
        workers: int = 4,
        **kwargs
    ) -> BaseServer:
        """Create a production server with performance optimizations."""
        options = create_server_options(
            host=host,
            port=port,
            workers=workers,
            log_level="INFO",
            **kwargs
        )
        server = BaseServer(options)
        
        # Add production middlewares
        server.add_middleware(new_logging_middleware(level=logging.INFO))
        server.add_middleware(new_metrics_middleware())
        server.add_middleware(new_compression_middleware())
        server.add_middleware(new_security_headers_middleware())
        
        return server
    
    @staticmethod
    def create_api_server(
        host: str = "localhost",
        port: int = 8000,
        cors_origins: Optional[List[str]] = None,
        rate_limit: Optional[int] = None,
        **kwargs
    ) -> BaseServer:
        """Create an API server with common API features."""
        options = create_server_options(
            host=host,
            port=port,
            **kwargs
        )
        server = BaseServer(options)
        
        # Add API middlewares
        server.add_middleware(new_logging_middleware())
        server.add_middleware(new_request_id_middleware())
        server.add_middleware(new_metrics_middleware())
        
        if cors_origins:
            server.add_middleware(new_cors_middleware(
                allowed_origins=cors_origins
            ))
        
        if rate_limit:
            server.add_middleware(new_rate_limit_middleware(
                max_requests=rate_limit
            ))
        
        server.add_middleware(new_compression_middleware())
        
        return server


class MiddlewareFactory:
    """Factory for creating middleware instances."""
    
    @staticmethod
    def create_logging(
        level: int = logging.INFO,
        include_body: bool = False,
        include_headers: bool = False,
        max_body_size: int = 1024
    ) -> LoggingMiddleware:
        """Create a logging middleware."""
        return create_logging_middleware(
            level=level,
            include_body=include_body,
            include_headers=include_headers,
            max_body_size=max_body_size
        )
    
    @staticmethod
    def create_metrics(
        max_response_times: int = 1000
    ) -> MetricsMiddleware:
        """Create a metrics middleware."""
        return create_metrics_middleware(
            max_response_times=max_response_times
        )
    
    @staticmethod
    def create_cors(
        allowed_origins: Optional[List[str]] = None,
        allowed_methods: Optional[List[str]] = None,
        allowed_headers: Optional[List[str]] = None,
        allow_credentials: bool = False,
        expose_headers: Optional[List[str]] = None,
        max_age: int = 86400
    ) -> CorsMiddleware:
        """Create a CORS middleware."""
        return create_cors_middleware(
            allowed_origins=allowed_origins,
            allowed_methods=allowed_methods,
            allowed_headers=allowed_headers,
            allow_credentials=allow_credentials,
            expose_headers=expose_headers,
            max_age=max_age
        )
    
    @staticmethod
    def create_rate_limit(
        max_requests: int = 100,
        window_seconds: int = 60,
        key_func: Optional[callable] = None,
        skip_successful_requests: bool = False
    ) -> RateLimitMiddleware:
        """Create a rate limiting middleware."""
        return create_rate_limit_middleware(
            max_requests=max_requests,
            window_seconds=window_seconds,
            key_func=key_func,
            skip_successful_requests=skip_successful_requests
        )
    
    @staticmethod
    def create_auth(
        auth_func: callable,
        skip_paths: Optional[List[str]] = None
    ) -> AuthMiddleware:
        """Create an authentication middleware."""
        return create_auth_middleware(
            auth_func=auth_func,
            skip_paths=skip_paths or []
        )
    
    @staticmethod
    def create_timeout(
        timeout_seconds: float = 30.0
    ) -> TimeoutMiddleware:
        """Create a timeout middleware."""
        return create_timeout_middleware(
            timeout_seconds=timeout_seconds
        )
    
    @staticmethod
    def create_request_id(
        header_name: str = "X-Request-ID",
        generator: Optional[callable] = None
    ) -> RequestIdMiddleware:
        """Create a request ID middleware."""
        return create_request_id_middleware(
            header_name=header_name,
            generator=generator
        )
    
    @staticmethod
    def create_compression(
        min_size: int = 1024,
        compression_level: int = 6,
        content_types: Optional[List[str]] = None
    ) -> CompressionMiddleware:
        """Create a compression middleware."""
        return create_compression_middleware(
            min_size=min_size,
            compression_level=compression_level,
            content_types=content_types
        )
    
    @staticmethod
    def create_security_headers(
        hsts: bool = True,
        content_type_nosniff: bool = True,
        frame_options: str = "DENY",
        xss_protection: bool = True,
        referrer_policy: str = "strict-origin-when-cross-origin",
        custom_headers: Optional[Dict[str, str]] = None
    ) -> SecurityHeadersMiddleware:
        """Create a security headers middleware."""
        return create_security_headers_middleware(
            hsts=hsts,
            content_type_nosniff=content_type_nosniff,
            frame_options=frame_options,
            xss_protection=xss_protection,
            referrer_policy=referrer_policy,
            custom_headers=custom_headers
        )


class ServerBuilder:
    """Builder pattern for creating and configuring servers."""
    
    def __init__(self, server_type: str = "basic"):
        """Initialize server builder."""
        self.server_type = server_type
        self.options: Dict[str, Any] = {}
        self.middlewares: List[ServerMiddleware] = []
        self._logger = logging.getLogger(self.__class__.__name__)
    
    def with_host(self, host: str) -> "ServerBuilder":
        """Set server host."""
        self.options["host"] = host
        return self
    
    def with_port(self, port: int) -> "ServerBuilder":
        """Set server port."""
        self.options["port"] = port
        return self
    
    def with_debug(self, debug: bool = True) -> "ServerBuilder":
        """Enable debug mode."""
        self.options["debug"] = debug
        return self
    
    def with_workers(self, workers: int) -> "ServerBuilder":
        """Set number of workers."""
        self.options["workers"] = workers
        return self
    
    def with_log_level(self, level: str) -> "ServerBuilder":
        """Set log level."""
        self.options["log_level"] = level
        return self
    
    def with_timeout(self, timeout: float) -> "ServerBuilder":
        """Set request timeout."""
        self.options["timeout"] = timeout
        return self
    
    def with_max_connections(self, max_connections: int) -> "ServerBuilder":
        """Set maximum connections."""
        self.options["max_connections"] = max_connections
        return self
    
    def with_logging(
        self,
        level: int = logging.INFO,
        include_body: bool = False,
        include_headers: bool = False
    ) -> "ServerBuilder":
        """Add logging middleware."""
        middleware = create_logging_middleware(
            level=level,
            include_body=include_body,
            include_headers=include_headers
        )
        self.middlewares.append(middleware)
        return self
    
    def with_metrics(self, max_response_times: int = 1000) -> "ServerBuilder":
        """Add metrics middleware."""
        middleware = create_metrics_middleware(
            max_response_times=max_response_times
        )
        self.middlewares.append(middleware)
        return self
    
    def with_cors(
        self,
        allowed_origins: Optional[List[str]] = None,
        allowed_methods: Optional[List[str]] = None,
        allowed_headers: Optional[List[str]] = None,
        allow_credentials: bool = False
    ) -> "ServerBuilder":
        """Add CORS middleware."""
        middleware = create_cors_middleware(
            allowed_origins=allowed_origins,
            allowed_methods=allowed_methods,
            allowed_headers=allowed_headers,
            allow_credentials=allow_credentials
        )
        self.middlewares.append(middleware)
        return self
    
    def with_rate_limit(
        self,
        max_requests: int = 100,
        window_seconds: int = 60
    ) -> "ServerBuilder":
        """Add rate limiting middleware."""
        middleware = create_rate_limit_middleware(
            max_requests=max_requests,
            window_seconds=window_seconds
        )
        self.middlewares.append(middleware)
        return self
    
    def with_auth(self, auth_func: callable, skip_paths: Optional[List[str]] = None) -> "ServerBuilder":
        """Add authentication middleware."""
        middleware = create_auth_middleware(
            auth_func=auth_func,
            skip_paths=skip_paths or []
        )
        self.middlewares.append(middleware)
        return self
    
    def with_timeout_middleware(self, timeout_seconds: float = 30.0) -> "ServerBuilder":
        """Add timeout middleware."""
        middleware = create_timeout_middleware(
            timeout_seconds=timeout_seconds
        )
        self.middlewares.append(middleware)
        return self
    
    def with_request_id(self, header_name: str = "X-Request-ID") -> "ServerBuilder":
        """Add request ID middleware."""
        middleware = create_request_id_middleware(
            header_name=header_name
        )
        self.middlewares.append(middleware)
        return self
    
    def with_compression(
        self,
        min_size: int = 1024,
        compression_level: int = 6
    ) -> "ServerBuilder":
        """Add compression middleware."""
        middleware = create_compression_middleware(
            min_size=min_size,
            compression_level=compression_level
        )
        self.middlewares.append(middleware)
        return self
    
    def with_security_headers(self) -> "ServerBuilder":
        """Add security headers middleware."""
        middleware = create_security_headers_middleware()
        self.middlewares.append(middleware)
        return self
    
    def with_middleware(self, middleware: ServerMiddleware) -> "ServerBuilder":
        """Add custom middleware."""
        self.middlewares.append(middleware)
        return self
    
    def build(self) -> BaseServer:
        """Build the server with configured options."""
        # Create server options
        options = create_server_options(**self.options)
        
        # Create server based on type
        if self.server_type == "development":
            server = ServerFactory.create_development_server(**self.options)
        elif self.server_type == "production":
            server = ServerFactory.create_production_server(**self.options)
        elif self.server_type == "api":
            server = ServerFactory.create_api_server(**self.options)
        else:
            server = ServerFactory.create_basic_server(**self.options)
        
        # Apply additional middlewares
        for middleware in self.middlewares:
            server.add_middleware(middleware)
        
        self._logger.info(f"Built {self.server_type} server on {options.host}:{options.port}")
        return server


# Convenience functions
def create_basic_server(**kwargs) -> BaseServer:
    """Create a basic server."""
    return ServerFactory.create_basic_server(**kwargs)


def create_development_server(**kwargs) -> BaseServer:
    """Create a development server."""
    return ServerFactory.create_development_server(**kwargs)


def create_production_server(**kwargs) -> BaseServer:
    """Create a production server."""
    return ServerFactory.create_production_server(**kwargs)


def create_api_server(**kwargs) -> BaseServer:
    """Create an API server."""
    return ServerFactory.create_api_server(**kwargs)


def create_server_builder(server_type: str = "basic") -> ServerBuilder:
    """Create a server builder."""
    return ServerBuilder(server_type)


# Export list
__all__ = [
    # Factory classes
    "ServerFactory",
    "MiddlewareFactory",
    "ServerBuilder",
    # Convenience functions
    "create_basic_server",
    "create_development_server",
    "create_production_server",
    "create_api_server",
    "create_server_builder",
]