"""上下文管理 - 提供请求级别的上下文传播功能"""

import asyncio
import time
from typing import Any, Dict, Optional, Union, Callable, TypeVar, Generic
from contextvars import ContextVar, copy_context
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from copy import deepcopy
from uuid import uuid4

from .metadata import Metadata, get_metadata, set_metadata


T = TypeVar('T')


class ContextKey(Generic[T]):
    """上下文键类型 - 类似 go-micro 的 context key"""
    
    def __init__(self, name: str, default: Optional[T] = None):
        self.name = name
        self.default = default
        self._var: ContextVar[Optional[T]] = ContextVar(name, default=default)
    
    def get(self) -> Optional[T]:
        """获取值"""
        return self._var.get()
    
    def set(self, value: T) -> None:
        """设置值"""
        self._var.set(value)
    
    def delete(self) -> None:
        """删除值"""
        self._var.set(self.default)
    
    def __str__(self) -> str:
        return self.name
    
    def __repr__(self) -> str:
        return f"ContextKey('{self.name}')"


@dataclass
class Context:
    """请求上下文 - 类似 go-micro 的 Context"""
    
    # 基础信息
    request_id: str = field(default_factory=lambda: str(uuid4()))
    correlation_id: Optional[str] = None
    
    # 时间信息
    created_at: datetime = field(default_factory=datetime.now)
    deadline: Optional[datetime] = None
    timeout: Optional[float] = None
    
    # 元数据
    metadata: Optional[Metadata] = None
    
    # 自定义值
    values: Dict[str, Any] = field(default_factory=dict)
    
    # 取消标志
    cancelled: bool = False
    cancel_reason: Optional[str] = None
    
    def __post_init__(self):
        """初始化后处理"""
        if self.metadata is None:
            self.metadata = Metadata()
        
        # 如果设置了超时，计算截止时间
        if self.timeout is not None and self.deadline is None:
            self.deadline = self.created_at + timedelta(seconds=self.timeout)
    
    def with_value(self, key: Union[str, ContextKey], value: Any) -> 'Context':
        """设置值并返回新的上下文"""
        new_context = self.copy()
        if isinstance(key, ContextKey):
            key_str = key.name
        else:
            key_str = str(key)
        new_context.values[key_str] = value
        return new_context
    
    def get_value(self, key: Union[str, ContextKey], default: Any = None) -> Any:
        """获取值"""
        if isinstance(key, ContextKey):
            key_str = key.name
        else:
            key_str = str(key)
        return self.values.get(key_str, default)
    
    def with_metadata(self, metadata: Metadata) -> 'Context':
        """设置元数据并返回新的上下文"""
        new_context = self.copy()
        new_context.metadata = metadata.copy()
        return new_context
    
    def with_timeout(self, timeout: float) -> 'Context':
        """设置超时并返回新的上下文"""
        new_context = self.copy()
        new_context.timeout = timeout
        new_context.deadline = datetime.now() + timedelta(seconds=timeout)
        return new_context
    
    def with_deadline(self, deadline: datetime) -> 'Context':
        """设置截止时间并返回新的上下文"""
        new_context = self.copy()
        new_context.deadline = deadline
        # 计算剩余超时时间
        if deadline > datetime.now():
            new_context.timeout = (deadline - datetime.now()).total_seconds()
        else:
            new_context.timeout = 0
        return new_context
    
    def with_cancel(self) -> tuple['Context', Callable[[], None]]:
        """创建可取消的上下文"""
        new_context = self.copy()
        
        def cancel(reason: str = "cancelled"):
            new_context.cancelled = True
            new_context.cancel_reason = reason
        
        return new_context, cancel
    
    def is_done(self) -> bool:
        """检查上下文是否已完成（取消或超时）"""
        if self.cancelled:
            return True
        
        if self.deadline is not None and datetime.now() > self.deadline:
            return True
        
        return False
    
    def done_reason(self) -> Optional[str]:
        """获取完成原因"""
        if self.cancelled:
            return self.cancel_reason or "cancelled"
        
        if self.deadline is not None and datetime.now() > self.deadline:
            return "deadline exceeded"
        
        return None
    
    def remaining_time(self) -> Optional[float]:
        """获取剩余时间（秒）"""
        if self.deadline is None:
            return None
        
        remaining = (self.deadline - datetime.now()).total_seconds()
        return max(0, remaining)
    
    def copy(self) -> 'Context':
        """复制上下文"""
        return Context(
            request_id=self.request_id,
            correlation_id=self.correlation_id,
            created_at=self.created_at,
            deadline=self.deadline,
            timeout=self.timeout,
            metadata=self.metadata.copy() if self.metadata else None,
            values=deepcopy(self.values),
            cancelled=self.cancelled,
            cancel_reason=self.cancel_reason
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'request_id': self.request_id,
            'correlation_id': self.correlation_id,
            'created_at': self.created_at.isoformat(),
            'deadline': self.deadline.isoformat() if self.deadline else None,
            'timeout': self.timeout,
            'metadata': self.metadata.to_dict() if self.metadata else {},
            'values': self.values,
            'cancelled': self.cancelled,
            'cancel_reason': self.cancel_reason
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Context':
        """从字典创建上下文"""
        context = cls(
            request_id=data.get('request_id', str(uuid4())),
            correlation_id=data.get('correlation_id'),
            created_at=datetime.fromisoformat(data['created_at']) if data.get('created_at') else datetime.now(),
            deadline=datetime.fromisoformat(data['deadline']) if data.get('deadline') else None,
            timeout=data.get('timeout'),
            metadata=Metadata(data.get('metadata', {})),
            values=data.get('values', {}),
            cancelled=data.get('cancelled', False),
            cancel_reason=data.get('cancel_reason')
        )
        return context


# 上下文变量
_current_context: ContextVar[Optional[Context]] = ContextVar(
    'current_context',
    default=None
)


def get_context() -> Optional[Context]:
    """获取当前上下文"""
    return _current_context.get()


def set_context(context: Context) -> None:
    """设置当前上下文"""
    _current_context.set(context)
    
    # 同步元数据到元数据上下文
    if context.metadata:
        set_metadata(context.metadata)


def delete_context() -> None:
    """删除当前上下文"""
    _current_context.set(None)


def background() -> Context:
    """创建后台上下文 - 类似 go-micro 的 context.Background"""
    return Context()


def todo() -> Context:
    """创建待办上下文 - 类似 go-micro 的 context.TODO"""
    return Context(request_id="TODO")


def with_value(parent: Optional[Context], key: Union[str, ContextKey], value: Any) -> Context:
    """创建带值的上下文 - 类似 go-micro 的 context.WithValue"""
    if parent is None:
        parent = background()
    return parent.with_value(key, value)


def with_timeout(parent: Optional[Context], timeout: float) -> tuple[Context, Callable[[], None]]:
    """创建带超时的上下文 - 类似 go-micro 的 context.WithTimeout"""
    if parent is None:
        parent = background()
    
    context = parent.with_timeout(timeout)
    
    def cancel():
        context.cancelled = True
        context.cancel_reason = "timeout"
    
    return context, cancel


def with_deadline(parent: Optional[Context], deadline: datetime) -> tuple[Context, Callable[[], None]]:
    """创建带截止时间的上下文 - 类似 go-micro 的 context.WithDeadline"""
    if parent is None:
        parent = background()
    
    context = parent.with_deadline(deadline)
    
    def cancel():
        context.cancelled = True
        context.cancel_reason = "deadline exceeded"
    
    return context, cancel


def with_cancel(parent: Optional[Context]) -> tuple[Context, Callable[[], None]]:
    """创建可取消的上下文 - 类似 go-micro 的 context.WithCancel"""
    if parent is None:
        parent = background()
    
    return parent.with_cancel()


def value(context: Optional[Context], key: Union[str, ContextKey]) -> Any:
    """从上下文获取值 - 类似 go-micro 的 context.Value"""
    if context is None:
        return None
    return context.get_value(key)


@asynccontextmanager
async def with_context(context: Context):
    """在指定上下文中执行代码"""
    old_context = get_context()
    set_context(context)
    try:
        yield context
    finally:
        if old_context is not None:
            set_context(old_context)
        else:
            delete_context()


@asynccontextmanager
async def request_context(
    request_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
    timeout: Optional[float] = None,
    metadata: Optional[Metadata] = None,
    **values
) -> Context:
    """创建并设置请求上下文"""
    context = Context(
        request_id=request_id or str(uuid4()),
        correlation_id=correlation_id,
        timeout=timeout,
        metadata=metadata or Metadata(),
        values=values
    )
    
    async with with_context(context) as ctx:
        yield ctx


class ContextManager:
    """上下文管理器"""
    
    def __init__(self):
        self._contexts: Dict[str, Context] = {}
        self._default_timeout: Optional[float] = None
    
    def set_default_timeout(self, timeout: float) -> None:
        """设置默认超时时间"""
        self._default_timeout = timeout
    
    def create_context(
        self,
        request_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        timeout: Optional[float] = None,
        metadata: Optional[Metadata] = None,
        **values
    ) -> Context:
        """创建新的上下文"""
        if timeout is None:
            timeout = self._default_timeout
        
        context = Context(
            request_id=request_id or str(uuid4()),
            correlation_id=correlation_id,
            timeout=timeout,
            metadata=metadata or Metadata(),
            values=values
        )
        
        self._contexts[context.request_id] = context
        return context
    
    def get_context_by_id(self, request_id: str) -> Optional[Context]:
        """根据请求ID获取上下文"""
        return self._contexts.get(request_id)
    
    def remove_context(self, request_id: str) -> None:
        """移除上下文"""
        self._contexts.pop(request_id, None)
    
    def cleanup_expired(self) -> int:
        """清理过期的上下文"""
        expired_ids = []
        for request_id, context in self._contexts.items():
            if context.is_done():
                expired_ids.append(request_id)
        
        for request_id in expired_ids:
            self.remove_context(request_id)
        
        return len(expired_ids)
    
    def get_active_count(self) -> int:
        """获取活跃上下文数量"""
        return len([ctx for ctx in self._contexts.values() if not ctx.is_done()])
    
    def get_total_count(self) -> int:
        """获取总上下文数量"""
        return len(self._contexts)


# 全局上下文管理器
context_manager = ContextManager()


# 常用的上下文键
class CommonContextKeys:
    """常用的上下文键"""
    
    # 用户相关
    USER_ID = ContextKey[str]("user_id")
    USER_ROLES = ContextKey[list]("user_roles")
    USER_PERMISSIONS = ContextKey[list]("user_permissions")
    
    # 服务相关
    SERVICE_NAME = ContextKey[str]("service_name")
    SERVICE_VERSION = ContextKey[str]("service_version")
    SERVICE_NAMESPACE = ContextKey[str]("service_namespace")
    
    # 请求相关
    REQUEST_METHOD = ContextKey[str]("request_method")
    REQUEST_PATH = ContextKey[str]("request_path")
    REQUEST_HEADERS = ContextKey[dict]("request_headers")
    
    # 追踪相关
    TRACE_ID = ContextKey[str]("trace_id")
    SPAN_ID = ContextKey[str]("span_id")
    PARENT_SPAN_ID = ContextKey[str]("parent_span_id")
    
    # 客户端相关
    CLIENT_IP = ContextKey[str]("client_ip")
    CLIENT_USER_AGENT = ContextKey[str]("client_user_agent")
    
    # 数据库相关
    DB_TRANSACTION = ContextKey[Any]("db_transaction")
    DB_SESSION = ContextKey[Any]("db_session")


# 便捷函数
def get_request_id() -> Optional[str]:
    """获取当前请求ID"""
    context = get_context()
    return context.request_id if context else None


def get_correlation_id() -> Optional[str]:
    """获取当前关联ID"""
    context = get_context()
    return context.correlation_id if context else None


def get_user_id() -> Optional[str]:
    """获取当前用户ID"""
    context = get_context()
    if context:
        return context.get_value(CommonContextKeys.USER_ID)
    return None


def set_user_id(user_id: str) -> None:
    """设置当前用户ID"""
    context = get_context()
    if context:
        context.values[CommonContextKeys.USER_ID.name] = user_id


def get_trace_id() -> Optional[str]:
    """获取当前追踪ID"""
    context = get_context()
    if context:
        return context.get_value(CommonContextKeys.TRACE_ID)
    return None


def set_trace_id(trace_id: str) -> None:
    """设置当前追踪ID"""
    context = get_context()
    if context:
        context.values[CommonContextKeys.TRACE_ID.name] = trace_id


def is_cancelled() -> bool:
    """检查当前上下文是否已取消"""
    context = get_context()
    return context.cancelled if context else False


def is_deadline_exceeded() -> bool:
    """检查当前上下文是否已超时"""
    context = get_context()
    if context and context.deadline:
        return datetime.now() > context.deadline
    return False


def get_remaining_time() -> Optional[float]:
    """获取当前上下文的剩余时间"""
    context = get_context()
    return context.remaining_time() if context else None