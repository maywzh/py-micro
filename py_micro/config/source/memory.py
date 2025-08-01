"""Memory configuration source for py-micro config."""

from typing import Any, Dict, Optional
from datetime import datetime
import json
import hashlib
import asyncio
from .source import Source, ChangeSet, BaseWatcher


class MemoryWatcher(BaseWatcher):
    """Memory-specific watcher implementation."""
    
    def __init__(self, source: 'MemorySource', poll_interval: float = 0.1):
        """Initialize memory watcher with faster polling."""
        super().__init__(source, poll_interval)
        self._memory_source = source
    
    async def _watch_loop(self) -> None:
        """Optimized watch loop for memory source."""
        try:
            while self._running:
                try:
                    # Check if data has changed
                    current_checksum = self._memory_source._calculate_checksum()
                    
                    if self._last_checksum != current_checksum:
                        changeset = await self._memory_source.read()
                        self._last_checksum = changeset.checksum
                        await self._queue.put(changeset)
                    
                    await asyncio.sleep(self.poll_interval)
                except Exception as e:
                    print(f"Error in memory watch loop: {e}")
                    await asyncio.sleep(self.poll_interval)
        except asyncio.CancelledError:
            pass
    
    def string(self) -> str:
        """String representation of memory watcher."""
        return f"MemoryWatcher(source={self._memory_source.name}, poll_interval={self.poll_interval})"


class MemorySource(Source):
    """In-memory configuration source."""
    
    def __init__(
        self,
        data: Optional[Dict[str, Any]] = None,
        name: str = 'memory',
        format: str = 'json'
    ):
        """Initialize memory source."""
        self.name = name
        self.format = format
        self._data = data or {}
        self._watchers: list[MemoryWatcher] = []
        self._last_modified = datetime.now()
    
    def _calculate_checksum(self) -> str:
        """Calculate checksum of current data."""
        json_str = json.dumps(self._data, sort_keys=True, ensure_ascii=False)
        return hashlib.md5(json_str.encode('utf-8')).hexdigest()
    
    async def read(self) -> ChangeSet:
        """Read the current configuration data."""
        # Serialize data to bytes
        json_str = json.dumps(self._data, ensure_ascii=False, indent=2)
        data_bytes = json_str.encode('utf-8')
        
        # Calculate checksum
        checksum = self._calculate_checksum()
        
        return ChangeSet(
            data=data_bytes,
            checksum=checksum,
            format=self.format,
            source=self.name,
            timestamp=self._last_modified,
            metadata={
                'size': len(data_bytes),
                'keys': list(self._data.keys()),
                'type': 'memory'
            }
        )
    
    async def watch(self) -> MemoryWatcher:
        """Create a new watcher for this memory source."""
        watcher = MemoryWatcher(self)
        self._watchers.append(watcher)
        return watcher
    
    async def write(self, changeset: ChangeSet) -> None:
        """Write configuration changes to memory."""
        try:
            # Parse the changeset data
            if changeset.format.lower() == 'json':
                new_data = json.loads(changeset.data.decode('utf-8'))
                if isinstance(new_data, dict):
                    self._data = new_data
                    self._last_modified = datetime.now()
                else:
                    raise ValueError("JSON data must be a dictionary")
            else:
                raise ValueError(f"Unsupported format for memory source: {changeset.format}")
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise ValueError(f"Failed to parse changeset data: {e}")
    
    async def close(self) -> None:
        """Close the memory source and cleanup resources."""
        # Stop all watchers
        for watcher in self._watchers:
            await watcher.stop()
        self._watchers.clear()
    
    def supports_write(self) -> bool:
        """Memory source supports write operations."""
        return True
    
    def supports_watch(self) -> bool:
        """Memory source supports watch operations."""
        return True
    
    # Synchronous methods for direct data manipulation
    def get(self, key: str, default: Any = None) -> Any:
        """Get a value from memory."""
        keys = key.split('.')
        current = self._data
        
        for k in keys:
            if isinstance(current, dict) and k in current:
                current = current[k]
            else:
                return default
        
        return current
    
    def set(self, key: str, value: Any) -> None:
        """Set a value in memory."""
        keys = key.split('.')
        current = self._data
        
        # Navigate to the parent of the target key
        for k in keys[:-1]:
            if k not in current:
                current[k] = {}
            elif not isinstance(current[k], dict):
                current[k] = {}
            current = current[k]
        
        # Set the final value
        current[keys[-1]] = value
        self._last_modified = datetime.now()
    
    def delete(self, key: str) -> bool:
        """Delete a value from memory."""
        keys = key.split('.')
        current = self._data
        
        # Navigate to the parent of the target key
        for k in keys[:-1]:
            if isinstance(current, dict) and k in current:
                current = current[k]
            else:
                return False
        
        # Delete the final key
        if isinstance(current, dict) and keys[-1] in current:
            del current[keys[-1]]
            self._last_modified = datetime.now()
            return True
        
        return False
    
    def exists(self, key: str) -> bool:
        """Check if a key exists in memory."""
        keys = key.split('.')
        current = self._data
        
        for k in keys:
            if isinstance(current, dict) and k in current:
                current = current[k]
            else:
                return False
        
        return True
    
    def keys(self) -> list[str]:
        """Get all top-level keys."""
        return list(self._data.keys())
    
    def clear(self) -> None:
        """Clear all data from memory."""
        self._data.clear()
        self._last_modified = datetime.now()
    
    def update(self, data: Dict[str, Any]) -> None:
        """Update memory data with new dictionary."""
        self._data.update(data)
        self._last_modified = datetime.now()
    
    def merge(self, data: Dict[str, Any]) -> None:
        """Deep merge data into memory."""
        def deep_merge(target: dict, source: dict) -> dict:
            for key, value in source.items():
                if key in target and isinstance(target[key], dict) and isinstance(value, dict):
                    deep_merge(target[key], value)
                else:
                    target[key] = value
            return target
        
        deep_merge(self._data, data)
        self._last_modified = datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        """Get a copy of all data as dictionary."""
        import copy
        return copy.deepcopy(self._data)
    
    def from_dict(self, data: Dict[str, Any]) -> None:
        """Replace all data with new dictionary."""
        import copy
        self._data = copy.deepcopy(data)
        self._last_modified = datetime.now()
    
    def size(self) -> int:
        """Get the number of top-level keys."""
        return len(self._data)
    
    def is_empty(self) -> bool:
        """Check if memory is empty."""
        return len(self._data) == 0
    
    def last_modified(self) -> datetime:
        """Get the last modification time."""
        return self._last_modified
    
    def string(self) -> str:
        """String representation of memory source."""
        return (
            f"MemorySource("
            f"name={self.name}, "
            f"format={self.format}, "
            f"keys={len(self._data)}, "
            f"last_modified={self._last_modified.isoformat()}"
            f")"
        )
    
    def __repr__(self) -> str:
        """Representation of memory source."""
        return self.string()
    
    def __len__(self) -> int:
        """Get the number of top-level keys."""
        return len(self._data)
    
    def __contains__(self, key: str) -> bool:
        """Check if a key exists."""
        return self.exists(key)
    
    def __getitem__(self, key: str) -> Any:
        """Get a value by key."""
        result = self.get(key)
        if result is None and not self.exists(key):
            raise KeyError(f"Key '{key}' not found")
        return result
    
    def __setitem__(self, key: str, value: Any) -> None:
        """Set a value by key."""
        self.set(key, value)
    
    def __delitem__(self, key: str) -> None:
        """Delete a value by key."""
        if not self.delete(key):
            raise KeyError(f"Key '{key}' not found")