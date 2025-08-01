"""Logger level module.

This module provides log level enumeration and level-based logging functions,
corresponding to go-micro/logger/level.go.

The Level enum defines standard logging levels with proper ordering and
string representations. Level-based functions provide convenient access
to logging at specific levels.

Type Safety:
    Comprehensive type hints ensure type safety across all level operations.
    The Level enum is properly typed for static analysis.

Thread Safety:
    All level operations are thread-safe and immutable.

Performance:
    Level checking is optimized for minimal runtime overhead.
"""

from enum import IntEnum
from typing import Any, Optional


class Level(IntEnum):
    """Log levels corresponding to Go's logger levels.
    
    Values are aligned with Go version:
    TRACE = -2, DEBUG = -1, INFO = 0, WARN = 1, ERROR = 2, FATAL = 3
    """
    TRACE = -2
    DEBUG = -1
    INFO = 0
    WARN = 1
    ERROR = 2
    FATAL = 3
    
    def string(self) -> str:
        """Return string representation of level."""
        return self.name.lower()
    
    def enabled(self, level: 'Level') -> bool:
        """Check if this level is enabled for the given level."""
        return self.value >= level.value


def get_level(level_str: str) -> Level:
    """Convert string to Level.
    
    Args:
        level_str: String representation of level (case insensitive)
        
    Returns:
        Level enum value
        
    Raises:
        ValueError: If level_str is not a valid level
    """
    level_str = level_str.upper()
    try:
        return Level[level_str]
    except KeyError:
        raise ValueError(f"Invalid log level: {level_str}")


# Convenience functions for logging at specific levels
def info(*args: Any) -> None:
    """Log info message using default logger."""
    from .logger import log
    log(Level.INFO, *args)


def infof(template: str, *args: Any) -> None:
    """Log formatted info message using default logger."""
    from .logger import logf
    logf(Level.INFO, template, *args)


def debug(*args: Any) -> None:
    """Log debug message using default logger."""
    from .logger import log
    log(Level.DEBUG, *args)


def debugf(template: str, *args: Any) -> None:
    """Log formatted debug message using default logger."""
    from .logger import logf
    logf(Level.DEBUG, template, *args)


def warn(*args: Any) -> None:
    """Log warning message using default logger."""
    from .logger import log
    log(Level.WARN, *args)


def warnf(template: str, *args: Any) -> None:
    """Log formatted warning message using default logger."""
    from .logger import logf
    logf(Level.WARN, template, *args)


def error(*args: Any) -> None:
    """Log error message using default logger."""
    from .logger import log
    log(Level.ERROR, *args)


def errorf(template: str, *args: Any) -> None:
    """Log formatted error message using default logger."""
    from .logger import logf
    logf(Level.ERROR, template, *args)


def fatal(*args: Any) -> None:
    """Log fatal message using default logger."""
    from .logger import log
    log(Level.FATAL, *args)


def fatalf(template: str, *args: Any) -> None:
    """Log formatted fatal message using default logger."""
    from .logger import logf
    logf(Level.FATAL, template, *args)


def trace(*args: Any) -> None:
    """Log trace message using default logger."""
    from .logger import log
    log(Level.TRACE, *args)


def tracef(template: str, *args: Any) -> None:
    """Log formatted trace message using default logger."""
    from .logger import logf
    logf(Level.TRACE, template, *args)


def v(level: int) -> bool:
    """Check if verbose logging is enabled at the given level.
    
    Args:
        level: Verbosity level (higher means more verbose)
        
    Returns:
        True if verbose logging is enabled at this level
    """
    from .logger import options
    opts = options()
    # Convert verbosity level to our Level enum
    # Higher verbosity means lower log level (more verbose)
    if level <= 0:
        return opts.level <= Level.INFO
    elif level == 1:
        return opts.level <= Level.DEBUG
    else:
        return opts.level <= Level.TRACE