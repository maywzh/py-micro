"""File configuration source for py-micro config."""

from typing import Any, Dict, Optional, List
from datetime import datetime
from pathlib import Path
import os
import hashlib
import asyncio
import aiofiles
from .source import Source, ChangeSet, BaseWatcher


class FileWatcher(BaseWatcher):
    """File-specific watcher implementation."""
    
    def __init__(self, source: 'FileSource', poll_interval: float = 1.0):
        """Initialize file watcher."""
        super().__init__(source, poll_interval)
        self._file_source = source
        self._last_mtime: Optional[float] = None
    
    async def _watch_loop(self) -> None:
        """Optimized watch loop for file source."""
        try:
            while self._running:
                try:
                    # Check if file has been modified
                    current_mtime = await self._file_source._get_mtime()
                    
                    if self._last_mtime != current_mtime:
                        self._last_mtime = current_mtime
                        changeset = await self._file_source.read()
                        
                        # Only notify if checksum actually changed
                        if self._last_checksum != changeset.checksum:
                            self._last_checksum = changeset.checksum
                            await self._queue.put(changeset)
                    
                    await asyncio.sleep(self.poll_interval)
                except Exception as e:
                    print(f"Error in file watch loop: {e}")
                    await asyncio.sleep(self.poll_interval)
        except asyncio.CancelledError:
            pass
    
    def string(self) -> str:
        """String representation of file watcher."""
        return f"FileWatcher(source={self._file_source.path}, poll_interval={self.poll_interval})"


class FileSource(Source):
    """File-based configuration source."""
    
    def __init__(
        self,
        path: str,
        format: Optional[str] = None,
        name: Optional[str] = None,
        encoding: str = 'utf-8',
        create_if_missing: bool = False,
        backup_on_write: bool = False
    ):
        """Initialize file source."""
        self.path = Path(path).resolve()
        self.encoding = encoding
        self.create_if_missing = create_if_missing
        self.backup_on_write = backup_on_write
        
        # Auto-detect format from file extension if not provided
        if format is None:
            self.format = self._detect_format()
        else:
            self.format = format.lower()
        
        # Use filename as name if not provided
        if name is None:
            self.name = f"file:{self.path.name}"
        else:
            self.name = name
        
        self._watchers: List[FileWatcher] = []
        
        # Create file if it doesn't exist and create_if_missing is True
        if self.create_if_missing and not self.path.exists():
            self._create_empty_file()
    
    def _detect_format(self) -> str:
        """Auto-detect format from file extension."""
        suffix = self.path.suffix.lower()
        
        if suffix in ('.json',):
            return 'json'
        elif suffix in ('.yaml', '.yml'):
            return 'yaml'
        elif suffix in ('.toml',):
            return 'toml'
        elif suffix in ('.ini', '.cfg', '.conf'):
            return 'ini'
        elif suffix in ('.xml',):
            return 'xml'
        elif suffix in ('.properties',):
            return 'properties'
        else:
            # Default to JSON for unknown extensions
            return 'json'
    
    def _create_empty_file(self) -> None:
        """Create an empty configuration file."""
        try:
            # Ensure parent directory exists
            self.path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create empty file with appropriate format
            if self.format == 'json':
                content = '{}'
            elif self.format in ('yaml', 'yml'):
                content = '# Configuration file\n'
            elif self.format == 'toml':
                content = '# Configuration file\n'
            else:
                content = ''
            
            with open(self.path, 'w', encoding=self.encoding) as f:
                f.write(content)
        except Exception as e:
            raise ValueError(f"Failed to create file {self.path}: {e}")
    
    async def _get_mtime(self) -> Optional[float]:
        """Get file modification time."""
        try:
            stat = await asyncio.to_thread(os.stat, self.path)
            return stat.st_mtime
        except (OSError, FileNotFoundError):
            return None
    
    async def _read_file(self) -> bytes:
        """Read file content as bytes."""
        try:
            async with aiofiles.open(self.path, 'rb') as f:
                return await f.read()
        except FileNotFoundError:
            if self.create_if_missing:
                self._create_empty_file()
                return await self._read_file()
            else:
                raise ValueError(f"Configuration file not found: {self.path}")
        except Exception as e:
            raise ValueError(f"Failed to read file {self.path}: {e}")
    
    async def _write_file(self, data: bytes) -> None:
        """Write data to file."""
        try:
            # Create backup if requested
            if self.backup_on_write and self.path.exists():
                backup_path = self.path.with_suffix(f"{self.path.suffix}.backup")
                await asyncio.to_thread(self.path.replace, backup_path)
            
            # Ensure parent directory exists
            await asyncio.to_thread(self.path.parent.mkdir, parents=True, exist_ok=True)
            
            # Write data to file
            async with aiofiles.open(self.path, 'wb') as f:
                await f.write(data)
        except Exception as e:
            raise ValueError(f"Failed to write file {self.path}: {e}")
    
    async def read(self) -> ChangeSet:
        """Read the configuration file."""
        # Read file content
        data = await self._read_file()
        
        # Calculate checksum
        checksum = hashlib.md5(data).hexdigest()
        
        # Get file stats
        try:
            stat = await asyncio.to_thread(os.stat, self.path)
            timestamp = datetime.fromtimestamp(stat.st_mtime)
            file_size = stat.st_size
        except (OSError, FileNotFoundError):
            timestamp = datetime.now()
            file_size = len(data)
        
        return ChangeSet(
            data=data,
            checksum=checksum,
            format=self.format,
            source=self.name,
            timestamp=timestamp,
            metadata={
                'path': str(self.path),
                'size': file_size,
                'encoding': self.encoding,
                'type': 'file'
            }
        )
    
    async def watch(self) -> FileWatcher:
        """Create a new watcher for this file source."""
        watcher = FileWatcher(self)
        self._watchers.append(watcher)
        return watcher
    
    async def write(self, changeset: ChangeSet) -> None:
        """Write configuration changes to file."""
        await self._write_file(changeset.data)
    
    async def close(self) -> None:
        """Close the file source and cleanup resources."""
        # Stop all watchers
        for watcher in self._watchers:
            await watcher.stop()
        self._watchers.clear()
    
    def supports_write(self) -> bool:
        """File source supports write operations."""
        return True
    
    def supports_watch(self) -> bool:
        """File source supports watch operations."""
        return True
    
    # Synchronous utility methods
    def exists(self) -> bool:
        """Check if the file exists."""
        return self.path.exists()
    
    def size(self) -> int:
        """Get file size in bytes."""
        try:
            return self.path.stat().st_size
        except (OSError, FileNotFoundError):
            return 0
    
    def mtime(self) -> Optional[datetime]:
        """Get file modification time."""
        try:
            return datetime.fromtimestamp(self.path.stat().st_mtime)
        except (OSError, FileNotFoundError):
            return None
    
    def is_readable(self) -> bool:
        """Check if file is readable."""
        return os.access(self.path, os.R_OK)
    
    def is_writable(self) -> bool:
        """Check if file is writable."""
        if self.path.exists():
            return os.access(self.path, os.W_OK)
        else:
            # Check if parent directory is writable
            return os.access(self.path.parent, os.W_OK)
    
    def string(self) -> str:
        """String representation of file source."""
        return (
            f"FileSource("
            f"path={self.path}, "
            f"format={self.format}, "
            f"encoding={self.encoding}, "
            f"exists={self.exists()}"
            f")"
        )
    
    def __repr__(self) -> str:
        """Representation of file source."""
        return self.string()


class MultiFileSource(Source):
    """Multi-file source that combines multiple configuration files."""
    
    def __init__(
        self,
        paths: List[str],
        format: Optional[str] = None,
        name: str = 'multifile',
        encoding: str = 'utf-8',
        merge_strategy: str = 'update'  # 'update' or 'deep_merge'
    ):
        """Initialize multi-file source."""
        self.paths = [Path(p).resolve() for p in paths]
        self.format = format
        self.name = name
        self.encoding = encoding
        self.merge_strategy = merge_strategy
        
        # Create individual file sources
        self.sources = []
        for i, path in enumerate(self.paths):
            source = FileSource(
                path=str(path),
                format=format,
                name=f"{name}_{i}",
                encoding=encoding
            )
            self.sources.append(source)
    
    async def read(self) -> ChangeSet:
        """Read and merge all configuration files."""
        import json
        
        merged_data = {}
        all_data = []
        sources = []
        latest_timestamp = datetime.min
        total_size = 0
        
        for source in self.sources:
            try:
                changeset = await source.read()
                all_data.append(changeset.data)
                sources.append(changeset.source)
                
                # Update latest timestamp
                if changeset.timestamp > latest_timestamp:
                    latest_timestamp = changeset.timestamp
                
                total_size += len(changeset.data)
                
                # Parse and merge data (assuming JSON for simplicity)
                if changeset.format.lower() == 'json':
                    try:
                        data = json.loads(changeset.data.decode(self.encoding))
                        if isinstance(data, dict):
                            if self.merge_strategy == 'deep_merge':
                                self._deep_merge(merged_data, data)
                            else:
                                merged_data.update(data)
                    except (json.JSONDecodeError, UnicodeDecodeError) as e:
                        print(f"Error parsing {source.path}: {e}")
            except Exception as e:
                print(f"Error reading {source.path}: {e}")
        
        # Create merged changeset
        merged_json = json.dumps(merged_data, ensure_ascii=False, sort_keys=True)
        merged_bytes = merged_json.encode(self.encoding)
        checksum = hashlib.md5(merged_bytes).hexdigest()
        
        return ChangeSet(
            data=merged_bytes,
            checksum=checksum,
            format='json',
            source=f"{self.name}({','.join(sources)})",
            timestamp=latest_timestamp,
            metadata={
                'paths': [str(p) for p in self.paths],
                'total_size': total_size,
                'file_count': len(self.sources),
                'merge_strategy': self.merge_strategy,
                'type': 'multifile'
            }
        )
    
    def _deep_merge(self, target: dict, source: dict) -> None:
        """Deep merge source into target."""
        for key, value in source.items():
            if key in target and isinstance(target[key], dict) and isinstance(value, dict):
                self._deep_merge(target[key], value)
            else:
                target[key] = value
    
    async def watch(self) -> 'MultiFileWatcher':
        """Create a watcher for all files."""
        return MultiFileWatcher(self.sources, self.name)
    
    async def write(self, changeset: ChangeSet) -> None:
        """Write to the first writable file."""
        for source in self.sources:
            if source.is_writable():
                await source.write(changeset)
                return
        
        raise ValueError("No writable files found")
    
    async def close(self) -> None:
        """Close all file sources."""
        for source in self.sources:
            await source.close()
    
    def string(self) -> str:
        """String representation of multi-file source."""
        return (
            f"MultiFileSource("
            f"name={self.name}, "
            f"files={len(self.paths)}, "
            f"merge_strategy={self.merge_strategy}"
            f")"
        )


class MultiFileWatcher:
    """Watcher for multiple files."""
    
    def __init__(self, sources: List[FileSource], name: str):
        """Initialize multi-file watcher."""
        self.sources = sources
        self.name = name
        self._watchers: List[FileWatcher] = []
        self._queue: asyncio.Queue = asyncio.Queue()
        self._running = False
        self._tasks: List[asyncio.Task] = []
    
    async def start(self) -> None:
        """Start watching all files."""
        if self._running:
            return
        
        self._running = True
        
        # Create watchers for all sources
        for source in self.sources:
            try:
                watcher = await source.watch()
                self._watchers.append(watcher)
                
                # Start a task to monitor this watcher
                task = asyncio.create_task(self._monitor_watcher(watcher))
                self._tasks.append(task)
            except Exception as e:
                print(f"Error creating watcher for {source.path}: {e}")
    
    async def _monitor_watcher(self, watcher: FileWatcher) -> None:
        """Monitor a single file watcher."""
        try:
            while self._running:
                changeset = await watcher.next()
                if changeset:
                    await self._queue.put(changeset)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"Error monitoring file watcher: {e}")
    
    async def next(self) -> Optional[ChangeSet]:
        """Get the next change set from any file."""
        if not self._running:
            await self.start()
        
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=30.0)
        except asyncio.TimeoutError:
            return None
    
    async def stop(self) -> None:
        """Stop watching all files."""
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
        """String representation of multi-file watcher."""
        return f"MultiFileWatcher(name={self.name}, files={len(self.sources)})"