"""Default configuration implementation for py-micro."""

from typing import Any, Dict, Optional, List, Callable
import asyncio
import json
import time
from datetime import datetime
from .config import Config, ConfigValue, Watcher, ChangeSet, ConfigEvent, ConfigEventHandler
from .value import Value, Values
from .options import ConfigOptions


class MemoryWatcher(Watcher):
    """In-memory configuration watcher."""
    
    def __init__(self):
        self._queue: asyncio.Queue[ChangeSet] = asyncio.Queue()
        self._stopped = False
    
    async def next(self) -> ChangeSet:
        """Get the next change set."""
        if self._stopped:
            raise StopAsyncIteration
        
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=1.0)
        except asyncio.TimeoutError:
            if self._stopped:
                raise StopAsyncIteration
            raise
    
    async def stop(self) -> None:
        """Stop watching."""
        self._stopped = True
        # Add a sentinel value to unblock any waiting next() calls
        try:
            self._queue.put_nowait(ChangeSet(
                data=b'{}',
                checksum='',
                format='json',
                source='memory',
                timestamp=datetime.now()
            ))
        except asyncio.QueueFull:
            pass
    
    def notify(self, change_set: ChangeSet) -> None:
        """Notify of a change."""
        if not self._stopped:
            try:
                self._queue.put_nowait(change_set)
            except asyncio.QueueFull:
                pass


class MemoryConfig(Config):
    """In-memory configuration implementation."""
    
    def __init__(self, options: Optional[ConfigOptions] = None):
        """Initialize memory config."""
        self._options = options or ConfigOptions()
        self._data: Dict[str, Any] = {}
        self._values = Values(self._data)
        self._watchers: List[MemoryWatcher] = []
        self._event_handlers: List[ConfigEventHandler] = []
        self._cache: Dict[str, tuple[Any, float]] = {}
        self._last_modified = time.time()
    
    async def init(self, **kwargs) -> None:
        """Initialize the config."""
        # Load from sources if provided
        if self._options.sources:
            for source in self._options.sources:
                try:
                    change_set = await source.read()
                    data = json.loads(change_set.data.decode('utf-8'))
                    self._data.update(data)
                except Exception as e:
                    if self._options.fail_fast:
                        raise
                    # Log error if logging is enabled
                    continue
    
    def get(self, path: str, default: Any = None) -> ConfigValue:
        """Get a configuration value."""
        # Check cache first
        if self._options.cache_enabled:
            cache_key = f"get:{path}"
            if cache_key in self._cache:
                cached_value, cached_time = self._cache[cache_key]
                if time.time() - cached_time < self._options.cache_ttl:
                    return cached_value
        
        value = self._values.get(path, default)
        
        result = ConfigValue(
            value=value.raw(),
            exists=value.exists(),
            timestamp=datetime.now(),
            source="memory"
        )
        
        # Cache the result
        if self._options.cache_enabled:
            cache_key = f"get:{path}"
            self._cache[cache_key] = (result, time.time())
        
        return result
    
    def set(self, path: str, value: Any) -> None:
        """Set a configuration value."""
        old_value = self._values.get(path).raw()
        self._values.set(path, value)
        self._last_modified = time.time()
        
        # Clear cache
        if self._options.cache_enabled:
            self._cache.clear()
        
        # Notify event handlers
        if self._options.log_changes:
            event = ConfigEvent(path, value, "set")
            self._notify_handlers(event)
        
        # Notify watchers
        if self._watchers:
            change_set = ChangeSet(
                data=json.dumps(self._data).encode('utf-8'),
                checksum=str(hash(json.dumps(self._data, sort_keys=True))),
                format='json',
                source='memory',
                timestamp=datetime.now()
            )
            
            for watcher in self._watchers:
                watcher.notify(change_set)
    
    def delete(self, path: str) -> None:
        """Delete a configuration value."""
        if self._values.exists(path):
            old_value = self._values.get(path).raw()
            self._values.delete(path)
            self._last_modified = time.time()
            
            # Clear cache
            if self._options.cache_enabled:
                self._cache.clear()
            
            # Notify event handlers
            if self._options.log_changes:
                event = ConfigEvent(path, old_value, "delete")
                self._notify_handlers(event)
            
            # Notify watchers
            if self._watchers:
                change_set = ChangeSet(
                    data=json.dumps(self._data).encode('utf-8'),
                    checksum=str(hash(json.dumps(self._data, sort_keys=True))),
                    format='json',
                    source='memory',
                    timestamp=datetime.now()
                )
                
                for watcher in self._watchers:
                    watcher.notify(change_set)
    
    def exists(self, path: str) -> bool:
        """Check if a configuration value exists."""
        return self._values.exists(path)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert config to dictionary."""
        return self._data.copy()
    
    def load(self, source: Dict[str, Any]) -> None:
        """Load configuration from source."""
        old_data = self._data.copy()
        self._data.update(source)
        self._last_modified = time.time()
        
        # Clear cache
        if self._options.cache_enabled:
            self._cache.clear()
        
        # Notify event handlers for changed values
        if self._options.log_changes:
            for key, value in source.items():
                if key not in old_data or old_data[key] != value:
                    event = ConfigEvent(key, value, "set")
                    self._notify_handlers(event)
        
        # Notify watchers
        if self._watchers:
            change_set = ChangeSet(
                data=json.dumps(self._data).encode('utf-8'),
                checksum=str(hash(json.dumps(self._data, sort_keys=True))),
                format='json',
                source='memory',
                timestamp=datetime.now()
            )
            
            for watcher in self._watchers:
                watcher.notify(change_set)
    
    async def watch(self, path: str = "") -> Watcher:
        """Watch for configuration changes."""
        if not self._options.watch_enabled:
            raise RuntimeError("Watching is disabled")
        
        watcher = MemoryWatcher()
        self._watchers.append(watcher)
        return watcher
    
    async def close(self) -> None:
        """Close the config."""
        # Stop all watchers
        for watcher in self._watchers:
            await watcher.stop()
        
        self._watchers.clear()
        self._event_handlers.clear()
        self._cache.clear()
        self._data.clear()
    
    def string(self) -> str:
        """String representation of config."""
        return f"MemoryConfig(keys={len(self._data)}, watchers={len(self._watchers)})"
    
    def value(self, path: str) -> Value:
        """Get value wrapper for path."""
        return self._values.get(path)
    
    def values(self) -> Values:
        """Get values wrapper."""
        return self._values
    
    def add_event_handler(self, handler: ConfigEventHandler) -> None:
        """Add event handler."""
        self._event_handlers.append(handler)
    
    def remove_event_handler(self, handler: ConfigEventHandler) -> None:
        """Remove event handler."""
        if handler in self._event_handlers:
            self._event_handlers.remove(handler)
    
    def _notify_handlers(self, event: ConfigEvent) -> None:
        """Notify event handlers."""
        for handler in self._event_handlers:
            try:
                handler(event)
            except Exception:
                # Ignore handler errors
                pass
    
    def keys(self) -> List[str]:
        """Get all configuration keys."""
        return self._values.keys()
    
    def clear(self) -> None:
        """Clear all configuration."""
        self._data.clear()
        self._cache.clear()
        self._last_modified = time.time()
        
        # Notify event handlers
        if self._options.log_changes:
            event = ConfigEvent("", None, "clear")
            self._notify_handlers(event)
    
    def merge(self, other: Dict[str, Any]) -> None:
        """Merge configuration with another dictionary."""
        def _deep_merge(target: Dict[str, Any], source: Dict[str, Any]) -> None:
            for key, value in source.items():
                if key in target and isinstance(target[key], dict) and isinstance(value, dict):
                    _deep_merge(target[key], value)
                else:
                    target[key] = value
        
        _deep_merge(self._data, other)
        self._last_modified = time.time()
        
        # Clear cache
        if self._options.cache_enabled:
            self._cache.clear()
    
    def last_modified(self) -> float:
        """Get last modification timestamp."""
        return self._last_modified
    
    def size(self) -> int:
        """Get configuration size (number of keys)."""
        return len(self._values.keys())
    
    def is_empty(self) -> bool:
        """Check if configuration is empty."""
        return len(self._data) == 0


# Default config instance
_default_config: Optional[Config] = None
_default_options = ConfigOptions()


def new_config(options: Optional[ConfigOptions] = None) -> Config:
    """Create a new configuration instance."""
    return MemoryConfig(options or ConfigOptions())


def get_default_config() -> Config:
    """Get the default configuration instance."""
    global _default_config
    if _default_config is None:
        _default_config = MemoryConfig(_default_options)
    return _default_config


def set_default_config(config: Config) -> None:
    """Set the default configuration instance."""
    global _default_config
    _default_config = config


def configure_default(**options) -> None:
    """Configure default options."""
    global _default_options
    for key, value in options.items():
        if hasattr(_default_options, key):
            setattr(_default_options, key, value)