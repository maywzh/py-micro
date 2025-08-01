"""Redis cache module.

This module provides Redis cache implementation and options
that match the go-micro Redis cache module structure.
"""

from py_micro.cache.redis.redis import RedisCache, new_redis_cache
from py_micro.cache.redis.options import (
    with_redis_options,
    with_redis_address,
    with_redis_password,
    with_redis_db,
    with_redis_pool_size,
    with_redis_timeout,
    new_universal_client,
)

__all__ = [
    'RedisCache',
    'new_redis_cache',
    'with_redis_options',
    'with_redis_address', 
    'with_redis_password',
    'with_redis_db',
    'with_redis_pool_size',
    'with_redis_timeout',
    'new_universal_client',
]