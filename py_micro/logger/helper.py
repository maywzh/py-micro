"""Logger helper module.

This module provides the Helper class for simplified logging,
corresponding to go-micro/logger/helper.go.
"""

from typing import Dict, Any, Optional, TYPE_CHECKING
from contextvars import ContextVar, Context
import threading

if TYPE_CHECKING:
    from .logger import Logger
    from .level import Level
    from .options import Options


# Context variable for storing logger in async context
_logger_context: ContextVar[Optional['Logger']] = ContextVar('logger', default=None)


class Helper:
    """Logger helper corresponding to Go's Helper struct.
    
    Provides convenient methods for logging with additional context.
    """
    
    def __init__(self, logger: 'Logger') -> None:
        """Initialize helper with logger.
        
        Args:
            logger: Logger instance to wrap
        """
        self._logger = logger
        self._lock = threading.Lock()
    
    def extract(self, ctx: Optional[Context] = None) -> 'Helper':
        """Extract logger from context.
        
        Args:
            ctx: Context to extract from, uses current if None
            
        Returns:
            Helper with logger from context or current logger
        """
        if ctx is not None:
            # For explicit context, try to get logger from it
            # This is a simplified implementation
            return self
        
        # Try to get logger from current context
        ctx_logger = _logger_context.get()
        if ctx_logger is not None:
            return Helper(ctx_logger)
        
        return self
    
    def inject(self, ctx: Optional[Context] = None) -> Context:
        """Inject logger into context.
        
        Args:
            ctx: Context to inject into, creates new if None
            
        Returns:
            Context with logger injected
        """
        # Set logger in context variable
        token = _logger_context.set(self._logger)
        
        # In a real implementation, we would return a proper context
        # For now, we'll use a simple approach
        import contextvars
        if ctx is None:
            ctx = contextvars.copy_context()
        
        return ctx
    
    def log(self, level: 'Level', *args: Any) -> None:
        """Log message at specified level.
        
        Args:
            level: Log level
            *args: Message arguments
        """
        self._logger.log(level, *args)
    
    def logf(self, level: 'Level', template: str, *args: Any) -> None:
        """Log formatted message at specified level.
        
        Args:
            level: Log level
            template: Format template
            *args: Format arguments
        """
        self._logger.logf(level, template, *args)
    
    # Convenience methods for different log levels
    
    def info(self, *args: Any) -> None:
        """Log info message.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.INFO, *args)
    
    def infof(self, template: str, *args: Any) -> None:
        """Log formatted info message.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.INFO, template, *args)
    
    def trace(self, *args: Any) -> None:
        """Log trace message.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.TRACE, *args)
    
    def tracef(self, template: str, *args: Any) -> None:
        """Log formatted trace message.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.TRACE, template, *args)
    
    def debug(self, *args: Any) -> None:
        """Log debug message.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.DEBUG, *args)
    
    def debugf(self, template: str, *args: Any) -> None:
        """Log formatted debug message.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.DEBUG, template, *args)
    
    def warn(self, *args: Any) -> None:
        """Log warning message.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.WARN, *args)
    
    def warnf(self, template: str, *args: Any) -> None:
        """Log formatted warning message.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.WARN, template, *args)
    
    def error(self, *args: Any) -> None:
        """Log error message.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.ERROR, *args)
    
    def errorf(self, template: str, *args: Any) -> None:
        """Log formatted error message.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.ERROR, template, *args)
    
    def fatal(self, *args: Any) -> None:
        """Log fatal message.
        
        Args:
            *args: Message arguments
        """
        from .level import Level
        self.log(Level.FATAL, *args)
    
    def fatalf(self, template: str, *args: Any) -> None:
        """Log formatted fatal message.
        
        Args:
            template: Format template
            *args: Format arguments
        """
        from .level import Level
        self.logf(Level.FATAL, template, *args)
    
    def with_error(self, err: Exception) -> 'Helper':
        """Create helper with error field.
        
        Args:
            err: Exception to add as error field
            
        Returns:
            New helper with error field
        """
        error_fields = {
            'error': str(err),
            'error_type': type(err).__name__
        }
        
        # Add traceback if available
        import traceback
        tb = traceback.format_exception(type(err), err, err.__traceback__)
        if tb:
            error_fields['traceback'] = ''.join(tb)
        
        new_logger = self._logger.fields(error_fields)
        return Helper(new_logger)
    
    def with_fields(self, fields: Dict[str, Any]) -> 'Helper':
        """Create helper with additional fields.
        
        Args:
            fields: Additional fields to add
            
        Returns:
            New helper with additional fields
        """
        new_logger = self._logger.fields(fields)
        return Helper(new_logger)
    
    def with_field(self, key: str, value: Any) -> 'Helper':
        """Create helper with single additional field.
        
        Args:
            key: Field key
            value: Field value
            
        Returns:
            New helper with additional field
        """
        return self.with_fields({key: value})


def new_helper(logger: 'Logger') -> Helper:
    """Create new helper instance.
    
    Args:
        logger: Logger to wrap
        
    Returns:
        New helper instance
    """
    return Helper(logger)


def helper_or_default(helper: Optional[Helper]) -> Helper:
    """Return helper or create default if None.
    
    Args:
        helper: Helper instance or None
        
    Returns:
        Helper instance (existing or new default)
    """
    if helper is not None:
        return helper
    
    # Create helper with default logger
    from .logger import logger_or_default
    default_logger = logger_or_default(None)
    return Helper(default_logger)


# Global default helper
_default_helper: Optional[Helper] = None
_helper_lock = threading.Lock()


def get_default_helper() -> Helper:
    """Get or create default helper instance.
    
    Returns:
        Default helper instance
    """
    global _default_helper
    
    if _default_helper is None:
        with _helper_lock:
            if _default_helper is None:
                from .logger import logger_or_default
                default_logger = logger_or_default(None)
                _default_helper = Helper(default_logger)
    
    return _default_helper


def set_default_helper(helper: Helper) -> None:
    """Set default helper instance.
    
    Args:
        helper: Helper instance to set as default
    """
    global _default_helper
    with _helper_lock:
        _default_helper = helper


# Context management functions
def from_context(ctx: Optional[Context] = None) -> Helper:
    """Get helper from context.
    
    Args:
        ctx: Context to get helper from
        
    Returns:
        Helper from context or default
    """
    if ctx is not None:
        # Try to extract logger from context
        # This is a simplified implementation
        pass
    
    # Try current context
    logger = _logger_context.get()
    if logger is not None:
        return Helper(logger)
    
    return get_default_helper()


def to_context(ctx: Optional[Context], helper: Helper) -> Context:
    """Add helper to context.
    
    Args:
        ctx: Context to add to
        helper: Helper to add
        
    Returns:
        Context with helper
    """
    return helper.inject(ctx)