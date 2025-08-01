"""Memory cache implementation.

This module provides an in-memory cache implementation that matches
the go-micro memory cache functionality and structure.
"""

import threading
import time
from typing import Any, Dict, Optional

from py_micro.cache.cache import Cache, Item
from py_micro.cache.options import Options, new_options, Option


class MemCache(Cache):
    """Memory cache implementation.
    
    This class matches the go-micro memCache struct:
    - opts Options
    - items map[string]Item  
    - sync.RWMutex
    """
    
    def __init__(self, opts: Options):
        """Initialize memory cache.
        
        Args:
            opts: Cache options
        """
        self.opts = opts
        self.items: Dict[str, Item] = {}
        self._lock = threading.RWLock()
        
        # Initialize with provided items if any
        if opts.items:
            for key, value in opts.items.items():
                expiration = 0
                if opts.expiration > 0:
                    expiration = int(time.time()) + opts.expiration
                self.items[key] = Item(key=key, value=value, expiration=expiration)
    
    def get(self, key: str) -> Optional[Item]:
        """Get an item from the cache.
        
        Args:
            key: The cache key
            
        Returns:
            Item if found and not expired, None otherwise
        """
        with self._lock.reader_lock:
            item = self.items.get(key)
            if item is None:
                return None
            
            # Check if item has expired
            if item.expired():
                # Remove expired item (upgrade to write lock)
                pass  # Will be handled in a separate cleanup
                return None
            
            return item
    
    def put(self, key: str, value: Any, duration: int = 0) -> None:
        """Put an item in the cache.
        
        Args:
            key: The cache key
            value: The value to cache
            duration: Expiration duration in seconds (0 = no expiration)
        """
        expiration = 0
        if duration > 0:
            expiration = int(time.time()) + duration
        elif self.opts.expiration > 0:
            expiration = int(time.time()) + self.opts.expiration
        
        item = Item(key=key, value=value, expiration=expiration)
        
        with self._lock.writer_lock:
            self.items[key] = item
    
    def delete(self, key: str) -> None:
        """Delete an item from the cache.
        
        Args:
            key: The cache key
        """
        with self._lock.writer_lock:
            self.items.pop(key, None)
    
    def string(self) -> str:
        """Return string representation of the cache.
        
        Returns:
            str: String representation of the cache type
        """
        return "memory"
    
    def cleanup_expired(self) -> None:
        """Clean up expired items from the cache.
        
        This method removes all expired items from the cache.
        It's not part of the Cache interface but useful for maintenance.
        """
        current_time = int(time.time())
        expired_keys = []
        
        with self._lock.reader_lock:
            for key, item in self.items.items():
                if item.expiration > 0 and current_time > item.expiration:
                    expired_keys.append(key)
        
        if expired_keys:
            with self._lock.writer_lock:
                for key in expired_keys:
                    self.items.pop(key, None)


# Simple RWLock implementation for Python
class RWLock:
    """Reader-Writer lock implementation."""
    
    def __init__(self):
        self._read_ready = threading.Condition(threading.RLock())
        self._readers = 0
    
    @property
    def reader_lock(self):
        """Context manager for reader lock."""
        return self._ReaderLock(self)
    
    @property
    def writer_lock(self):
        """Context manager for writer lock."""
        return self._WriterLock(self)
    
    class _ReaderLock:
        def __init__(self, rwlock):
            self.rwlock = rwlock
        
        def __enter__(self):
            self.rwlock._read_ready.acquire()
            try:
                self.rwlock._readers += 1
            finally:
                self.rwlock._read_ready.release()
        
        def __exit__(self, exc_type, exc_val, exc_tb):
            self.rwlock._read_ready.acquire()
            try:
                self.rwlock._readers -= 1
                if self.rwlock._readers == 0:
                    self.rwlock._read_ready.notifyAll()
            finally:
                self.rwlock._read_ready.release()
    
    class _WriterLock:
        def __init__(self, rwlock):
            self.rwlock = rwlock
        
        def __enter__(self):
            self.rwlock._read_ready.acquire()
            while self.rwlock._readers > 0:
                self.rwlock._read_ready.wait()
        
        def __exit__(self, exc_type, exc_val, exc_tb):
            self.rwlock._read_ready.release()


# Monkey patch threading module to add RWLock
threading.RWLock = RWLock


def new_memory_cache(*options: Option) -> MemCache:
    """Create a new memory cache.
    
    This function matches the go-micro NewCache function for memory cache.
    
    Args:
        *options: Option functions to configure the cache
        
    Returns:
        MemCache: A new memory cache instance
    """
    opts = new_options(*options)
    return MemCache(opts)