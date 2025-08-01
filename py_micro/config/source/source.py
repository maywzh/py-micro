"""Configuration source interfaces for py-micro config."""

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, AsyncIterator, Callable, List
from datetime import datetime


@dataclass
class ChangeSet:
    """Represents a configuration change set."""
    data: bytes
    checksum: str
    format: str = 'json'
    source: str = 'unknown'
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def Sum(self) -> str:
        """Calculate MD5 checksum of the data (Go-style naming).
        
        Returns:
            MD5 checksum as hex string
        """
        import hashlib
        return hashlib.md5(self.data).hexdigest()
    
    def __post_init__(self):
        """Post-initialization processing."""
        if isinstance(self.timestamp, str):
            # Parse timestamp string if needed
            try:
                self.timestamp = datetime.fromisoformat(self.timestamp)
            except ValueError:
                self.timestamp = datetime.now()
    
    def string(self) -> str:
        """String representation of change set."""
        return (
            f"ChangeSet("
            f"source={self.source}, "
            f"format={self.format}, "
            f"checksum={self.checksum[:8]}..., "
            f"timestamp={self.timestamp.isoformat()}, "
            f"size={len(self.data)}"
            f")"
        )
    
    def __repr__(self) -> str:
        """Representation of change set."""
        return self.string()


class Watcher(ABC):
    """Abstract watcher interface for configuration changes."""
    
    @abstractmethod
    async def next(self) -> Optional[ChangeSet]:
        """Get the next change set."""
        pass
    
    def next_sync(self) -> Optional[ChangeSet]:
        """Get the next change set (synchronous version).
        
        Returns:
            Next ChangeSet or None if timeout/error
        """
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.next())
        except RuntimeError:
            # No event loop running, create a new one
            return asyncio.run(self.next())
        except Exception:
            return None
    
    @abstractmethod
    async def stop(self) -> None:
        """Stop watching for changes."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """String representation of watcher."""
        pass


class Source(ABC):
    """Abstract configuration source interface."""
    
    @abstractmethod
    async def read(self) -> ChangeSet:
        """Read the complete configuration."""
        pass
    
    def read_sync(self) -> ChangeSet:
        """Read configuration data (synchronous version).
        
        Returns:
            ChangeSet with configuration data
        """
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.read())
        except RuntimeError:
            # No event loop running, create a new one
            return asyncio.run(self.read())
    
    @abstractmethod
    async def watch(self) -> Watcher:
        """Watch for configuration changes."""
        pass
    
    def watch_sync(self) -> Watcher:
        """Watch for configuration changes (synchronous version).
        
        Returns:
            Watcher instance
        """
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.watch())
        except RuntimeError:
            # No event loop running, create a new one
            return asyncio.run(self.watch())
    
    @abstractmethod
    async def write(self, changeset: ChangeSet) -> None:
        """Write configuration changes (if supported)."""
        pass
    
    def write_sync(self, changeset: ChangeSet) -> None:
        """Write configuration data (synchronous version).
        
        Args:
            changeset: ChangeSet to write
        """
        try:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(self.write(changeset))
        except RuntimeError:
            # No event loop running, create a new one
            asyncio.run(self.write(changeset))
    
    @abstractmethod
    def string(self) -> str:
        """String representation of source."""
        pass
    
    async def close(self) -> None:
        """Close the source and cleanup resources."""
        pass
    
    def supports_write(self) -> bool:
        """Check if source supports write operations."""
        return True
    
    def supports_watch(self) -> bool:
        """Check if source supports watch operations."""
        return True


class BaseWatcher(Watcher):
    """Base watcher implementation with common functionality."""
    
    def __init__(self, source: Source, poll_interval: float = 1.0):
        """Initialize base watcher."""
        self.source = source
        self.poll_interval = poll_interval
        self._running = False
        self._queue: asyncio.Queue = asyncio.Queue()
        self._task: Optional[asyncio.Task] = None
        self._last_checksum: Optional[str] = None
    
    async def start(self) -> None:
        """Start watching for changes."""
        if self._running:
            return
        
        self._running = True
        self._task = asyncio.create_task(self._watch_loop())
    
    async def _watch_loop(self) -> None:
        """Main watch loop."""
        try:
            while self._running:
                try:
                    changeset = await self.source.read()
                    
                    # Check if configuration has changed
                    if self._last_checksum != changeset.checksum:
                        self._last_checksum = changeset.checksum
                        await self._queue.put(changeset)
                    
                    await asyncio.sleep(self.poll_interval)
                except Exception as e:
                    # Log error but continue watching
                    print(f"Error in watch loop: {e}")
                    await asyncio.sleep(self.poll_interval)
        except asyncio.CancelledError:
            pass
    
    async def next(self) -> Optional[ChangeSet]:
        """Get the next change set."""
        if not self._running:
            await self.start()
        
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=30.0)
        except asyncio.TimeoutError:
            return None
    
    async def stop(self) -> None:
        """Stop watching for changes."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
    
    def string(self) -> str:
        """String representation of watcher."""
        return f"BaseWatcher(source={self.source.string()}, poll_interval={self.poll_interval})"


class BaseSource(Source):
    """Base source implementation with common functionality."""
    
    def __init__(self, name: str = 'base'):
        """Initialize base source."""
        self.name = name
        self._watchers: List[BaseWatcher] = []
    
    async def watch(self) -> Watcher:
        """Create a new watcher for this source."""
        if not self.supports_watch():
            raise NotImplementedError(f"Source {self.name} does not support watching")
        
        watcher = BaseWatcher(self)
        self._watchers.append(watcher)
        return watcher
    
    async def write(self, changeset: ChangeSet) -> None:
        """Write configuration changes."""
        if not self.supports_write():
            raise NotImplementedError(f"Source {self.name} does not support writing")
        raise NotImplementedError("Write method must be implemented by subclass")
    
    async def close(self) -> None:
        """Close the source and cleanup resources."""
        # Stop all watchers
        for watcher in self._watchers:
            await watcher.stop()
        self._watchers.clear()
    
    def string(self) -> str:
        """String representation of source."""
        return f"BaseSource(name={self.name})"
    
    def __repr__(self) -> str:
        """Representation of source."""
        return self.string()


class MultiSource(Source):
    """Multi-source that combines multiple configuration sources."""
    
    def __init__(self, sources: List[Source], name: str = 'multi'):
        """Initialize multi-source."""
        self.sources = sources
        self.name = name
    
    async def read(self) -> ChangeSet:
        """Read from all sources and merge the results."""
        changesets = []
        
        for source in self.sources:
            try:
                changeset = await source.read()
                changesets.append(changeset)
            except Exception as e:
                print(f"Error reading from source {source.string()}: {e}")
        
        if not changesets:
            # Return empty changeset if no sources provided data
            import hashlib
            empty_data = b'{}'
            checksum = hashlib.md5(empty_data).hexdigest()
            return ChangeSet(
                data=empty_data,
                checksum=checksum,
                format='json',
                source=self.name,
                timestamp=datetime.now()
            )
        
        # Merge all changesets
        return self._merge_changesets(changesets)
    
    def _merge_changesets(self, changesets: List[ChangeSet]) -> ChangeSet:
        """Merge multiple changesets into one."""
        import json
        import hashlib
        
        merged_data = {}
        merged_metadata = {}
        sources = []
        latest_timestamp = datetime.min
        
        for changeset in changesets:
            sources.append(changeset.source)
            
            # Update latest timestamp
            if changeset.timestamp > latest_timestamp:
                latest_timestamp = changeset.timestamp
            
            # Merge metadata
            merged_metadata.update(changeset.metadata)
            
            # Merge data (assuming JSON format for simplicity)
            try:
                if changeset.format.lower() == 'json':
                    data = json.loads(changeset.data.decode('utf-8'))
                    if isinstance(data, dict):
                        merged_data.update(data)
                else:
                    # For non-JSON formats, store under source name
                    merged_data[changeset.source] = changeset.data.decode('utf-8', errors='replace')
            except Exception as e:
                print(f"Error merging changeset from {changeset.source}: {e}")
        
        # Create merged changeset
        merged_json = json.dumps(merged_data, ensure_ascii=False, sort_keys=True)
        merged_bytes = merged_json.encode('utf-8')
        checksum = hashlib.md5(merged_bytes).hexdigest()
        
        return ChangeSet(
            data=merged_bytes,
            checksum=checksum,
            format='json',
            source=f"{self.name}({','.join(sources)})",
            timestamp=latest_timestamp,
            metadata=merged_metadata
        )
    
    async def watch(self) -> Watcher:
        """Watch all sources for changes."""
        return MultiWatcher(self.sources, self.name)
    
    async def write(self, changeset: ChangeSet) -> None:
        """Write to all sources that support writing."""
        errors = []
        
        for source in self.sources:
            if source.supports_write():
                try:
                    await source.write(changeset)
                except Exception as e:
                    errors.append(f"{source.string()}: {e}")
        
        if errors:
            raise ValueError(f"Failed to write to some sources: {'; '.join(errors)}")
    
    async def close(self) -> None:
        """Close all sources."""
        for source in self.sources:
            await source.close()
    
    def supports_write(self) -> bool:
        """Check if any source supports write operations."""
        return any(source.supports_write() for source in self.sources)
    
    def supports_watch(self) -> bool:
        """Check if any source supports watch operations."""
        return any(source.supports_watch() for source in self.sources)
    
    def string(self) -> str:
        """String representation of multi-source."""
        source_names = [source.string() for source in self.sources]
        return f"MultiSource(name={self.name}, sources=[{', '.join(source_names)}])"


class MultiWatcher(Watcher):
    """Watcher for multiple sources."""
    
    def __init__(self, sources: List[Source], name: str = 'multi'):
        """Initialize multi-watcher."""
        self.sources = sources
        self.name = name
        self._watchers: List[Watcher] = []
        self._queue: asyncio.Queue = asyncio.Queue()
        self._running = False
        self._tasks: List[asyncio.Task] = []
    
    async def start(self) -> None:
        """Start watching all sources."""
        if self._running:
            return
        
        self._running = True
        
        # Create watchers for all sources
        for source in self.sources:
            if source.supports_watch():
                try:
                    watcher = await source.watch()
                    self._watchers.append(watcher)
                    
                    # Start a task to monitor this watcher
                    task = asyncio.create_task(self._monitor_watcher(watcher))
                    self._tasks.append(task)
                except Exception as e:
                    print(f"Error creating watcher for {source.string()}: {e}")
    
    async def _monitor_watcher(self, watcher: Watcher) -> None:
        """Monitor a single watcher and forward changes."""
        try:
            while self._running:
                changeset = await watcher.next()
                if changeset:
                    await self._queue.put(changeset)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"Error monitoring watcher {watcher.string()}: {e}")
    
    async def next(self) -> Optional[ChangeSet]:
        """Get the next change set from any source."""
        if not self._running:
            await self.start()
        
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=30.0)
        except asyncio.TimeoutError:
            return None
    
    async def stop(self) -> None:
        """Stop watching all sources."""
        self._running = False
        
        # Stop all watchers
        for watcher in self._watchers:
            await watcher.stop()
        
        # Cancel all tasks
        for task in self._tasks:
            task.cancel()
        
        # Wait for tasks to complete
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        
        self._watchers.clear()
        self._tasks.clear()
    
    def string(self) -> str:
        """String representation of multi-watcher."""
        return f"MultiWatcher(name={self.name}, watchers={len(self._watchers)})"