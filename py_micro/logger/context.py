"""Logger context module.

This module provides context-aware logging functionality,
corresponding to go-micro/logger/context.go.
"""

from typing import Dict, Any, Optional, TYPE_CHECKING
from contextvars import ContextVar, Context
import threading
import uuid

if TYPE_CHECKING:
    from .logger import Logger
    from .level import Level
    from .helper import Helper


# Context variables for logger context management
_logger_context: ContextVar[Optional['Logger']] = ContextVar('logger', default=None)
_fields_context: ContextVar[Dict[str, Any]] = ContextVar('fields', default={})
_trace_id_context: ContextVar[Optional[str]] = ContextVar('trace_id', default=None)
_span_id_context: ContextVar[Optional[str]] = ContextVar('span_id', default=None)


class ContextLogger:
    """Context-aware logger wrapper.
    
    Provides logging with automatic context field injection.
    """
    
    def __init__(self, logger: 'Logger', context_fields: Optional[Dict[str, Any]] = None) -> None:
        """Initialize context logger.
        
        Args:
            logger: Base logger instance
            context_fields: Additional context fields
        """
        self._logger = logger
        self._context_fields = context_fields or {}
        self._lock = threading.Lock()
    
    def _get_context_fields(self) -> Dict[str, Any]:
        """Get all context fields.
        
        Returns:
            Combined context fields
        """
        fields = {}
        
        # Add fields from context variable
        ctx_fields = _fields_context.get({})
        if ctx_fields:
            fields.update(ctx_fields)
        
        # Add trace/span IDs if available
        trace_id = _trace_id_context.get()
        if trace_id:
            fields['trace_id'] = trace_id
        
        span_id = _span_id_context.get()
        if span_id:
            fields['span_id'] = span_id
        
        # Add instance context fields
        if self._context_fields:
            fields.update(self._context_fields)
        
        return fields
    
    def _with_context(self, additional_fields: Optional[Dict[str, Any]] = None) -> 'Logger':
        """Create logger with context fields.
        
        Args:
            additional_fields: Additional fields to add
            
        Returns:
            Logger with context fields
        """
        fields = self._get_context_fields()
        
        if additional_fields:
            fields.update(additional_fields)
        
        if fields:
            return self._logger.fields(fields)
        
        return self._logger
    
    # Logger interface methods
    
    def init(self, **kwargs: Any) -> None:
        """Initialize logger.
        
        Args:
            **kwargs: Initialization arguments
        """
        self._logger.init(**kwargs)
    
    def string(self) -> str:
        """Get logger string representation.
        
        Returns:
            String representation
        """
        return f"ContextLogger({self._logger.string()})"
    
    def fields(self, fields: Dict[str, Any]) -> 'ContextLogger':
        """Create logger with additional fields.
        
        Args:
            fields: Additional fields
            
        Returns:
            New context logger with fields
        """
        combined_fields = self._context_fields.copy()
        combined_fields.update(fields)
        
        new_logger = self._logger.fields(fields)
        return ContextLogger(new_logger, combined_fields)
    
    def log(self, level: 'Level', *args: Any) -> None:
        """Log message with context.
        
        Args:
            level: Log level
            *args: Message arguments
        """
        logger = self._with_context()
        logger.log(level, *args)
    
    def logf(self, level: 'Level', template: str, *args: Any) -> None:
        """Log formatted message with context.
        
        Args:
            level: Log level
            template: Format template
            *args: Format arguments
        """
        logger = self._with_context()
        logger.logf(level, template, *args)
    
    def options(self) -> 'Options':
        """Get logger options.
        
        Returns:
            Logger options
        """
        return self._logger.options()
    
    # Convenience methods
    
    def info(self, *args: Any) -> None:
        """Log info message with context.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.INFO, *args)
    
    def infof(self, template: str, *args: Any) -> None:
        """Log formatted info message with context.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.INFO, template, *args)
    
    def debug(self, *args: Any) -> None:
        """Log debug message with context.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.DEBUG, *args)
    
    def debugf(self, template: str, *args: Any) -> None:
        """Log formatted debug message with context.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.DEBUG, template, *args)
    
    def trace(self, *args: Any) -> None:
        """Log trace message with context.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.TRACE, *args)
    
    def tracef(self, template: str, *args: Any) -> None:
        """Log formatted trace message with context.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.TRACE, template, *args)
    
    def warn(self, *args: Any) -> None:
        """Log warning message with context.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.WARN, *args)
    
    def warnf(self, template: str, *args: Any) -> None:
        """Log formatted warning message with context.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.WARN, template, *args)
    
    def error(self, *args: Any) -> None:
        """Log error message with context.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.ERROR, *args)
    
    def errorf(self, template: str, *args: Any) -> None:
        """Log formatted error message with context.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.ERROR, template, *args)
    
    def fatal(self, *args: Any) -> None:
        """Log fatal message with context.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.FATAL, *args)
    
    def fatalf(self, template: str, *args: Any) -> None:
        """Log formatted fatal message with context.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.FATAL, template, *args)


# Context management functions

def with_logger(ctx: Optional[Context], logger: 'Logger') -> Context:
    """Add logger to context.
    
    Args:
        ctx: Context to add to (creates new if None)
        logger: Logger to add
        
    Returns:
        Context with logger
    """
    import contextvars
    
    if ctx is None:
        ctx = contextvars.copy_context()
    
    # Set logger in context variable
    _logger_context.set(logger)
    
    return ctx


def from_context(ctx: Optional[Context] = None) -> Optional['Logger']:
    """Get logger from context.
    
    Args:
        ctx: Context to get from (uses current if None)
        
    Returns:
        Logger from context or None
    """
    return _logger_context.get()


def with_fields(ctx: Optional[Context], fields: Dict[str, Any]) -> Context:
    """Add fields to context.
    
    Args:
        ctx: Context to add to (creates new if None)
        fields: Fields to add
        
    Returns:
        Context with fields
    """
    import contextvars
    
    if ctx is None:
        ctx = contextvars.copy_context()
    
    # Merge with existing fields
    existing_fields = _fields_context.get({})
    combined_fields = existing_fields.copy()
    combined_fields.update(fields)
    
    _fields_context.set(combined_fields)
    
    return ctx


def get_fields(ctx: Optional[Context] = None) -> Dict[str, Any]:
    """Get fields from context.
    
    Args:
        ctx: Context to get from (uses current if None)
        
    Returns:
        Fields from context
    """
    return _fields_context.get({})


def with_trace_id(ctx: Optional[Context], trace_id: str) -> Context:
    """Add trace ID to context.
    
    Args:
        ctx: Context to add to (creates new if None)
        trace_id: Trace ID to add
        
    Returns:
        Context with trace ID
    """
    import contextvars
    
    if ctx is None:
        ctx = contextvars.copy_context()
    
    _trace_id_context.set(trace_id)
    
    return ctx


def get_trace_id(ctx: Optional[Context] = None) -> Optional[str]:
    """Get trace ID from context.
    
    Args:
        ctx: Context to get from (uses current if None)
        
    Returns:
        Trace ID from context or None
    """
    return _trace_id_context.get()


def with_span_id(ctx: Optional[Context], span_id: str) -> Context:
    """Add span ID to context.
    
    Args:
        ctx: Context to add to (creates new if None)
        span_id: Span ID to add
        
    Returns:
        Context with span ID
    """
    import contextvars
    
    if ctx is None:
        ctx = contextvars.copy_context()
    
    _span_id_context.set(span_id)
    
    return ctx


def get_span_id(ctx: Optional[Context] = None) -> Optional[str]:
    """Get span ID from context.
    
    Args:
        ctx: Context to get from (uses current if None)
        
    Returns:
        Span ID from context or None
    """
    return _span_id_context.get()


def new_trace_id() -> str:
    """Generate new trace ID.
    
    Returns:
        New trace ID
    """
    return str(uuid.uuid4())


def new_span_id() -> str:
    """Generate new span ID.
    
    Returns:
        New span ID
    """
    return str(uuid.uuid4())


def with_trace(ctx: Optional[Context], trace_id: Optional[str] = None, span_id: Optional[str] = None) -> Context:
    """Add trace and span IDs to context.
    
    Args:
        ctx: Context to add to (creates new if None)
        trace_id: Trace ID (generates new if None)
        span_id: Span ID (generates new if None)
        
    Returns:
        Context with trace information
    """
    import contextvars
    
    if ctx is None:
        ctx = contextvars.copy_context()
    
    if trace_id is None:
        trace_id = new_trace_id()
    
    if span_id is None:
        span_id = new_span_id()
    
    _trace_id_context.set(trace_id)
    _span_id_context.set(span_id)
    
    return ctx


def new_context_logger(logger: 'Logger', fields: Optional[Dict[str, Any]] = None) -> ContextLogger:
    """Create new context logger.
    
    Args:
        logger: Base logger
        fields: Initial context fields
        
    Returns:
        New context logger
    """
    return ContextLogger(logger, fields)


def context_logger_or_default(logger: Optional[ContextLogger] = None) -> ContextLogger:
    """Get context logger or create default.
    
    Args:
        logger: Context logger or None
        
    Returns:
        Context logger (existing or new default)
    """
    if logger is not None:
        return logger
    
    # Create with default logger
    from .logger import logger_or_default
    default_logger = logger_or_default(None)
    return ContextLogger(default_logger)


# Global context logger management
_default_context_logger: Optional[ContextLogger] = None
_context_logger_lock = threading.Lock()


def get_default_context_logger() -> ContextLogger:
    """Get or create default context logger.
    
    Returns:
        Default context logger
    """
    global _default_context_logger
    
    if _default_context_logger is None:
        with _context_logger_lock:
            if _default_context_logger is None:
                from .logger import logger_or_default
                default_logger = logger_or_default(None)
                _default_context_logger = ContextLogger(default_logger)
    
    return _default_context_logger


def set_default_context_logger(logger: ContextLogger) -> None:
    """Set default context logger.
    
    Args:
        logger: Context logger to set as default
    """
    global _default_context_logger
    with _context_logger_lock:
        _default_context_logger = logger