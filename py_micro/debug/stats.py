"""运行时统计模块 - 提供系统性能和运行时统计信息"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime, timezone
import time
import psutil
import threading
import asyncio
from collections import deque
import gc


@dataclass
class Stat:
    """运行时统计信息"""
    timestamp: int  # Unix 时间戳（秒）
    started: int    # 启动时间 Unix 时间戳（秒）
    uptime: int     # 运行时间（秒）
    memory: int     # 内存使用量（字节）
    threads: int    # 线程数量
    gc_time: int    # 垃圾回收时间（纳秒）
    requests: int   # 总请求数
    errors: int     # 总错误数
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "timestamp": self.timestamp,
            "started": self.started,
            "uptime": self.uptime,
            "memory": self.memory,
            "threads": self.threads,
            "gc_time": self.gc_time,
            "requests": self.requests,
            "errors": self.errors,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Stat':
        """从字典创建统计信息"""
        return cls(
            timestamp=data["timestamp"],
            started=data["started"],
            uptime=data["uptime"],
            memory=data["memory"],
            threads=data["threads"],
            gc_time=data["gc_time"],
            requests=data["requests"],
            errors=data["errors"],
            metadata=data.get("metadata", {})
        )


class Stats(ABC):
    """统计接口"""
    
    @abstractmethod
    async def read(self) -> List[Stat]:
        """读取统计快照"""
        pass
    
    @abstractmethod
    async def write(self, stat: Stat) -> None:
        """写入统计快照"""
        pass
    
    @abstractmethod
    async def record(self, error: Optional[Exception] = None) -> None:
        """记录请求"""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """返回统计类型字符串"""
        pass


class DefaultStats(Stats):
    """默认统计实现"""
    
    def __init__(self, size: int = 100):
        self._size = size
        self._stats = deque(maxlen=size)
        self._start_time = int(time.time())
        self._requests = 0
        self._errors = 0
        self._lock = threading.RLock()
        self._process = psutil.Process()
        
        # 启动定期收集统计信息的任务
        self._collection_task = None
        self._collection_interval = 60  # 60秒收集一次
        self._running = False
    
    async def start_collection(self, interval: int = 60) -> None:
        """启动统计信息收集"""
        self._collection_interval = interval
        self._running = True
        self._collection_task = asyncio.create_task(self._collect_loop())
    
    async def stop_collection(self) -> None:
        """停止统计信息收集"""
        self._running = False
        if self._collection_task:
            self._collection_task.cancel()
            try:
                await self._collection_task
            except asyncio.CancelledError:
                pass
    
    async def _collect_loop(self) -> None:
        """统计信息收集循环"""
        while self._running:
            try:
                stat = self._create_current_stat()
                await self.write(stat)
                await asyncio.sleep(self._collection_interval)
            except asyncio.CancelledError:
                break
            except Exception:
                # 忽略收集过程中的错误
                await asyncio.sleep(self._collection_interval)
    
    def _create_current_stat(self) -> Stat:
        """创建当前统计信息"""
        now = int(time.time())
        
        # 获取内存信息
        try:
            memory_info = self._process.memory_info()
            memory_usage = memory_info.rss  # 物理内存使用量
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            memory_usage = 0
        
        # 获取线程数
        try:
            thread_count = self._process.num_threads()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            thread_count = threading.active_count()
        
        # 获取垃圾回收统计
        gc_stats = gc.get_stats()
        gc_time = sum(stat.get('time', 0) for stat in gc_stats) * 1_000_000_000  # 转换为纳秒
        
        with self._lock:
            return Stat(
                timestamp=now,
                started=self._start_time,
                uptime=now - self._start_time,
                memory=memory_usage,
                threads=thread_count,
                gc_time=int(gc_time),
                requests=self._requests,
                errors=self._errors
            )
    
    async def read(self) -> List[Stat]:
        """读取统计快照"""
        with self._lock:
            return list(self._stats)
    
    async def write(self, stat: Stat) -> None:
        """写入统计快照"""
        with self._lock:
            self._stats.append(stat)
    
    async def record(self, error: Optional[Exception] = None) -> None:
        """记录请求"""
        with self._lock:
            self._requests += 1
            if error is not None:
                self._errors += 1
    
    def string(self) -> str:
        """返回统计类型字符串"""
        return "default"
    
    def get_current_stat(self) -> Stat:
        """获取当前统计信息"""
        return self._create_current_stat()
    
    def get_summary(self) -> Dict[str, Any]:
        """获取统计摘要"""
        current = self._create_current_stat()
        with self._lock:
            stats_list = list(self._stats)
        
        if not stats_list:
            return current.to_dict()
        
        # 计算平均值和趋势
        avg_memory = sum(s.memory for s in stats_list) / len(stats_list)
        avg_threads = sum(s.threads for s in stats_list) / len(stats_list)
        
        return {
            "current": current.to_dict(),
            "average": {
                "memory": int(avg_memory),
                "threads": int(avg_threads)
            },
            "total_snapshots": len(stats_list),
            "collection_interval": self._collection_interval
        }


class MemoryStats(Stats):
    """内存统计实现"""
    
    def __init__(self, size: int = 100):
        self._size = size
        self._stats = deque(maxlen=size)
        self._lock = threading.RLock()
    
    async def read(self) -> List[Stat]:
        """读取统计快照"""
        with self._lock:
            return list(self._stats)
    
    async def write(self, stat: Stat) -> None:
        """写入统计快照"""
        with self._lock:
            self._stats.append(stat)
    
    async def record(self, error: Optional[Exception] = None) -> None:
        """记录请求"""
        # 内存实现不做实际记录
        pass
    
    def string(self) -> str:
        """返回统计类型字符串"""
        return "memory"


class NoopStats(Stats):
    """空操作统计实现"""
    
    async def read(self) -> List[Stat]:
        """读取统计快照"""
        return []
    
    async def write(self, stat: Stat) -> None:
        """写入统计快照"""
        pass
    
    async def record(self, error: Optional[Exception] = None) -> None:
        """记录请求"""
        pass
    
    def string(self) -> str:
        """返回统计类型字符串"""
        return "noop"


class StatsFactory:
    """统计工厂"""
    
    _stats = {
        "default": DefaultStats,
        "memory": MemoryStats,
        "noop": NoopStats
    }
    
    @classmethod
    def create(cls, stats_type: str = "default", **kwargs) -> Stats:
        """创建统计实例"""
        if stats_type not in cls._stats:
            raise ValueError(f"Unknown stats type: {stats_type}")
        
        return cls._stats[stats_type](**kwargs)
    
    @classmethod
    def register(cls, stats_type: str, stats_class: type):
        """注册新的统计类型"""
        cls._stats[stats_type] = stats_class


# 默认统计实例
DefaultStats: Stats = DefaultStats()


# 便捷函数
async def read_stats() -> List[Stat]:
    """读取统计信息"""
    return await DefaultStats.read()


async def record_request(error: Optional[Exception] = None) -> None:
    """记录请求"""
    await DefaultStats.record(error)


async def get_current_stats() -> Stat:
    """获取当前统计信息"""
    if isinstance(DefaultStats, DefaultStats):
        return DefaultStats.get_current_stat()
    else:
        # 为其他实现创建基本统计信息
        now = int(time.time())
        return Stat(
            timestamp=now,
            started=now,
            uptime=0,
            memory=0,
            threads=0,
            gc_time=0,
            requests=0,
            errors=0
        )


__all__ = [
    "Stats",
    "Stat",
    "DefaultStats",
    "MemoryStats",
    "NoopStats",
    "StatsFactory",
    "read_stats",
    "record_request",
    "get_current_stats"
]