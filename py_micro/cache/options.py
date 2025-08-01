"""Cache options and configuration.

This module provides cache configuration options that match
the go-micro cache options structure and patterns.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class Options:
    """Cache options.
    
    This class matches the go-micro cache.Options struct:
    - Context context.Context
    - Logger logger.Logger  
    - Items map[string]Item
    - Address []string
    - Expiration time.Duration
    """
    context: Optional[Any] = None
    logger: Optional[logging.Logger] = None
    items: Dict[str, Any] = field(default_factory=dict)
    address: List[str] = field(default_factory=list)
    expiration: int = 0  # Default expiration in seconds
    
    def __post_init__(self):
        """Initialize default logger if none provided."""
        if self.logger is None:
            self.logger = logging.getLogger(__name__)


# Option function type
Option = Callable[[Options], None]


def expiration(duration: int) -> Option:
    """Set cache expiration duration.
    
    Args:
        duration: Expiration duration in seconds
        
    Returns:
        Option: Option function to set expiration
    """
    def _option(opts: Options) -> None:
        opts.expiration = duration
    return _option


def items(items_dict: Dict[str, Any]) -> Option:
    """Set initial cache items.
    
    Args:
        items_dict: Dictionary of initial cache items
        
    Returns:
        Option: Option function to set items
    """
    def _option(opts: Options) -> None:
        opts.items = items_dict.copy()
    return _option


def with_address(*addresses: str) -> Option:
    """Set cache server addresses.
    
    Args:
        *addresses: Cache server addresses
        
    Returns:
        Option: Option function to set addresses
    """
    def _option(opts: Options) -> None:
        opts.address = list(addresses)
    return _option


def with_context(ctx: Any) -> Option:
    """Set cache context.
    
    Args:
        ctx: Context object
        
    Returns:
        Option: Option function to set context
    """
    def _option(opts: Options) -> None:
        opts.context = ctx
    return _option


def with_logger(logger: logging.Logger) -> Option:
    """Set cache logger.
    
    Args:
        logger: Logger instance
        
    Returns:
        Option: Option function to set logger
    """
    def _option(opts: Options) -> None:
        opts.logger = logger
    return _option


def new_options(*options: Option) -> Options:
    """Create new options with applied option functions.
    
    Args:
        *options: Option functions to apply
        
    Returns:
        Options: Configured options instance
    """
    opts = Options()
    for option in options:
        option(opts)
    return opts