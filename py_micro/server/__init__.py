"""Server module for py-micro."""

# Import from the main server module (which now re-exports everything)
from .server import *

# Import server implementations
from .http import HttpServer
from .grpc import (
    RpcServer,
    RpcHandler,
    RpcMethodHandler,
    RpcRegistry,
    RpcError,
    RpcTimeoutError,
    RpcConnectionError,
    RpcMethodNotFoundError,
    RpcRequest,
    RpcResponse,
    RpcClient,
    HttpRpcClient,
    RpcClientPool,
    RpcMethodType,
    RpcMethodInfo,
    RpcServiceInfo,
    RpcMethodRegistry,
    get_method_registry,
    rpc_method,
    rpc_service,
    validate_rpc_request,
    validate_rpc_response,
    create_rpc_request,
    create_rpc_response,
    create_rpc_error,
    generate_api_documentation,
    auto_register_service
)

from .grpc import (
    new_server,
    new_rpc_handler,
    new_rpc_registry,
    new_rpc_request,
    new_rpc_client,
    new_rpc_client_pool
)

# Import options
from .factory import (
    create_development_server,
    create_production_server,
    create_server_builder
)

from .options import (
    Options,
    RouterOptions,
    NewOptions,
    Name,
    Id,
    Version,
    Address,
    Advertise,
    Broker,
    Codec,
    Context,
    Registry,
    Tracer,
    Transport,
    Metadata,
    RegisterCheck,
    RegisterTTL,
    RegisterInterval,
    TLSConfig,
    WithRouter,
    WithLogger,
    Wait,
    WrapHandler,
    WrapSubscriber,
    ListenOption,
)

from .server_base import ServerOptions

# Import context
from .context import (
    serverKey,
    wgKey,
    wait,
    FromContext,
    NewContext,
)

# Import additional server implementations
from .grpc import GrpcServer
from .websocket import WebSocketServer
from .fastapi import FastAPIServer

__all__ = [
    # Core components (re-exported from server module)
    "Handler",
    "Request",
    "Response",
    "HandlerWrapper",
    "Server",
    "BaseServer",
    "new_request",
    "new_response",
    "new_error_response",
    
    # Middleware classes
    "LoggingMiddleware",
    "MetricsMiddleware",
    "CorsMiddleware",
    "RateLimitMiddleware",
    "AuthMiddleware",
    "TimeoutMiddleware",
    "RequestIdMiddleware",
    "CompressionMiddleware",
    
    # Middleware factory functions
    "new_logging_middleware",
    "new_metrics_middleware",
    "new_cors_middleware",
    "new_rate_limit_middleware",
    "new_auth_middleware",
    "new_timeout_middleware",
    "new_request_id_middleware",
    "new_compression_middleware",
    
    # Server factory
    "ServerBuilder",
    "ServerFactory",
    "new_server_builder",
    "new_http_server",
    "configure_server",
    "New",
    
    # Utility functions
    "get_free_port",
    "is_port_available",
    "parse_address",
    "format_address",
    "validate_service_name",
    "validate_method_name",
    "generate_request_id",
    "generate_server_id",
    "create_error_response",
    "create_success_response",
    "parse_content_type",
    "serialize_json",
    "deserialize_json",
    "calculate_hash",
    "extract_client_ip",
    "extract_user_agent",
    "create_health_response",
    "create_metrics_response",
    "validate_request",
    "sanitize_headers",
    "format_duration",
    "setup_logging",
    "wait_for_port",
    "graceful_shutdown",
    
    # Server implementations
    "HttpServer",
    "RpcServer",
    
    # RPC components
    "RpcHandler",
    "RpcMethodHandler",
    "RpcRegistry",
    "RpcError",
    "RpcTimeoutError",
    "RpcConnectionError",
    "RpcMethodNotFoundError",
    "RpcRequest",
    "RpcResponse",
    "RpcClient",
    "HttpRpcClient",
    "RpcClientPool",
    "RpcMethodType",
    "RpcMethodInfo",
    "RpcServiceInfo",
    "RpcMethodRegistry",
    "get_method_registry",
    "rpc_method",
    "rpc_service",
    "validate_rpc_request",
    "validate_rpc_response",
    "create_rpc_request",
    "create_rpc_response",
    "create_rpc_error",
    "generate_api_documentation",
    "auto_register_service",
    "new_rpc_handler",
    "new_rpc_registry",
    "new_rpc_request",
    "new_rpc_client",
    "new_rpc_client_pool",
    "create_development_server",
    "create_production_server",
    "create_server_builder",
    
    # Options and configuration
    "Options",
    "ServerOptions",
    "RouterOptions",
    "NewOptions",
    "Name",
    "Id",
    "Version",
    "Address",
    "Advertise",
    "Broker",
    "Codec",
    "Context",
    "Registry",
    "Tracer",
    "Transport",
    "Metadata",
    "RegisterCheck",
    "RegisterTTL",
    "RegisterInterval",
    "TLSConfig",
    "WithRouter",
    "WithLogger",
    "Wait",
    "WrapHandler",
    "WrapSubscriber",
    "ListenOption",
    
    # Context
    "serverKey",
    "wgKey",
    "wait",
    "FromContext",
    "NewContext",
]


# Import factory
from .factory import (
    ServerFactory,
    register_server,
    unregister_server,
    create_server,
    get_available_server_types,
    set_default_server_type,
    get_default_server_type,
    get_default_server,
    set_default_server,
    close_default_server,
    create_http_server,
    create_grpc_server,
)


def New(server_type: str = "http", **kwargs) -> Server:
    """Create a new server instance.
    
    Args:
        server_type: Type of server to create ('http', 'grpc', etc.)
        **kwargs: Additional server configuration options
        
    Returns:
        Server instance
        
    Raises:
        ValueError: If server_type is not supported
    """
    return create_server(server_type, **kwargs)

# Convenience functions using default server
async def init_server(**kwargs) -> None:
    """Initialize the default server."""
    server = get_default_server()
    await server.init(**kwargs)


def get_server() -> Server:
    """Get the default server instance."""
    return get_default_server()


async def start() -> None:
    """Start default server."""
    server = get_default_server()
    await server.start()


async def stop() -> None:
    """Stop default server."""
    server = get_default_server()
    await server.stop()


def register(service: str, method: str, handler_func: Handler, **kwargs) -> None:
    """Register handler with default server."""
    server = get_default_server()
    server.register(service, method, handler_func, **kwargs)
