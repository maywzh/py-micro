"""中间件上下文管理 - 提供中间件间的上下文传递机制"""

import asyncio
from typing import Any, Dict, Optional, TypeVar, Generic
from contextvars import ContextVar
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

T = TypeVar('T')


@dataclass
class MiddlewareContext:
    """中间件上下文"""
    
    # 请求相关信息
    request_id: Optional[str] = None
    method: Optional[str] = None
    service: Optional[str] = None
    endpoint: Optional[str] = None
    
    # 追踪信息
    trace_id: Optional[str] = None
    span_id: Optional[str] = None
    parent_span_id: Optional[str] = None
    
    # 认证信息
    user_id: Optional[str] = None
    auth_token: Optional[str] = None
    permissions: Optional[list] = None
    
    # 客户端信息
    client_id: Optional[str] = None
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    
    # 时间信息
    start_time: Optional[float] = None
    timeout: Optional[float] = None
    deadline: Optional[float] = None
    
    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    
    # 中间件状态
    middleware_data: Dict[str, Any] = field(default_factory=dict)
    
    # 错误信息
    error: Optional[Exception] = None
    error_handled: bool = False
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取上下文值"""
        if hasattr(self, key):
            return getattr(self, key)
        return self.metadata.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """设置上下文值"""
        if hasattr(self, key):
            setattr(self, key, value)
        else:
            self.metadata[key] = value
    
    def update(self, **kwargs) -> None:
        """批量更新上下文"""
        for key, value in kwargs.items():
            self.set(key, value)
    
    def copy(self) -> 'MiddlewareContext':
        """复制上下文"""
        return MiddlewareContext(
            request_id=self.request_id,
            method=self.method,
            service=self.service,
            endpoint=self.endpoint,
            trace_id=self.trace_id,
            span_id=self.span_id,
            parent_span_id=self.parent_span_id,
            user_id=self.user_id,
            auth_token=self.auth_token,
            permissions=self.permissions.copy() if self.permissions else None,
            client_id=self.client_id,
            client_ip=self.client_ip,
            user_agent=self.user_agent,
            start_time=self.start_time,
            timeout=self.timeout,
            deadline=self.deadline,
            metadata=self.metadata.copy(),
            headers=self.headers.copy(),
            middleware_data=self.middleware_data.copy(),
            error=self.error,
            error_handled=self.error_handled
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'request_id': self.request_id,
            'method': self.method,
            'service': self.service,
            'endpoint': self.endpoint,
            'trace_id': self.trace_id,
            'span_id': self.span_id,
            'parent_span_id': self.parent_span_id,
            'user_id': self.user_id,
            'auth_token': self.auth_token,
            'permissions': self.permissions,
            'client_id': self.client_id,
            'client_ip': self.client_ip,
            'user_agent': self.user_agent,
            'start_time': self.start_time,
            'timeout': self.timeout,
            'deadline': self.deadline,
            'metadata': self.metadata,
            'headers': self.headers,
            'middleware_data': self.middleware_data,
            'error': str(self.error) if self.error else None,
            'error_handled': self.error_handled
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MiddlewareContext':
        """从字典创建上下文"""
        return cls(
            request_id=data.get('request_id'),
            method=data.get('method'),
            service=data.get('service'),
            endpoint=data.get('endpoint'),
            trace_id=data.get('trace_id'),
            span_id=data.get('span_id'),
            parent_span_id=data.get('parent_span_id'),
            user_id=data.get('user_id'),
            auth_token=data.get('auth_token'),
            permissions=data.get('permissions'),
            client_id=data.get('client_id'),
            client_ip=data.get('client_ip'),
            user_agent=data.get('user_agent'),
            start_time=data.get('start_time'),
            timeout=data.get('timeout'),
            deadline=data.get('deadline'),
            metadata=data.get('metadata', {}),
            headers=data.get('headers', {}),
            middleware_data=data.get('middleware_data', {}),
            error_handled=data.get('error_handled', False)
        )


class ContextVar(Generic[T]):
    """类型安全的上下文变量"""
    
    def __init__(self, name: str, default: Optional[T] = None):
        self._var: ContextVar[T] = ContextVar(name, default=default)
    
    def get(self, default: Optional[T] = None) -> Optional[T]:
        """获取上下文变量值"""
        try:
            return self._var.get()
        except LookupError:
            return default
    
    def set(self, value: T) -> None:
        """设置上下文变量值"""
        self._var.set(value)
    
    def delete(self) -> None:
        """删除上下文变量"""
        try:
            self._var.delete()
        except LookupError:
            pass


# 全局上下文变量
_middleware_context: ContextVar[Optional[MiddlewareContext]] = ContextVar(
    'middleware_context', 
    default=None
)


def get_middleware_context() -> Optional[MiddlewareContext]:
    """获取当前中间件上下文"""
    return _middleware_context.get()


def set_middleware_context(context: MiddlewareContext) -> None:
    """设置中间件上下文"""
    _middleware_context.set(context)


def clear_middleware_context() -> None:
    """清除中间件上下文"""
    _middleware_context.set(None)


@asynccontextmanager
async def with_middleware_context(context: MiddlewareContext):
    """在指定上下文中执行代码"""
    old_context = get_middleware_context()
    set_middleware_context(context)
    try:
        yield context
    finally:
        if old_context:
            set_middleware_context(old_context)
        else:
            clear_middleware_context()


@asynccontextmanager
async def middleware_context(**kwargs) -> MiddlewareContext:
    """创建并设置新的中间件上下文"""
    context = MiddlewareContext(**kwargs)
    async with with_middleware_context(context) as ctx:
        yield ctx


class ContextManager:
    """上下文管理器"""
    
    def __init__(self):
        self._contexts: Dict[str, MiddlewareContext] = {}
    
    def create_context(self, context_id: str, **kwargs) -> MiddlewareContext:
        """创建新上下文"""
        context = MiddlewareContext(**kwargs)
        self._contexts[context_id] = context
        return context
    
    def get_context(self, context_id: str) -> Optional[MiddlewareContext]:
        """获取上下文"""
        return self._contexts.get(context_id)
    
    def update_context(self, context_id: str, **kwargs) -> Optional[MiddlewareContext]:
        """更新上下文"""
        context = self._contexts.get(context_id)
        if context:
            context.update(**kwargs)
        return context
    
    def delete_context(self, context_id: str) -> None:
        """删除上下文"""
        self._contexts.pop(context_id, None)
    
    def list_contexts(self) -> Dict[str, MiddlewareContext]:
        """列出所有上下文"""
        return self._contexts.copy()
    
    def clear_contexts(self) -> None:
        """清除所有上下文"""
        self._contexts.clear()


# 全局上下文管理器实例
_context_manager = ContextManager()


def get_context_manager() -> ContextManager:
    """获取全局上下文管理器"""
    return _context_manager


# 便捷函数
def create_request_context(
    request_id: str,
    method: str,
    service: str = None,
    endpoint: str = None,
    **kwargs
) -> MiddlewareContext:
    """创建请求上下文"""
    return MiddlewareContext(
        request_id=request_id,
        method=method,
        service=service,
        endpoint=endpoint,
        **kwargs
    )


def create_trace_context(
    trace_id: str,
    span_id: str,
    parent_span_id: str = None,
    **kwargs
) -> MiddlewareContext:
    """创建追踪上下文"""
    return MiddlewareContext(
        trace_id=trace_id,
        span_id=span_id,
        parent_span_id=parent_span_id,
        **kwargs
    )


def create_auth_context(
    user_id: str,
    auth_token: str = None,
    permissions: list = None,
    **kwargs
) -> MiddlewareContext:
    """创建认证上下文"""
    return MiddlewareContext(
        user_id=user_id,
        auth_token=auth_token,
        permissions=permissions,
        **kwargs
    )


def merge_contexts(*contexts: MiddlewareContext) -> MiddlewareContext:
    """合并多个上下文"""
    if not contexts:
        return MiddlewareContext()
    
    base_context = contexts[0].copy()
    
    for context in contexts[1:]:
        # 合并基础字段（后面的覆盖前面的）
        for field in ['request_id', 'method', 'service', 'endpoint', 'trace_id', 
                     'span_id', 'parent_span_id', 'user_id', 'auth_token', 
                     'client_id', 'client_ip', 'user_agent', 'start_time', 
                     'timeout', 'deadline']:
            value = getattr(context, field)
            if value is not None:
                setattr(base_context, field, value)
        
        # 合并列表字段
        if context.permissions:
            if base_context.permissions:
                base_context.permissions.extend(context.permissions)
            else:
                base_context.permissions = context.permissions.copy()
        
        # 合并字典字段
        base_context.metadata.update(context.metadata)
        base_context.headers.update(context.headers)
        base_context.middleware_data.update(context.middleware_data)
        
        # 错误信息（最后一个非空的）
        if context.error:
            base_context.error = context.error
            base_context.error_handled = context.error_handled
    
    return base_context