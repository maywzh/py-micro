"""Cache interface and core types.

This module provides the core cache interface and types that match
the go-micro cache module structure and functionality.
"""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class Item:
    """Cache item with expiration support.
    
    Corresponds to go-micro cache.Item struct.
    """
    key: str
    value: Any
    expiration: int  # Unix timestamp
    
    def expired(self) -> bool:
        """Check if the item has expired.
        
        Returns:
            bool: True if the item has expired, False otherwise.
        """
        if self.expiration == 0:
            return False
        return int(time.time()) > self.expiration


class Cache(ABC):
    """Cache interface.
    
    This interface matches the go-micro Cache interface exactly:
    - Get(key string) (*Item, error)
    - Put(key string, val interface{}, d time.Duration) error  
    - Delete(key string) error
    - String() string
    """
    
    @abstractmethod
    def get(self, key: str) -> Optional[Item]:
        """Get an item from the cache.
        
        Args:
            key: The cache key
            
        Returns:
            Item if found and not expired, None otherwise
            
        Raises:
            Exception: If there's an error accessing the cache
        """
        pass
    
    @abstractmethod
    def put(self, key: str, value: Any, duration: int = 0) -> None:
        """Put an item in the cache.
        
        Args:
            key: The cache key
            value: The value to cache
            duration: Expiration duration in seconds (0 = no expiration)
            
        Raises:
            Exception: If there's an error storing the item
        """
        pass
    
    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete an item from the cache.
        
        Args:
            key: The cache key
            
        Raises:
            Exception: If there's an error deleting the item
        """
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return string representation of the cache.
        
        Returns:
            str: String representation of the cache type
        """
        pass


def new_cache(*args, **kwargs) -> Cache:
    """Create a new cache instance.
    
    This function matches the go-micro NewCache function signature.
    By default, creates a memory cache.
    
    Args:
        *args: Positional arguments for cache options
        **kwargs: Keyword arguments for cache options
        
    Returns:
        Cache: A new cache instance
    """
    # Import here to avoid circular imports
    from .memory import new_memory_cache
    return new_memory_cache(*args, **kwargs)