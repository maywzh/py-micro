"""中间件系统 - 提供客户端和服务端中间件支持"""

from .wrapper import (
    # 基础中间件类型
    Middleware, MiddlewareChain,
    
    # 客户端中间件
    CallFunc, CallWrapper, ClientWrapper, StreamWrapper as ClientStreamWrapper,
    
    # 服务端中间件
    HandlerFunc, HandlerWrapper, SubscriberFunc, SubscriberWrapper,
    StreamWrapper as ServerStreamWrapper,
    
    # 中间件工厂和管理
    MiddlewareFactory, MiddlewareManager,
    
    # 内置中间件
    LoggingMiddleware, MetricsMiddleware, TracingMiddleware,
    AuthMiddleware, RateLimitMiddleware, CircuitBreakerMiddleware,
    
    # 便捷函数
    wrap_handler, wrap_subscriber, wrap_client, wrap_stream,
    create_middleware_chain, apply_middleware
)

from .context import (
    MiddlewareContext, get_middleware_context, set_middleware_context,
    with_middleware_context, middleware_context
)

__all__ = [
    # 基础中间件类型
    "Middleware", "MiddlewareChain",
    
    # 客户端中间件
    "CallFunc", "CallWrapper", "ClientWrapper", "ClientStreamWrapper",
    
    # 服务端中间件
    "HandlerFunc", "HandlerWrapper", "SubscriberFunc", "SubscriberWrapper",
    "ServerStreamWrapper",
    
    # 中间件工厂和管理
    "MiddlewareFactory", "MiddlewareManager",
    
    # 内置中间件
    "LoggingMiddleware", "MetricsMiddleware", "TracingMiddleware",
    "AuthMiddleware", "RateLimitMiddleware", "CircuitBreakerMiddleware",
    
    # 便捷函数
    "wrap_handler", "wrap_subscriber", "wrap_client", "wrap_stream",
    "create_middleware_chain", "apply_middleware",
    
    # 上下文管理
    "MiddlewareContext", "get_middleware_context", "set_middleware_context",
    "with_middleware_context", "middleware_context"
]