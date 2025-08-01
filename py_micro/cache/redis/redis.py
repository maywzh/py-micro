"""Redis cache implementation.

This module provides a Redis cache implementation that matches
the go-micro Redis cache functionality and structure.
"""

import json
import time
from typing import Any, Optional

import redis

from py_micro.cache.cache import Cache, Item
from py_micro.cache.options import Options
from py_micro.cache.redis.options import new_universal_client


class RedisCache(Cache):
    """Redis cache implementation.
    
    This class matches the go-micro redisCache struct:
    - opts Options
    - client redis.UniversalClient
    """
    
    def __init__(self, opts: Options):
        """Initialize Redis cache.
        
        Args:
            opts: Cache options
            
        Raises:
            ImportError: If redis package is not installed
            Exception: If Redis connection fails
        """
        if redis is None:
            raise ImportError("redis package is required for Redis cache. Install with: pip install redis")
        
        self.opts = opts
        self.client = new_universal_client(opts)
        
        # Test connection
        try:
            self.client.ping()
        except Exception as e:
            raise Exception(f"Failed to connect to Redis: {e}")
    
    def get(self, key: str) -> Optional[Item]:
        """Get an item from the cache.
        
        Args:
            key: The cache key
            
        Returns:
            Item if found and not expired, None otherwise
            
        Raises:
            Exception: If there's an error accessing Redis
        """
        try:
            # Get value and TTL in a pipeline for efficiency
            pipe = self.client.pipeline()
            pipe.get(key)
            pipe.ttl(key)
            results = pipe.execute()
            
            value_data = results[0]
            ttl = results[1]
            
            if value_data is None:
                return None
            
            # Deserialize value
            try:
                value = json.loads(value_data)
            except (json.JSONDecodeError, TypeError):
                # If not JSON, treat as string
                value = value_data.decode('utf-8') if isinstance(value_data, bytes) else value_data
            
            # Calculate expiration
            expiration = 0
            if ttl > 0:
                expiration = int(time.time()) + ttl
            
            return Item(key=key, value=value, expiration=expiration)
            
        except Exception as e:
            raise Exception(f"Redis get error: {e}")
    
    def put(self, key: str, value: Any, duration: int = 0) -> None:
        """Put an item in the cache.
        
        Args:
            key: The cache key
            value: The value to cache
            duration: Expiration duration in seconds (0 = no expiration)
            
        Raises:
            Exception: If there's an error storing in Redis
        """
        try:
            # Serialize value
            if isinstance(value, (str, int, float, bool)):
                serialized_value = json.dumps(value)
            else:
                serialized_value = json.dumps(value)
            
            # Determine expiration
            expiration = duration
            if expiration == 0 and self.opts.expiration > 0:
                expiration = self.opts.expiration
            
            # Store in Redis
            if expiration > 0:
                self.client.setex(key, expiration, serialized_value)
            else:
                self.client.set(key, serialized_value)
                
        except Exception as e:
            raise Exception(f"Redis put error: {e}")
    
    def delete(self, key: str) -> None:
        """Delete an item from the cache.
        
        Args:
            key: The cache key
            
        Raises:
            Exception: If there's an error deleting from Redis
        """
        try:
            self.client.delete(key)
        except Exception as e:
            raise Exception(f"Redis delete error: {e}")
    
    def string(self) -> str:
        """Return string representation of the cache.
        
        Returns:
            str: String representation of the cache type
        """
        return "redis"
    
    def close(self) -> None:
        """Close Redis connection.
        
        This method is not part of the Cache interface but useful for cleanup.
        """
        if hasattr(self.client, 'close'):
            self.client.close()


def new_redis_cache(opts: Options) -> RedisCache:
    """Create a new Redis cache.
    
    This function matches the go-micro NewRedisCache function.
    
    Args:
        opts: Cache options with Redis configuration
        
    Returns:
        RedisCache: A new Redis cache instance
        
    Raises:
        ImportError: If redis package is not installed
        Exception: If Redis connection fails
    """
    return RedisCache(opts)