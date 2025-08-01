"""Logger options module.

This module provides configuration options and option functions,
corresponding to go-micro/logger/options.go.
"""

from typing import Dict, Any, Optional, TextIO, Callable, Union
from contextvars import Context
import sys


class Options:
    """Logger options corresponding to Go's Options struct."""
    
    def __init__(self) -> None:
        """Initialize options with default values."""
        self.out: Optional[TextIO] = sys.stderr
        self.context: Optional[Context] = None
        self.fields: Dict[str, Any] = {}
        self.caller_skip_count: int = 0
        self.level: 'Level' = None  # Will be set to Level.INFO when Level is imported
        
    def __post_init__(self) -> None:
        """Post-initialization to set default level."""
        if self.level is None:
            from .level import Level
            self.level = Level.INFO


# Option type definition - a function that modifies Options
Option = Callable[[Options], None]


def with_fields(fields: Dict[str, Any]) -> Option:
    """Create option to set default fields.
    
    Args:
        fields: Dictionary of field key-value pairs
        
    Returns:
        Option function that sets the fields
    """
    def option_func(opts: Options) -> None:
        opts.fields.update(fields)
    return option_func


def with_level(level: Union['Level', str]) -> Option:
    """Create option to set log level.
    
    Args:
        level: Log level (Level enum or string)
        
    Returns:
        Option function that sets the level
    """
    def option_func(opts: Options) -> None:
        if isinstance(level, str):
            from .level import get_level
            opts.level = get_level(level)
        else:
            opts.level = level
    return option_func


def with_output(out: TextIO) -> Option:
    """Create option to set output writer.
    
    Args:
        out: Output text stream (e.g., sys.stdout, sys.stderr, file)
        
    Returns:
        Option function that sets the output
    """
    def option_func(opts: Options) -> None:
        opts.out = out
    return option_func


def with_caller_skip_count(count: int) -> Option:
    """Create option to set caller skip count for stack trace.
    
    Args:
        count: Number of stack frames to skip when determining caller
        
    Returns:
        Option function that sets the caller skip count
    """
    def option_func(opts: Options) -> None:
        opts.caller_skip_count = count
    return option_func


def with_context(ctx: Context) -> Option:
    """Create option to set context.
    
    Args:
        ctx: Context for the logger
        
    Returns:
        Option function that sets the context
    """
    def option_func(opts: Options) -> None:
        opts.context = ctx
    return option_func


# Global options instance
_global_options = Options()


def set_option(option: Option) -> None:
    """Apply option to global options.
    
    Args:
        option: Option function to apply
    """
    global _global_options
    option(_global_options)
    # Also apply to default logger if it exists
    from .logger import DefaultLogger
    if DefaultLogger is not None:
        DefaultLogger.init(_global_options)


def get_options() -> Options:
    """Get current global options.
    
    Returns:
        Copy of current global options
    """
    global _global_options
    # Return a copy to prevent external modification
    new_opts = Options()
    new_opts.out = _global_options.out
    new_opts.context = _global_options.context
    new_opts.fields = _global_options.fields.copy()
    new_opts.caller_skip_count = _global_options.caller_skip_count
    new_opts.level = _global_options.level
    return new_opts


def reset_options() -> None:
    """Reset global options to defaults."""
    global _global_options
    _global_options = Options()
    _global_options.__post_init__()


# Initialize default level after import
def _init_default_level() -> None:
    """Initialize default level for global options."""
    global _global_options
    if _global_options.level is None:
        from .level import Level
        _global_options.level = Level.INFO


# Call initialization
_init_default_level()