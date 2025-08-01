"""Logger module for py-micro.

This module provides logging functionality corresponding to go-micro/logger,
with 1:1 API compatibility and feature parity.

Main components:
- Logger: Abstract logger interface
- Level: Log level enumeration
- Options: Logger configuration options
- DefaultLogger: Default logger implementation
- Helper: Logger helper for simplified usage
- ContextLogger: Context-aware logger

Usage:
    Basic logging:
        from py_micro.logger import info, debug, error
        info("This is an info message")
        debug("Debug message with", "multiple", "arguments")
        error("Error occurred")
    
    Formatted logging:
        from py_micro.logger import infof, debugf, errorf
        infof("User %s logged in with ID %d", username, user_id)
        debugf("Processing %d items", count)
        errorf("Failed to connect to %s: %s", host, error)
    
    Logger with fields:
        from py_micro.logger import fields, info
        logger = fields({"service": "api", "version": "1.0"})
        logger.info("Service started")
    
    Custom logger:
        from py_micro.logger import Logger, Level, new_logger
        logger = new_logger()
        logger.log(Level.INFO, "Custom logger message")
    
    Context logging:
        from py_micro.logger import ContextLogger, new_context_logger
        ctx_logger = new_context_logger(logger, {"request_id": "123"})
        ctx_logger.info("Request processed")
"""

# Core interfaces and types
from .logger import (
    Logger,
    new_logger,
    logger_or_default,
    get_default_logger,
    set_default_logger,
    # Global logger functions
    init,
    string,
    fields,
    log,
    logf,
    options,
    # Convenience logging functions
    info,
    infof,
    debug,
    debugf,
    trace,
    tracef,
    warn,
    warnf,
    error,
    errorf,
    fatal,
    fatalf,
)

from .level import (
    Level,
    get_level,
    # Level-based logging functions
    info as level_info,
    infof as level_infof,
    debug as level_debug,
    debugf as level_debugf,
    trace as level_trace,
    tracef as level_tracef,
    warn as level_warn,
    warnf as level_warnf,
    error as level_error,
    errorf as level_errorf,
    fatal as level_fatal,
    fatalf as level_fatalf,
    v,
)

from .options import (
    Options,
    Option,
    with_fields,
    with_level,
    with_output,
    with_caller_skip_count,
    with_context,
    set_option,
    get_options,
    reset_options,
)

from .default import (
    DefaultLogger,
    new_logger as new_default_logger,
    copy_fields,
    log_caller_file_path,
    get_default_logger as get_default,
    set_default_logger as set_default,
)

from .helper import (
    Helper,
    new_helper,
    helper_or_default,
    get_default_helper,
    set_default_helper,
    from_context as helper_from_context,
    to_context as helper_to_context,
)

from .context import (
    ContextLogger,
    new_context_logger,
    context_logger_or_default,
    get_default_context_logger,
    set_default_context_logger,
    # Context management functions
    with_logger,
    from_context,
    with_fields as context_with_fields,
    get_fields,
    with_trace_id,
    get_trace_id,
    with_span_id,
    get_span_id,
    new_trace_id,
    new_span_id,
    with_trace,
)

# Aliases for compatibility with main py_micro module
get_logger = get_default_logger
set_logger = set_default_logger

# Version information
__version__ = "1.0.0"
__author__ = "py-micro team"
__description__ = "Logger module for py-micro with go-micro compatibility"

# Public API - matches go-micro/logger exports
__all__ = [
    # Core types
    "Logger",
    "Level",
    "Options",
    "Option",
    "Helper",
    "ContextLogger",
    
    # Logger creation and management
    "new_logger",
    "new_default_logger",
    "logger_or_default",
    "get_default_logger",
    "set_default_logger",
    "get_default",
    "set_default",
    "get_logger",
    "set_logger",
    
    # Global logger functions (primary API)
    "init",
    "string",
    "fields",
    "log",
    "logf",
    "options",
    
    # Convenience logging functions (primary API)
    "info",
    "infof",
    "debug",
    "debugf",
    "trace",
    "tracef",
    "warn",
    "warnf",
    "error",
    "errorf",
    "fatal",
    "fatalf",
    
    # Level management
    "get_level",
    "v",
    
    # Options management
    "with_fields",
    "with_level",
    "with_output",
    "with_caller_skip_count",
    "with_context",
    "set_option",
    "get_options",
    "reset_options",
    
    # Helper functions
    "new_helper",
    "helper_or_default",
    "get_default_helper",
    "set_default_helper",
    "helper_from_context",
    "helper_to_context",
    
    # Context logger functions
    "new_context_logger",
    "context_logger_or_default",
    "get_default_context_logger",
    "set_default_context_logger",
    
    # Context management
    "with_logger",
    "from_context",
    "context_with_fields",
    "get_fields",
    "with_trace_id",
    "get_trace_id",
    "with_span_id",
    "get_span_id",
    "new_trace_id",
    "new_span_id",
    "with_trace",
    
    # Utility functions
    "copy_fields",
    "log_caller_file_path",
    
    # Version info
    "__version__",
    "__author__",
    "__description__",
]

# Initialize default logger on module import
# This ensures the logger is ready for immediate use
try:
    _default = get_default_logger()
    if _default is None:
        # Create and set default logger if none exists
        _default = new_default_logger()
        set_default_logger(_default)
except Exception:
    # Fallback: create minimal default logger
    import sys
    import logging
    
    # Configure basic logging as fallback
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        stream=sys.stdout
    )
    
    # Create a simple wrapper logger
    class _FallbackLogger:
        def __init__(self):
            self._logger = logging.getLogger('py_micro.logger')
        
        def info(self, *args):
            self._logger.info(' '.join(str(arg) for arg in args))
        
        def debug(self, *args):
            self._logger.debug(' '.join(str(arg) for arg in args))
        
        def warn(self, *args):
            self._logger.warning(' '.join(str(arg) for arg in args))
        
        def error(self, *args):
            self._logger.error(' '.join(str(arg) for arg in args))
        
        def fatal(self, *args):
            self._logger.critical(' '.join(str(arg) for arg in args))
        
        def trace(self, *args):
            self._logger.debug(' '.join(str(arg) for arg in args))
    
    # Set fallback logger
    _fallback = _FallbackLogger()
    
    # Override global functions with fallback
    def info(*args):
        _fallback.info(*args)
    
    def debug(*args):
        _fallback.debug(*args)
    
    def warn(*args):
        _fallback.warn(*args)
    
    def error(*args):
        _fallback.error(*args)
    
    def fatal(*args):
        _fallback.fatal(*args)
    
    def trace(*args):
        _fallback.trace(*args)

# Module-level documentation
__doc__ += """

API Compatibility:
    This module provides 1:1 API compatibility with go-micro/logger.
    All function signatures, behavior, and semantics match the Go implementation.

Thread Safety:
    All logger implementations are thread-safe and can be used concurrently
    from multiple threads without additional synchronization.

Performance:
    The logger is optimized for performance with minimal overhead.
    Structured logging with fields is efficiently implemented.

Extensibility:
    Custom logger implementations can be created by implementing the Logger
    abstract base class. The module supports pluggable logger backends.
"""