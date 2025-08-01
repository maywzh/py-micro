"""Logger core interface module.

This module provides the core Logger interface and global functions,
corresponding to go-micro/logger/logger.go.

The Logger interface defines the contract for all logger implementations,
ensuring consistent behavior across different logging backends.

Type Safety:
    All functions and methods include comprehensive type hints for better
    IDE support and static type checking with mypy.

Thread Safety:
    All implementations are thread-safe and can be used concurrently.

Performance:
    Optimized for minimal overhead in production environments.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, TYPE_CHECKING
import threading

if TYPE_CHECKING:
    from .level import Level
    from .options import Options


class Logger(ABC):
    """Logger interface corresponding to Go's Logger interface."""
    
    @abstractmethod
    def init(self, opts: 'Options') -> None:
        """Initialize logger with options."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return string representation of logger."""
        pass
    
    @abstractmethod
    def fields(self, fields: Dict[str, Any]) -> 'Logger':
        """Create logger with additional fields."""
        pass
    
    @abstractmethod
    def log(self, level: 'Level', *args: Any) -> None:
        """Log message at specified level."""
        pass
    
    @abstractmethod
    def logf(self, level: 'Level', template: str, *args: Any) -> None:
        """Log formatted message at specified level."""
        pass
    
    @abstractmethod
    def options(self) -> 'Options':
        """Get logger options."""
        pass


# Global variables
_default_logger: Optional[Logger] = None
DefaultHelper: Optional['Helper'] = None
_logger_lock = threading.Lock()


def init(opts: 'Options') -> None:
    """Initialize default logger."""
    global DefaultLogger
    with _logger_lock:
        if DefaultLogger is not None:
            DefaultLogger.init(opts)


def string() -> str:
    """Get string representation of default logger."""
    global DefaultLogger
    if DefaultLogger is not None:
        return DefaultLogger.string()
    return "default"


def fields(fields: Dict[str, Any]) -> Logger:
    """Create logger with additional fields."""
    global DefaultLogger
    if DefaultLogger is not None:
        return DefaultLogger.fields(fields)
    # Return a no-op logger if DefaultLogger is None
    from .default import DefaultLogger as _DefaultLogger
    return _DefaultLogger().fields(fields)


def log(level: 'Level', *args: Any) -> None:
    """Log message at specified level."""
    global DefaultLogger
    if DefaultLogger is not None:
        DefaultLogger.log(level, *args)


def logf(level: 'Level', template: str, *args: Any) -> None:
    """Log formatted message at specified level."""
    global DefaultLogger
    if DefaultLogger is not None:
        DefaultLogger.logf(level, template, *args)


def options() -> 'Options':
    """Get default logger options."""
    global DefaultLogger
    if DefaultLogger is not None:
        return DefaultLogger.options()
    from .options import Options
    return Options()


# Global convenience functions
def info(*args: Any) -> None:
    """Log info message using default logger.
    
    Args:
        *args: Message arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.log(Level.INFO, *args)


def infof(template: str, *args: Any) -> None:
    """Log formatted info message using default logger.
    
    Args:
        template: Format template
        *args: Format arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.logf(Level.INFO, template, *args)


def debug(*args: Any) -> None:
    """Log debug message using default logger.
    
    Args:
        *args: Message arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.log(Level.DEBUG, *args)


def debugf(template: str, *args: Any) -> None:
    """Log formatted debug message using default logger.
    
    Args:
        template: Format template
        *args: Format arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.logf(Level.DEBUG, template, *args)


def trace(*args: Any) -> None:
    """Log trace message using default logger.
    
    Args:
        *args: Message arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.log(Level.TRACE, *args)


def tracef(template: str, *args: Any) -> None:
    """Log formatted trace message using default logger.
    
    Args:
        template: Format template
        *args: Format arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.logf(Level.TRACE, template, *args)


def warn(*args: Any) -> None:
    """Log warning message using default logger.
    
    Args:
        *args: Message arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.log(Level.WARN, *args)


def warnf(template: str, *args: Any) -> None:
    """Log formatted warning message using default logger.
    
    Args:
        template: Format template
        *args: Format arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.logf(Level.WARN, template, *args)


def error(*args: Any) -> None:
    """Log error message using default logger.
    
    Args:
        *args: Message arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.log(Level.ERROR, *args)


def errorf(template: str, *args: Any) -> None:
    """Log formatted error message using default logger.
    
    Args:
        template: Format template
        *args: Format arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.logf(Level.ERROR, template, *args)


def fatal(*args: Any) -> None:
    """Log fatal message using default logger.
    
    Args:
        *args: Message arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.log(Level.FATAL, *args)


def fatalf(template: str, *args: Any) -> None:
    """Log formatted fatal message using default logger.
    
    Args:
        template: Format template
        *args: Format arguments
    """
    logger = get_default_logger()
    from .level import Level
    logger.logf(Level.FATAL, template, *args)


def new_logger(**kwargs: Any) -> Logger:
    """Create new logger instance.
    
    Args:
        **kwargs: Logger initialization arguments
        
    Returns:
        New logger instance
    """
    from .default import DefaultLogger
    logger = DefaultLogger()
    if kwargs:
        logger.init(**kwargs)
    return logger


def get_default_logger() -> Logger:
    """Get or create default logger instance.
    
    Returns:
        Default logger instance
    """
    global _default_logger
    
    if _default_logger is None:
        with _logger_lock:
            if _default_logger is None:
                from .default import new_logger
                _default_logger = new_logger()
    
    return _default_logger


def set_default_logger(logger: Logger) -> None:
    """Set default logger instance.
    
    Args:
        logger: Logger instance to set as default
    """
    global _default_logger
    with _logger_lock:
        _default_logger = logger


def logger_or_default(logger: Optional[Logger]) -> Logger:
    """Return logger or create default if None.
    
    Args:
        logger: Logger instance or None
        
    Returns:
        Logger instance (existing or new default)
    """
    if logger is not None:
        return logger
    
    return get_default_logger()