"""性能分析模块 - 提供应用程序性能分析和监控功能"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
import cProfile
import pstats
import io
import threading
import time
import psutil
import asyncio
from pathlib import Path


@dataclass
class ProfileOptions:
    """性能分析选项"""
    name: str = "default"
    output_dir: str = "./profiles"
    sort_by: str = "cumulative"  # cumulative, time, calls
    top_functions: int = 20
    enable_memory: bool = True
    enable_cpu: bool = True


class Profile(ABC):
    """性能分析器接口"""
    
    @abstractmethod
    def start(self) -> None:
        """启动性能分析器"""
        pass
    
    @abstractmethod
    def stop(self) -> Dict[str, Any]:
        """停止性能分析器并返回结果"""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """返回性能分析器类型字符串"""
        pass
    
    @abstractmethod
    def is_running(self) -> bool:
        """检查是否正在运行"""
        pass


class CPUProfiler(Profile):
    """CPU 性能分析器"""
    
    def __init__(self, options: Optional[ProfileOptions] = None):
        self.options = options or ProfileOptions()
        self._profiler = None
        self._running = False
        self._start_time = None
        self._lock = threading.Lock()
    
    def start(self) -> None:
        """启动 CPU 性能分析"""
        with self._lock:
            if self._running:
                raise RuntimeError("Profiler is already running")
            
            self._profiler = cProfile.Profile()
            self._profiler.enable()
            self._start_time = time.time()
            self._running = True
    
    def stop(self) -> Dict[str, Any]:
        """停止 CPU 性能分析"""
        with self._lock:
            if not self._running:
                raise RuntimeError("Profiler is not running")
            
            self._profiler.disable()
            end_time = time.time()
            duration = end_time - self._start_time
            
            # 生成统计信息
            stats_stream = io.StringIO()
            stats = pstats.Stats(self._profiler, stream=stats_stream)
            stats.sort_stats(self.options.sort_by)
            stats.print_stats(self.options.top_functions)
            
            # 保存到文件
            output_dir = Path(self.options.output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            
            profile_file = output_dir / f"{self.options.name}_cpu_{int(time.time())}.prof"
            self._profiler.dump_stats(str(profile_file))
            
            # 保存文本报告
            report_file = output_dir / f"{self.options.name}_cpu_{int(time.time())}.txt"
            with open(report_file, 'w') as f:
                f.write(stats_stream.getvalue())
            
            self._running = False
            
            return {
                "type": "cpu",
                "duration": duration,
                "profile_file": str(profile_file),
                "report_file": str(report_file),
                "stats": stats_stream.getvalue(),
                "function_count": len(stats.stats)
            }
    
    def string(self) -> str:
        """返回性能分析器类型字符串"""
        return "cpu"
    
    def is_running(self) -> bool:
        """检查是否正在运行"""
        return self._running


class MemoryProfiler(Profile):
    """内存性能分析器"""
    
    def __init__(self, options: Optional[ProfileOptions] = None):
        self.options = options or ProfileOptions()
        self._running = False
        self._start_time = None
        self._start_memory = None
        self._memory_samples = []
        self._sampling_task = None
        self._sampling_interval = 0.1  # 100ms
        self._lock = threading.Lock()
        self._process = psutil.Process()
    
    def start(self) -> None:
        """启动内存性能分析"""
        with self._lock:
            if self._running:
                raise RuntimeError("Memory profiler is already running")
            
            self._start_time = time.time()
            try:
                self._start_memory = self._process.memory_info().rss
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                self._start_memory = 0
            
            self._memory_samples = []
            self._running = True
            
            # 启动内存采样任务
            self._sampling_task = asyncio.create_task(self._sample_memory())
    
    async def _sample_memory(self) -> None:
        """内存采样循环"""
        while self._running:
            try:
                memory_info = self._process.memory_info()
                sample = {
                    "timestamp": time.time(),
                    "rss": memory_info.rss,
                    "vms": memory_info.vms
                }
                self._memory_samples.append(sample)
                await asyncio.sleep(self._sampling_interval)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                await asyncio.sleep(self._sampling_interval)
            except asyncio.CancelledError:
                break
    
    def stop(self) -> Dict[str, Any]:
        """停止内存性能分析"""
        with self._lock:
            if not self._running:
                raise RuntimeError("Memory profiler is not running")
            
            end_time = time.time()
            duration = end_time - self._start_time
            
            # 停止采样任务
            if self._sampling_task:
                self._sampling_task.cancel()
            
            try:
                end_memory = self._process.memory_info().rss
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                end_memory = 0
            
            # 计算统计信息
            if self._memory_samples:
                max_memory = max(sample["rss"] for sample in self._memory_samples)
                min_memory = min(sample["rss"] for sample in self._memory_samples)
                avg_memory = sum(sample["rss"] for sample in self._memory_samples) / len(self._memory_samples)
            else:
                max_memory = min_memory = avg_memory = 0
            
            # 保存报告
            output_dir = Path(self.options.output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            
            report_file = output_dir / f"{self.options.name}_memory_{int(time.time())}.txt"
            with open(report_file, 'w') as f:
                f.write(f"Memory Profile Report\n")
                f.write(f"Duration: {duration:.2f} seconds\n")
                f.write(f"Start Memory: {self._start_memory / 1024 / 1024:.2f} MB\n")
                f.write(f"End Memory: {end_memory / 1024 / 1024:.2f} MB\n")
                f.write(f"Memory Change: {(end_memory - self._start_memory) / 1024 / 1024:.2f} MB\n")
                f.write(f"Max Memory: {max_memory / 1024 / 1024:.2f} MB\n")
                f.write(f"Min Memory: {min_memory / 1024 / 1024:.2f} MB\n")
                f.write(f"Avg Memory: {avg_memory / 1024 / 1024:.2f} MB\n")
                f.write(f"Samples: {len(self._memory_samples)}\n")
            
            self._running = False
            
            return {
                "type": "memory",
                "duration": duration,
                "start_memory": self._start_memory,
                "end_memory": end_memory,
                "memory_change": end_memory - self._start_memory,
                "max_memory": max_memory,
                "min_memory": min_memory,
                "avg_memory": avg_memory,
                "samples": len(self._memory_samples),
                "report_file": str(report_file)
            }
    
    def string(self) -> str:
        """返回性能分析器类型字符串"""
        return "memory"
    
    def is_running(self) -> bool:
        """检查是否正在运行"""
        return self._running


class CompositeProfiler(Profile):
    """组合性能分析器"""
    
    def __init__(self, options: Optional[ProfileOptions] = None):
        self.options = options or ProfileOptions()
        self._profilers = []
        
        if self.options.enable_cpu:
            self._profilers.append(CPUProfiler(options))
        
        if self.options.enable_memory:
            self._profilers.append(MemoryProfiler(options))
        
        self._running = False
    
    def start(self) -> None:
        """启动所有性能分析器"""
        if self._running:
            raise RuntimeError("Composite profiler is already running")
        
        for profiler in self._profilers:
            profiler.start()
        
        self._running = True
    
    def stop(self) -> Dict[str, Any]:
        """停止所有性能分析器"""
        if not self._running:
            raise RuntimeError("Composite profiler is not running")
        
        results = {}
        for profiler in self._profilers:
            try:
                result = profiler.stop()
                results[result["type"]] = result
            except Exception as e:
                results[profiler.string()] = {"error": str(e)}
        
        self._running = False
        
        return {
            "type": "composite",
            "results": results,
            "profilers": [p.string() for p in self._profilers]
        }
    
    def string(self) -> str:
        """返回性能分析器类型字符串"""
        return "composite"
    
    def is_running(self) -> bool:
        """检查是否正在运行"""
        return self._running


class NoopProfiler(Profile):
    """空操作性能分析器"""
    
    def start(self) -> None:
        """启动性能分析器"""
        pass
    
    def stop(self) -> Dict[str, Any]:
        """停止性能分析器"""
        return {
            "type": "noop",
            "message": "No profiling performed"
        }
    
    def string(self) -> str:
        """返回性能分析器类型字符串"""
        return "noop"
    
    def is_running(self) -> bool:
        """检查是否正在运行"""
        return False


class ProfilerFactory:
    """性能分析器工厂"""
    
    _profilers = {
        "cpu": CPUProfiler,
        "memory": MemoryProfiler,
        "composite": CompositeProfiler,
        "noop": NoopProfiler
    }
    
    @classmethod
    def create(cls, profiler_type: str = "composite", 
               options: Optional[ProfileOptions] = None) -> Profile:
        """创建性能分析器实例"""
        if profiler_type not in cls._profilers:
            raise ValueError(f"Unknown profiler type: {profiler_type}")
        
        return cls._profilers[profiler_type](options)
    
    @classmethod
    def register(cls, profiler_type: str, profiler_class: type):
        """注册新的性能分析器类型"""
        cls._profilers[profiler_type] = profiler_class


class ProfileContext:
    """性能分析上下文管理器"""
    
    def __init__(self, profiler: Profile):
        self._profiler = profiler
        self._result = None
    
    def __enter__(self) -> Profile:
        self._profiler.start()
        return self._profiler
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self._result = self._profiler.stop()
    
    @property
    def result(self) -> Optional[Dict[str, Any]]:
        """获取分析结果"""
        return self._result


# 默认性能分析器实例
DefaultProfile: Profile = NoopProfiler()


# 便捷函数
def create_profiler(profiler_type: str = "composite",
                   options: Optional[ProfileOptions] = None) -> Profile:
    """创建性能分析器"""
    return ProfilerFactory.create(profiler_type, options)


def profile_context(profiler_type: str = "composite",
                   options: Optional[ProfileOptions] = None) -> ProfileContext:
    """创建性能分析上下文管理器"""
    profiler = create_profiler(profiler_type, options)
    return ProfileContext(profiler)


def profile(profiler_type: str = "composite", 
           options: Optional[ProfileOptions] = None):
    """性能分析装饰器"""
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            async def async_wrapper(*args, **kwargs):
                with profile_context(profiler_type, options) as ctx:
                    result = await func(*args, **kwargs)
                return result, ctx.result
            return async_wrapper
        else:
            def sync_wrapper(*args, **kwargs):
                with profile_context(profiler_type, options) as ctx:
                    result = func(*args, **kwargs)
                return result, ctx.result
            return sync_wrapper
    return decorator


__all__ = [
    "Profile",
    "ProfileOptions",
    "CPUProfiler",
    "MemoryProfiler",
    "CompositeProfiler",
    "NoopProfiler",
    "ProfilerFactory",
    "ProfileContext",
    "DefaultProfile",
    "create_profiler",
    "profile_context",
    "profile"
]