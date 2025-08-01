"""RPC server implementation for py-micro."""

# Import all RPC components
from .rpc_server import (
    RpcHandler,
    RpcMethodHandler,
    RpcRegistry,
    RpcServer,
    new_rpc_server,
    new_rpc_handler,
    new_rpc_registry
)

from .rpc_client import (
    RpcError,
    RpcTimeoutError,
    RpcConnectionError,
    RpcMethodNotFoundError,
    RpcRequest,
    RpcResponse,
    RpcClient,
    HttpRpcClient,
    RpcClientPool,
    new_rpc_request,
    new_rpc_client,
    new_rpc_client_pool
)

from .rpc_utils import (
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
    generate_request_id,
    generate_method_signature,
    parse_method_signature,
    calculate_request_hash,
    extract_method_metadata,
    extract_service_metadata,
    create_handler_wrapper,
    auto_register_service,
    create_method_documentation,
    create_service_documentation,
    generate_api_documentation,
    batch_call,
    notification_call
)

# Export all components
__all__ = [
    # Server components
    "RpcHandler",
    "RpcMethodHandler",
    "RpcRegistry",
    "RpcServer",
    "new_rpc_server",
    "new_rpc_handler",
    "new_rpc_registry",
    
    # Client components
    "RpcError",
    "RpcTimeoutError",
    "RpcConnectionError",
    "RpcMethodNotFoundError",
    "RpcRequest",
    "RpcResponse",
    "RpcClient",
    "HttpRpcClient",
    "RpcClientPool",
    "new_rpc_request",
    "new_rpc_client",
    "new_rpc_client_pool",
    
    # Utilities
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
    "generate_request_id",
    "generate_method_signature",
    "parse_method_signature",
    "calculate_request_hash",
    "extract_method_metadata",
    "extract_service_metadata",
    "create_handler_wrapper",
    "auto_register_service",
    "create_method_documentation",
    "create_service_documentation",
    "generate_api_documentation",
    "batch_call",
    "notification_call"
]