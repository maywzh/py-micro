"""调试日志模块 - 提供日志记录和读取功能"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Callable, AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import asyncio
from collections import deque
import threading
from enum import Enum


class LogLevel(Enum):
    """日志级别"""
    DEBUG = "debug"
    INFO = "info"
    WARN = "warn"
    ERROR = "error"
    FATAL = "fatal"


@dataclass
class Record:
    """日志记录条目"""
    timestamp: datetime
    metadata: Dict[str, str] = field(default_factory=dict)
    message: Any = None
    level: LogLevel = LogLevel.INFO
    
    def __post_init__(self):
        if self.timestamp.tzinfo is None:
            self.timestamp = self.timestamp.replace(tzinfo=timezone.utc)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
            "message": self.message,
            "level": self.level.value
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Record':
        """从字典创建记录"""
        timestamp = datetime.fromisoformat(data["timestamp"])
        level = LogLevel(data.get("level", "info"))
        return cls(
            timestamp=timestamp,
            metadata=data.get("metadata", {}),
            message=data.get("message"),
            level=level
        )


class ReadOptions:
    """读取选项"""
    
    def __init__(self, 
                 count: int = 100,
                 since: Optional[datetime] = None,
                 until: Optional[datetime] = None,
                 level: Optional[LogLevel] = None,
                 reverse: bool = False):
        self.count = count
        self.since = since
        self.until = until
        self.level = level
        self.reverse = reverse


class Stream(ABC):
    """日志流接口"""
    
    @abstractmethod
    async def __aiter__(self) -> AsyncIterator[Record]:
        """异步迭代器"""
        pass
    
    @abstractmethod
    async def stop(self) -> None:
        """停止流"""
        pass
    
    @abstractmethod
    def is_stopped(self) -> bool:
        """检查是否已停止"""
        pass


class Log(ABC):
    """调试日志接口"""
    
    @abstractmethod
    async def read(self, options: Optional[ReadOptions] = None) -> List[Record]:
        """读取日志条目"""
        pass
    
    @abstractmethod
    async def write(self, record: Record) -> None:
        """写入记录到日志"""
        pass
    
    @abstractmethod
    async def stream(self) -> Stream:
        """获取日志流"""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """返回日志类型字符串"""
        pass


class MemoryStream(Stream):
    """内存日志流实现"""
    
    def __init__(self, log: 'MemoryLog'):
        self._log = log
        self._queue = asyncio.Queue()
        self._stopped = False
        self._task = None
    
    async def __aiter__(self) -> AsyncIterator[Record]:
        """异步迭代器"""
        while not self._stopped:
            try:
                record = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                yield record
            except asyncio.TimeoutError:
                continue
    
    async def stop(self) -> None:
        """停止流"""
        self._stopped = True
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
    
    def is_stopped(self) -> bool:
        """检查是否已停止"""
        return self._stopped
    
    async def _put_record(self, record: Record) -> None:
        """放入记录到队列"""
        if not self._stopped:
            try:
                self._queue.put_nowait(record)
            except asyncio.QueueFull:
                # 队列满时丢弃最旧的记录
                try:
                    self._queue.get_nowait()
                    self._queue.put_nowait(record)
                except asyncio.QueueEmpty:
                    pass


class MemoryLog(Log):
    """内存日志实现"""
    
    def __init__(self, size: int = 1024):
        self._size = size
        self._records = deque(maxlen=size)
        self._streams: List[MemoryStream] = []
        self._lock = threading.RLock()
    
    async def read(self, options: Optional[ReadOptions] = None) -> List[Record]:
        """读取日志条目"""
        if options is None:
            options = ReadOptions()
        
        with self._lock:
            records = list(self._records)
        
        # 过滤条件
        if options.since:
            records = [r for r in records if r.timestamp >= options.since]
        
        if options.until:
            records = [r for r in records if r.timestamp <= options.until]
        
        if options.level:
            records = [r for r in records if r.level == options.level]
        
        # 排序
        if options.reverse:
            records.reverse()
        
        # 限制数量
        return records[:options.count]
    
    async def write(self, record: Record) -> None:
        """写入记录到日志"""
        with self._lock:
            self._records.append(record)
            
            # 通知所有流
            for stream in self._streams[:]:
                if stream.is_stopped():
                    self._streams.remove(stream)
                else:
                    await stream._put_record(record)
    
    async def stream(self) -> Stream:
        """获取日志流"""
        stream = MemoryStream(self)
        with self._lock:
            self._streams.append(stream)
        return stream
    
    def string(self) -> str:
        """返回日志类型字符串"""
        return "memory"
    
    def size(self) -> int:
        """获取当前记录数量"""
        with self._lock:
            return len(self._records)


class NoopLog(Log):
    """空操作日志实现"""
    
    async def read(self, options: Optional[ReadOptions] = None) -> List[Record]:
        """读取日志条目"""
        return []
    
    async def write(self, record: Record) -> None:
        """写入记录到日志"""
        pass
    
    async def stream(self) -> Stream:
        """获取日志流"""
        return NoopStream()
    
    def string(self) -> str:
        """返回日志类型字符串"""
        return "noop"


class NoopStream(Stream):
    """空操作日志流"""
    
    def __init__(self):
        self._stopped = False
    
    async def __aiter__(self) -> AsyncIterator[Record]:
        """异步迭代器"""
        return
        yield  # 使其成为生成器
    
    async def stop(self) -> None:
        """停止流"""
        self._stopped = True
    
    def is_stopped(self) -> bool:
        """检查是否已停止"""
        return self._stopped


# 格式化函数类型
FormatFunc = Callable[[Record], str]


def text_format(record: Record) -> str:
    """文本格式化"""
    timestamp = record.timestamp.strftime("%Y-%m-%d %H:%M:%S")
    level = record.level.value.upper()
    return f"[{timestamp}] {level}: {record.message}"


def json_format(record: Record) -> str:
    """JSON格式化"""
    return json.dumps(record.to_dict(), ensure_ascii=False)


class LogFactory:
    """日志工厂"""
    
    _logs = {
        "memory": MemoryLog,
        "noop": NoopLog
    }
    
    @classmethod
    def create(cls, log_type: str = "memory", **kwargs) -> Log:
        """创建日志实例"""
        if log_type not in cls._logs:
            raise ValueError(f"Unknown log type: {log_type}")
        
        return cls._logs[log_type](**kwargs)
    
    @classmethod
    def register(cls, log_type: str, log_class: type):
        """注册新的日志类型"""
        cls._logs[log_type] = log_class


# 默认配置
DEFAULT_SIZE = 1024
DEFAULT_FORMAT = text_format

# 默认日志实例
DefaultLog: Log = MemoryLog(DEFAULT_SIZE)


# 便捷函数
async def read_logs(options: Optional[ReadOptions] = None) -> List[Record]:
    """读取日志"""
    return await DefaultLog.read(options)


async def write_log(message: Any, 
                   level: LogLevel = LogLevel.INFO,
                   metadata: Optional[Dict[str, str]] = None) -> None:
    """写入日志"""
    record = Record(
        timestamp=datetime.now(timezone.utc),
        message=message,
        level=level,
        metadata=metadata or {}
    )
    await DefaultLog.write(record)


async def debug(message: Any, metadata: Optional[Dict[str, str]] = None) -> None:
    """写入调试日志"""
    await write_log(message, LogLevel.DEBUG, metadata)


async def info(message: Any, metadata: Optional[Dict[str, str]] = None) -> None:
    """写入信息日志"""
    await write_log(message, LogLevel.INFO, metadata)


async def warn(message: Any, metadata: Optional[Dict[str, str]] = None) -> None:
    """写入警告日志"""
    await write_log(message, LogLevel.WARN, metadata)


async def error(message: Any, metadata: Optional[Dict[str, str]] = None) -> None:
    """写入错误日志"""
    await write_log(message, LogLevel.ERROR, metadata)


async def fatal(message: Any, metadata: Optional[Dict[str, str]] = None) -> None:
    """写入致命错误日志"""
    await write_log(message, LogLevel.FATAL, metadata)


__all__ = [
    "Log",
    "Record",
    "Stream",
    "LogLevel",
    "ReadOptions",
    "MemoryLog",
    "NoopLog",
    "LogFactory",
    "FormatFunc",
    "text_format",
    "json_format",
    "DefaultLog",
    "DEFAULT_SIZE",
    "DEFAULT_FORMAT",
    "read_logs",
    "write_log",
    "debug",
    "info",
    "warn",
    "error",
    "fatal"
]