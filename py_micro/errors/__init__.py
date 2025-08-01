"""错误处理 - 提供统一的错误定义和处理功能"""

# 导入核心模块
from . import errors
from . import types
from . import handlers

# 导出核心类和函数
from .errors import (
    Error,
    MultiError,
    ErrorCode,
    ErrorType,
    new_error,
    parse_error,
    from_error,
    as_error,
    equal_errors,
    bad_request,
    unauthorized,
    forbidden,
    not_found,
    method_not_allowed,
    timeout,
    conflict,
    internal_server_error,
    service_unavailable,
    bad_gateway,
    gateway_timeout,
    too_many_requests,
    unprocessable_entity,
    precondition_failed,
    request_entity_too_large,
    unsupported_media_type,
    expectation_failed,
    locked,
    failed_dependency,
    upgrade_required,
    precondition_required,
    request_header_fields_too_large,
    unavailable_for_legal_reasons,
    not_implemented,
    http_version_not_supported,
    variant_also_negotiates,
    insufficient_storage,
    loop_detected,
    not_extended,
    network_authentication_required
)

# 创建常用错误类
class InternalServerError(Error):
    """内部服务器错误"""
    def __init__(self, detail: str = "Internal server error", **kwargs):
        super().__init__(
            code=ErrorCode.INTERNAL_SERVER_ERROR,
            detail=detail,
            status=500,
            error_type=ErrorType.SERVER_ERROR,
            **kwargs
        )

from .types import (
    ErrorInfo,
    ErrorContext,
    ErrorMetadata,
    ErrorSeverity,
    ErrorCategory,
    RetryPolicy,
    RetryConfig,
    CircuitBreakerConfig
)

from .handlers import (
    ErrorHandler,
    BaseErrorHandler,
    LoggingErrorHandler,
    MetricsErrorHandler,
    RetryErrorHandler,
    CircuitBreakerErrorHandler,
    CompositeErrorHandler,
    ErrorHandlerChain,
    error_handler_manager,
    handle_error,
    register_error_handler,
    unregister_error_handler,
    get_error_handlers,
    clear_error_handlers,
    with_error_handler,
    error_handler_context
)

# 版本信息
__version__ = "0.1.0"

# 模块级别的便捷函数
__all__ = [
    # 错误相关
    "Error",
    "MultiError",
    "ErrorCode",
    "ErrorType",
    "InternalServerError",
    "new_error",
    "parse_error",
    "from_error",
    "as_error",
    "equal_errors",
    "bad_request",
    "unauthorized",
    "forbidden",
    "not_found",
    "method_not_allowed",
    "timeout",
    "conflict",
    "internal_server_error",
    "service_unavailable",
    "bad_gateway",
    "gateway_timeout",
    "too_many_requests",
    "unprocessable_entity",
    "precondition_failed",
    "request_entity_too_large",
    "unsupported_media_type",
    "expectation_failed",
    "locked",
    "failed_dependency",
    "upgrade_required",
    "precondition_required",
    "request_header_fields_too_large",
    "unavailable_for_legal_reasons",
    "not_implemented",
    "http_version_not_supported",
    "variant_also_negotiates",
    "insufficient_storage",
    "loop_detected",
    "not_extended",
    "network_authentication_required",
    
    # 类型相关
    "ErrorInfo",
    "ErrorContext",
    "ErrorMetadata",
    "ErrorSeverity",
    "ErrorCategory",
    "RetryPolicy",
    "RetryConfig",
    "CircuitBreakerConfig",
    
    # 处理器相关
    "ErrorHandler",
    "BaseErrorHandler",
    "LoggingErrorHandler",
    "MetricsErrorHandler",
    "RetryErrorHandler",
    "CircuitBreakerErrorHandler",
    "CompositeErrorHandler",
    "ErrorHandlerChain",
    "error_handler_manager",
    "handle_error",
    "register_error_handler",
    "unregister_error_handler",
    "get_error_handlers",
    "clear_error_handlers",
    "with_error_handler",
    "error_handler_context"
]