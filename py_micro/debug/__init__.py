"""调试工具模块 - 提供日志、统计、追踪和性能分析功能"""

from .log import (
    Log, Record, Stream, LogLevel, ReadOptions as LogReadOptions,
    MemoryLog, NoopLog, LogFactory, FormatFunc, text_format, json_format,
    DefaultLog, read_logs, write_log, debug, info, warn, error, fatal
)
from .stats import (
    Stats, Stat, DefaultStats as DefaultStatsImpl, MemoryStats, NoopStats,
    StatsFactory, read_stats, record_request, get_current_stats
)
from .trace import (
    Tracer, Span, SpanType, ReadOptions as TraceReadOptions, SpanContext,
    MemoryTracer, NoopTracer, TracerFactory, DefaultTracer,
    get_current_span, set_current_span, from_context, to_context,
    start_span, finish_span, trace
)
from .profile import (
    Profile, ProfileOptions, CPUProfiler, MemoryProfiler, CompositeProfiler,
    NoopProfiler, ProfilerFactory, ProfileContext, DefaultProfile,
    create_profiler, profile_context, profile
)

# 重新导出默认实例，避免命名冲突
DefaultStats = DefaultStatsImpl

__all__ = [
    # Log 模块
    "Log", "Record", "Stream", "LogLevel", "LogReadOptions",
    "MemoryLog", "NoopLog", "LogFactory", "FormatFunc", "text_format", "json_format",
    "DefaultLog", "read_logs", "write_log", "debug", "info", "warn", "error", "fatal",
    
    # Stats 模块
    "Stats", "Stat", "DefaultStats", "MemoryStats", "NoopStats",
    "StatsFactory", "read_stats", "record_request", "get_current_stats",
    
    # Trace 模块
    "Tracer", "Span", "SpanType", "TraceReadOptions", "SpanContext",
    "MemoryTracer", "NoopTracer", "TracerFactory", "DefaultTracer",
    "get_current_span", "set_current_span", "from_context", "to_context",
    "start_span", "finish_span", "trace",
    
    # Profile 模块
    "Profile", "ProfileOptions", "CPUProfiler", "MemoryProfiler", "CompositeProfiler",
    "NoopProfiler", "ProfilerFactory", "ProfileContext", "DefaultProfile",
    "create_profiler", "profile_context", "profile"
]