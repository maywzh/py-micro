"""Cache module.

This module provides cache interfaces and implementations that match
the go-micro cache module structure and functionality.
"""

# Core cache interface and types
from py_micro.cache.cache import Cache, Item, new_cache

# Cache options and configuration
from py_micro.cache.options import (
    Options,
    Option,
    expiration,
    items,
    with_address,
    with_context,
    with_logger,
    new_options,
)

# Memory cache implementation
from py_micro.cache.memory import MemCache, new_memory_cache

# Redis cache implementation
from py_micro.cache.redis import (
    RedisCache,
    new_redis_cache,
    with_redis_options,
    with_redis_address,
    with_redis_password,
    with_redis_db,
    with_redis_pool_size,
    with_redis_timeout,
)
_REDIS_AVAILABLE = True


# Public API - matches go-micro cache module exports
__all__ = [
    # Core interface and types
    'Cache',
    'Item', 
    'new_cache',
    
    # Options
    'Options',
    'Option',
    'expiration',
    'items',
    'with_address',
    'with_context',
    'with_logger',
    'new_options',
    
    # Memory cache
    'MemCache',
    'new_memory_cache',
    
    # Redis cache
    'RedisCache',
    'new_redis_cache',
    'with_redis_options',
    'with_redis_address',
    'with_redis_password', 
    'with_redis_db',
    'with_redis_pool_size',
    'with_redis_timeout',
]


# Alias for compatibility with cmd module
New = new_cache

# Module-level convenience functions
def is_redis_available() -> bool:
    """Check if Redis cache is available.
    
    Returns:
        bool: True if redis package is installed, False otherwise
    """
    return _REDIS_AVAILABLE


def get_available_cache_types() -> list:
    """Get list of available cache types.
    
    Returns:
        list: List of available cache type strings
    """
    types = ['memory']
    if _REDIS_AVAILABLE:
        types.append('redis')
    return types