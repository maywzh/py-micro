"""分布式追踪模块 - 提供请求追踪和性能监控功能"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple, ContextManager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import time
import uuid
import threading
from collections import deque
from contextvars import ContextVar
import asyncio


class SpanType(Enum):
    """Span 类型"""
    REQUEST_INBOUND = "request_inbound"    # 处理入站请求
    REQUEST_OUTBOUND = "request_outbound"  # 发起出站请求
    DATABASE = "database"                  # 数据库操作
    CACHE = "cache"                       # 缓存操作
    MESSAGE = "message"                   # 消息处理
    CUSTOM = "custom"                     # 自定义操作


@dataclass
class Span:
    """追踪 Span"""
    trace_id: str           # 追踪ID
    span_id: str            # Span ID
    parent_id: Optional[str] = None  # 父 Span ID
    name: str = ""          # Span 名称
    started: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    duration: int = 0       # 持续时间（纳秒）
    span_type: SpanType = SpanType.CUSTOM
    metadata: Dict[str, str] = field(default_factory=dict)
    tags: Dict[str, Any] = field(default_factory=dict)
    logs: List[Dict[str, Any]] = field(default_factory=list)
    status: str = "ok"      # ok, error, timeout
    
    def __post_init__(self):
        if not self.span_id:
            self.span_id = str(uuid.uuid4())
    
    def finish(self, end_time: Optional[datetime] = None) -> None:
        """结束 Span"""
        if end_time is None:
            end_time = datetime.now(timezone.utc)
        
        duration_seconds = (end_time - self.started).total_seconds()
        self.duration = int(duration_seconds * 1_000_000_000)  # 转换为纳秒
    
    def set_tag(self, key: str, value: Any) -> None:
        """设置标签"""
        self.tags[key] = value
    
    def set_status(self, status: str) -> None:
        """设置状态"""
        self.status = status
    
    def log(self, message: str, **kwargs) -> None:
        """添加日志"""
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": message,
            **kwargs
        }
        self.logs.append(log_entry)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "started": self.started.isoformat(),
            "duration": self.duration,
            "type": self.span_type.value,
            "metadata": self.metadata,
            "tags": self.tags,
            "logs": self.logs,
            "status": self.status
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Span':
        """从字典创建 Span"""
        started = datetime.fromisoformat(data["started"])
        span_type = SpanType(data.get("type", "custom"))
        
        return cls(
            trace_id=data["trace_id"],
            span_id=data["span_id"],
            parent_id=data.get("parent_id"),
            name=data.get("name", ""),
            started=started,
            duration=data.get("duration", 0),
            span_type=span_type,
            metadata=data.get("metadata", {}),
            tags=data.get("tags", {}),
            logs=data.get("logs", []),
            status=data.get("status", "ok")
        )


class ReadOptions:
    """读取选项"""
    
    def __init__(self,
                 trace_id: Optional[str] = None,
                 span_id: Optional[str] = None,
                 limit: int = 100,
                 since: Optional[datetime] = None,
                 until: Optional[datetime] = None):
        self.trace_id = trace_id
        self.span_id = span_id
        self.limit = limit
        self.since = since
        self.until = until


class Tracer(ABC):
    """追踪器接口"""
    
    @abstractmethod
    def start_span(self, name: str, 
                   parent_span: Optional[Span] = None,
                   span_type: SpanType = SpanType.CUSTOM,
                   **kwargs) -> Span:
        """开始一个新的 Span"""
        pass
    
    @abstractmethod
    async def finish_span(self, span: Span) -> None:
        """结束 Span"""
        pass
    
    @abstractmethod
    async def read(self, options: Optional[ReadOptions] = None) -> List[Span]:
        """读取追踪信息"""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """返回追踪器类型字符串"""
        pass


class SpanContext:
    """Span 上下文管理器"""
    
    def __init__(self, tracer: Tracer, span: Span):
        self._tracer = tracer
        self._span = span
        self._start_time = None
    
    def __enter__(self) -> Span:
        self._start_time = time.time()
        return self._span
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self._span.set_status("error")
            self._span.set_tag("error", True)
            self._span.set_tag("error.type", exc_type.__name__)
            self._span.set_tag("error.message", str(exc_val))
        
        self._span.finish()
        asyncio.create_task(self._tracer.finish_span(self._span))


class MemoryTracer(Tracer):
    """内存追踪器实现"""
    
    def __init__(self, size: int = 1000):
        self._size = size
        self._spans = deque(maxlen=size)
        self._lock = threading.RLock()
    
    def start_span(self, name: str,
                   parent_span: Optional[Span] = None,
                   span_type: SpanType = SpanType.CUSTOM,
                   **kwargs) -> Span:
        """开始一个新的 Span"""
        # 获取或生成 trace_id
        if parent_span:
            trace_id = parent_span.trace_id
            parent_id = parent_span.span_id
        else:
            trace_id = str(uuid.uuid4())
            parent_id = None
        
        span = Span(
            trace_id=trace_id,
            span_id=str(uuid.uuid4()),
            parent_id=parent_id,
            name=name,
            span_type=span_type,
            **kwargs
        )
        
        return span
    
    async def finish_span(self, span: Span) -> None:
        """结束 Span"""
        with self._lock:
            self._spans.append(span)
    
    async def read(self, options: Optional[ReadOptions] = None) -> List[Span]:
        """读取追踪信息"""
        if options is None:
            options = ReadOptions()
        
        with self._lock:
            spans = list(self._spans)
        
        # 过滤条件
        if options.trace_id:
            spans = [s for s in spans if s.trace_id == options.trace_id]
        
        if options.span_id:
            spans = [s for s in spans if s.span_id == options.span_id]
        
        if options.since:
            spans = [s for s in spans if s.started >= options.since]
        
        if options.until:
            spans = [s for s in spans if s.started <= options.until]
        
        # 按时间排序并限制数量
        spans.sort(key=lambda s: s.started, reverse=True)
        return spans[:options.limit]
    
    def string(self) -> str:
        """返回追踪器类型字符串"""
        return "memory"
    
    def trace(self, name: str, 
              parent_span: Optional[Span] = None,
              span_type: SpanType = SpanType.CUSTOM) -> ContextManager[Span]:
        """创建追踪上下文管理器"""
        span = self.start_span(name, parent_span, span_type)
        return SpanContext(self, span)


class NoopTracer(Tracer):
    """空操作追踪器"""
    
    def start_span(self, name: str,
                   parent_span: Optional[Span] = None,
                   span_type: SpanType = SpanType.CUSTOM,
                   **kwargs) -> Span:
        """开始一个新的 Span"""
        return Span(
            trace_id="noop",
            span_id="noop",
            name=name,
            span_type=span_type
        )
    
    async def finish_span(self, span: Span) -> None:
        """结束 Span"""
        pass
    
    async def read(self, options: Optional[ReadOptions] = None) -> List[Span]:
        """读取追踪信息"""
        return []
    
    def string(self) -> str:
        """返回追踪器类型字符串"""
        return "noop"


class TracerFactory:
    """追踪器工厂"""
    
    _tracers = {
        "memory": MemoryTracer,
        "noop": NoopTracer
    }
    
    @classmethod
    def create(cls, tracer_type: str = "memory", **kwargs) -> Tracer:
        """创建追踪器实例"""
        if tracer_type not in cls._tracers:
            raise ValueError(f"Unknown tracer type: {tracer_type}")
        
        return cls._tracers[tracer_type](**kwargs)
    
    @classmethod
    def register(cls, tracer_type: str, tracer_class: type):
        """注册新的追踪器类型"""
        cls._tracers[tracer_type] = tracer_class


# 上下文变量用于存储当前 Span
_current_span: ContextVar[Optional[Span]] = ContextVar('current_span', default=None)


def get_current_span() -> Optional[Span]:
    """获取当前 Span"""
    return _current_span.get()


def set_current_span(span: Optional[Span]) -> None:
    """设置当前 Span"""
    _current_span.set(span)


def from_context(metadata: Dict[str, str]) -> Tuple[Optional[str], Optional[str]]:
    """从上下文元数据中提取追踪信息"""
    trace_id = metadata.get("trace-id") or metadata.get("x-trace-id")
    span_id = metadata.get("span-id") or metadata.get("x-span-id")
    return trace_id, span_id


def to_context(trace_id: str, span_id: str) -> Dict[str, str]:
    """将追踪信息添加到上下文元数据"""
    return {
        "trace-id": trace_id,
        "span-id": span_id
    }


# 默认追踪器实例
DefaultTracer: Tracer = MemoryTracer()


# 便捷函数
def start_span(name: str,
               parent_span: Optional[Span] = None,
               span_type: SpanType = SpanType.CUSTOM) -> Span:
    """开始新的 Span"""
    if parent_span is None:
        parent_span = get_current_span()
    
    span = DefaultTracer.start_span(name, parent_span, span_type)
    set_current_span(span)
    return span


async def finish_span(span: Span) -> None:
    """结束 Span"""
    await DefaultTracer.finish_span(span)
    
    # 如果这是当前 Span，则清除
    if get_current_span() == span:
        set_current_span(span.parent_id and get_span_by_id(span.parent_id))


def get_span_by_id(span_id: str) -> Optional[Span]:
    """根据 ID 获取 Span（简化实现）"""
    # 这里应该从追踪器中查找，简化实现返回 None
    return None


def trace(name: str, span_type: SpanType = SpanType.CUSTOM):
    """追踪装饰器"""
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            async def async_wrapper(*args, **kwargs):
                span = start_span(name, span_type=span_type)
                try:
                    result = await func(*args, **kwargs)
                    span.set_status("ok")
                    return result
                except Exception as e:
                    span.set_status("error")
                    span.set_tag("error", True)
                    span.set_tag("error.message", str(e))
                    raise
                finally:
                    span.finish()
                    await finish_span(span)
            return async_wrapper
        else:
            def sync_wrapper(*args, **kwargs):
                span = start_span(name, span_type=span_type)
                try:
                    result = func(*args, **kwargs)
                    span.set_status("ok")
                    return result
                except Exception as e:
                    span.set_status("error")
                    span.set_tag("error", True)
                    span.set_tag("error.message", str(e))
                    raise
                finally:
                    span.finish()
                    asyncio.create_task(finish_span(span))
            return sync_wrapper
    return decorator


__all__ = [
    "Tracer",
    "Span",
    "SpanType",
    "ReadOptions",
    "SpanContext",
    "MemoryTracer",
    "NoopTracer",
    "TracerFactory",
    "DefaultTracer",
    "get_current_span",
    "set_current_span",
    "from_context",
    "to_context",
    "start_span",
    "finish_span",
    "trace"
]