"""Cache registry implementation."""

from .cache import (
    Cache,
    CacheImpl,
    Options,
    Option,
    DefaultTTL,
    New,
    new_cache
)
from .options import (
    WithTTL,
    WithLogger,
    with_ttl,
    with_logger
)

__all__ = [
    # Main classes and interfaces
    "Cache",
    "CacheImpl", 
    "Options",
    "Option",
    
    # Constants
    "DefaultTTL",
    
    # Factory functions
    "New",
    "new_cache",
    
    # Option functions
    "WithTTL",
    "WithLogger",
    "with_ttl",
    "with_logger"
]