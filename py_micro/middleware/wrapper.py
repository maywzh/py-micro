"""中间件包装器 - 定义各种中间件类型和实现"""

import time
import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Any, Callable, List, Optional, Dict, Union, Awaitable
from dataclasses import dataclass, field
from contextlib import asynccontextmanager
from functools import wraps

from ..registry import Node
from ..client import Request as ClientRequest, CallOptions
from ..server import Request as ServerRequest, Message, Stream


# 基础中间件接口
class Middleware(ABC):
    """中间件基础接口"""
    
    @abstractmethod
    async def process(self, context: Dict[str, Any], next_middleware: Callable) -> Any:
        """处理中间件逻辑"""
        pass


# 客户端中间件类型定义
CallFunc = Callable[[Any, Optional[Node], ClientRequest, Any, CallOptions], Awaitable[Any]]
CallWrapper = Callable[[CallFunc], CallFunc]
ClientWrapper = Callable[[Any], Any]  # Client -> Client
ClientStreamWrapper = Callable[[Any], Any]  # Stream -> Stream

# 服务端中间件类型定义
HandlerFunc = Callable[[Any, ServerRequest, Any], Awaitable[Any]]
HandlerWrapper = Callable[[HandlerFunc], HandlerFunc]
SubscriberFunc = Callable[[Any, Message], Awaitable[Any]]
SubscriberWrapper = Callable[[SubscriberFunc], SubscriberFunc]
ServerStreamWrapper = Callable[[Stream], Stream]


@dataclass
class MiddlewareChain:
    """中间件链"""
    middlewares: List[Middleware] = field(default_factory=list)
    
    def add(self, middleware: Middleware) -> 'MiddlewareChain':
        """添加中间件"""
        self.middlewares.append(middleware)
        return self
    
    def remove(self, middleware: Middleware) -> 'MiddlewareChain':
        """移除中间件"""
        if middleware in self.middlewares:
            self.middlewares.remove(middleware)
        return self
    
    async def execute(self, context: Dict[str, Any], final_handler: Callable) -> Any:
        """执行中间件链"""
        if not self.middlewares:
            return await final_handler(context)
        
        async def create_next(index: int):
            if index >= len(self.middlewares):
                return await final_handler(context)
            
            middleware = self.middlewares[index]
            
            async def next_middleware():
                return await create_next(index + 1)
            
            return await middleware.process(context, next_middleware)
        
        return await create_next(0)


class MiddlewareFactory:
    """中间件工厂"""
    
    _registry: Dict[str, type] = {}
    
    @classmethod
    def register(cls, name: str, middleware_class: type):
        """注册中间件类型"""
        cls._registry[name] = middleware_class
    
    @classmethod
    def create(cls, name: str, **kwargs) -> Middleware:
        """创建中间件实例"""
        if name not in cls._registry:
            raise ValueError(f"Unknown middleware type: {name}")
        
        middleware_class = cls._registry[name]
        return middleware_class(**kwargs)
    
    @classmethod
    def list_types(cls) -> List[str]:
        """列出所有注册的中间件类型"""
        return list(cls._registry.keys())


class MiddlewareManager:
    """中间件管理器"""
    
    def __init__(self):
        self.client_wrappers: List[ClientWrapper] = []
        self.handler_wrappers: List[HandlerWrapper] = []
        self.subscriber_wrappers: List[SubscriberWrapper] = []
        self.stream_wrappers: List[Union[ClientStreamWrapper, ServerStreamWrapper]] = []
    
    def add_client_wrapper(self, wrapper: ClientWrapper):
        """添加客户端包装器"""
        self.client_wrappers.append(wrapper)
    
    def add_handler_wrapper(self, wrapper: HandlerWrapper):
        """添加处理器包装器"""
        self.handler_wrappers.append(wrapper)
    
    def add_subscriber_wrapper(self, wrapper: SubscriberWrapper):
        """添加订阅者包装器"""
        self.subscriber_wrappers.append(wrapper)
    
    def add_stream_wrapper(self, wrapper: Union[ClientStreamWrapper, ServerStreamWrapper]):
        """添加流包装器"""
        self.stream_wrappers.append(wrapper)
    
    def wrap_client(self, client: Any) -> Any:
        """应用客户端包装器"""
        for wrapper in reversed(self.client_wrappers):
            client = wrapper(client)
        return client
    
    def wrap_handler(self, handler: HandlerFunc) -> HandlerFunc:
        """应用处理器包装器"""
        for wrapper in reversed(self.handler_wrappers):
            handler = wrapper(handler)
        return handler
    
    def wrap_subscriber(self, subscriber: SubscriberFunc) -> SubscriberFunc:
        """应用订阅者包装器"""
        for wrapper in reversed(self.subscriber_wrappers):
            subscriber = wrapper(subscriber)
        return subscriber
    
    def wrap_stream(self, stream: Any) -> Any:
        """应用流包装器"""
        for wrapper in reversed(self.stream_wrappers):
            stream = wrapper(stream)
        return stream


# 内置中间件实现
class LoggingMiddleware(Middleware):
    """日志中间件"""
    
    def __init__(self, logger: Optional[logging.Logger] = None, level: int = logging.INFO):
        self.logger = logger or logging.getLogger(__name__)
        self.level = level
    
    async def process(self, context: Dict[str, Any], next_middleware: Callable) -> Any:
        start_time = time.time()
        method = context.get('method', 'unknown')
        
        self.logger.log(self.level, f"Starting {method}")
        
        try:
            result = await next_middleware()
            duration = time.time() - start_time
            self.logger.log(self.level, f"Completed {method} in {duration:.3f}s")
            return result
        except Exception as e:
            duration = time.time() - start_time
            self.logger.error(f"Failed {method} in {duration:.3f}s: {e}")
            raise


class MetricsMiddleware(Middleware):
    """指标中间件"""
    
    def __init__(self):
        self.request_count = 0
        self.error_count = 0
        self.total_duration = 0.0
        self.method_stats: Dict[str, Dict[str, Union[int, float]]] = {}
    
    async def process(self, context: Dict[str, Any], next_middleware: Callable) -> Any:
        start_time = time.time()
        method = context.get('method', 'unknown')
        
        self.request_count += 1
        
        if method not in self.method_stats:
            self.method_stats[method] = {'count': 0, 'errors': 0, 'total_duration': 0.0}
        
        self.method_stats[method]['count'] += 1
        
        try:
            result = await next_middleware()
            duration = time.time() - start_time
            self.total_duration += duration
            self.method_stats[method]['total_duration'] += duration
            return result
        except Exception as e:
            self.error_count += 1
            self.method_stats[method]['errors'] += 1
            duration = time.time() - start_time
            self.total_duration += duration
            self.method_stats[method]['total_duration'] += duration
            raise
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'total_requests': self.request_count,
            'total_errors': self.error_count,
            'total_duration': self.total_duration,
            'average_duration': self.total_duration / max(self.request_count, 1),
            'error_rate': self.error_count / max(self.request_count, 1),
            'method_stats': self.method_stats
        }


class TracingMiddleware(Middleware):
    """追踪中间件"""
    
    def __init__(self, tracer=None):
        self.tracer = tracer
    
    async def process(self, context: Dict[str, Any], next_middleware: Callable) -> Any:
        method = context.get('method', 'unknown')
        trace_id = context.get('trace_id', f"trace-{int(time.time() * 1000000)}")
        span_id = f"span-{int(time.time() * 1000000)}"
        
        # 添加追踪信息到上下文
        context['trace_id'] = trace_id
        context['span_id'] = span_id
        context['span_start'] = time.time()
        
        try:
            result = await next_middleware()
            context['span_end'] = time.time()
            context['span_status'] = 'success'
            return result
        except Exception as e:
            context['span_end'] = time.time()
            context['span_status'] = 'error'
            context['span_error'] = str(e)
            raise


class AuthMiddleware(Middleware):
    """认证中间件"""
    
    def __init__(self, auth_func: Optional[Callable] = None, skip_methods: Optional[List[str]] = None):
        self.auth_func = auth_func
        self.skip_methods = skip_methods or []
    
    async def process(self, context: Dict[str, Any], next_middleware: Callable) -> Any:
        method = context.get('method', '')
        
        # 跳过不需要认证的方法
        if method in self.skip_methods:
            return await next_middleware()
        
        # 执行认证
        if self.auth_func:
            auth_result = await self.auth_func(context)
            if not auth_result:
                raise PermissionError("Authentication failed")
            context['auth_result'] = auth_result
        
        return await next_middleware()


class RateLimitMiddleware(Middleware):
    """限流中间件"""
    
    def __init__(self, max_requests: int = 100, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: Dict[str, List[float]] = {}
    
    async def process(self, context: Dict[str, Any], next_middleware: Callable) -> Any:
        client_id = context.get('client_id', 'default')
        current_time = time.time()
        
        # 清理过期请求
        if client_id not in self.requests:
            self.requests[client_id] = []
        
        self.requests[client_id] = [
            req_time for req_time in self.requests[client_id]
            if current_time - req_time < self.window_seconds
        ]
        
        # 检查限流
        if len(self.requests[client_id]) >= self.max_requests:
            raise Exception(f"Rate limit exceeded: {self.max_requests} requests per {self.window_seconds} seconds")
        
        # 记录当前请求
        self.requests[client_id].append(current_time)
        
        return await next_middleware()


class CircuitBreakerMiddleware(Middleware):
    """熔断器中间件"""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = 0
        self.state = 'closed'  # closed, open, half-open
    
    async def process(self, context: Dict[str, Any], next_middleware: Callable) -> Any:
        current_time = time.time()
        
        # 检查熔断器状态
        if self.state == 'open':
            if current_time - self.last_failure_time > self.recovery_timeout:
                self.state = 'half-open'
            else:
                raise Exception("Circuit breaker is open")
        
        try:
            result = await next_middleware()
            
            # 成功时重置计数器
            if self.state == 'half-open':
                self.state = 'closed'
                self.failure_count = 0
            
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = current_time
            
            # 检查是否需要打开熔断器
            if self.failure_count >= self.failure_threshold:
                self.state = 'open'
            
            raise


# 便捷函数
def wrap_handler(wrapper: HandlerWrapper) -> Callable:
    """包装处理器的装饰器"""
    def decorator(handler: HandlerFunc) -> HandlerFunc:
        return wrapper(handler)
    return decorator


def wrap_subscriber(wrapper: SubscriberWrapper) -> Callable:
    """包装订阅者的装饰器"""
    def decorator(subscriber: SubscriberFunc) -> SubscriberFunc:
        return wrapper(subscriber)
    return decorator


def wrap_client(wrapper: ClientWrapper) -> Callable:
    """包装客户端的装饰器"""
    def decorator(client: Any) -> Any:
        return wrapper(client)
    return decorator


def wrap_stream(wrapper: Union[ClientStreamWrapper, ServerStreamWrapper]) -> Callable:
    """包装流的装饰器"""
    def decorator(stream: Any) -> Any:
        return wrapper(stream)
    return decorator


def create_middleware_chain(*middlewares: Middleware) -> MiddlewareChain:
    """创建中间件链"""
    chain = MiddlewareChain()
    for middleware in middlewares:
        chain.add(middleware)
    return chain


def apply_middleware(middlewares: List[Middleware], handler: Callable) -> Callable:
    """应用中间件到处理器"""
    @wraps(handler)
    async def wrapped_handler(*args, **kwargs):
        context = kwargs.get('context', {})
        
        async def final_handler(ctx):
            return await handler(*args, **kwargs)
        
        chain = create_middleware_chain(*middlewares)
        return await chain.execute(context, final_handler)
    
    return wrapped_handler


# 注册内置中间件
MiddlewareFactory.register('logging', LoggingMiddleware)
MiddlewareFactory.register('metrics', MetricsMiddleware)
MiddlewareFactory.register('tracing', TracingMiddleware)
MiddlewareFactory.register('auth', AuthMiddleware)
MiddlewareFactory.register('rate_limit', RateLimitMiddleware)
MiddlewareFactory.register('circuit_breaker', CircuitBreakerMiddleware)