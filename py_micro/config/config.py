"""Main configuration manager for py-micro."""

from typing import Any, Dict, List, Optional, Union, Callable, Set, Type
from pathlib import Path
import asyncio
import logging
from datetime import datetime
from dataclasses import dataclass, field
from contextlib import asynccontextmanager

from .source import Source, ChangeSet, get_source, create_source
from .reader import Reader, get_reader, create_reader
from .loader import Loader, get_loader, create_loader
from .encoder import Encoder, get_encoder, create_encoder
# from .watcher import Watcher, ChangeEvent, ChangeType  # watcher module not available
# from .merger import Merger, get_merger, create_merger  # merger module not available
# from .validator import Validator, get_validator, create_validator  # validator module not available
# from .transformer import Transformer, get_transformer, create_transformer  # transformer module not available


@dataclass
class ConfigOptions:
    """Configuration options for Config manager."""
    
    # Source options
    sources: List[Union[str, Source]] = field(default_factory=list)
    source_options: Dict[str, Any] = field(default_factory=dict)
    
    # Reader options
    readers: List[Union[str, Reader]] = field(default_factory=list)
    reader_options: Dict[str, Any] = field(default_factory=dict)
    
    # Loader options
    loaders: List[Union[str, Loader]] = field(default_factory=list)
    loader_options: Dict[str, Any] = field(default_factory=dict)
    
    # Encoder options
    encoders: List[Union[str, Encoder]] = field(default_factory=list)
    encoder_options: Dict[str, Any] = field(default_factory=dict)
    
    # Merger options
    merger: Union[str, Any] = 'deep'
    merger_options: Dict[str, Any] = field(default_factory=dict)
    
    # Validator options
    validators: List[Union[str, Any]] = field(default_factory=list)
    validator_options: Dict[str, Any] = field(default_factory=dict)
    
    # Transformer options
    transformers: List[Union[str, Any]] = field(default_factory=list)
    transformer_options: Dict[str, Any] = field(default_factory=dict)
    
    # Watch options
    watch: bool = False
    watch_interval: float = 1.0
    watch_debounce: float = 0.1
    
    # Cache options
    cache_enabled: bool = True
    cache_ttl: Optional[float] = None
    
    # Error handling
    strict_mode: bool = False
    ignore_missing: bool = True
    continue_on_error: bool = True
    
    # Logging
    logger: Optional[logging.Logger] = None
    log_level: str = 'INFO'
    
    # Performance
    async_load: bool = True
    max_concurrent: int = 10
    load_timeout: float = 30.0


class Config:
    """Main configuration manager.
    
    This class provides a unified interface for loading, managing, and watching
    configuration data from multiple sources with various formats.
    
    Example:
        ```python
        # Basic usage
        config = Config()
        await config.load_from_file('config.json')
        value = config.get('database.host')
        
        # Advanced usage with multiple sources
        config = Config(ConfigOptions(
            sources=['file://config.yaml', 'env://APP_'],
            watch=True
        ))
        await config.load()
        
        # Watch for changes
        async def on_change(event):
            print(f"Config changed: {event.path}")
        
        config.on_change(on_change)
        await config.start_watching()
        ```
    """
    
    def __init__(self, options: Optional[ConfigOptions] = None):
        """Initialize configuration manager.
        
        Args:
            options: Configuration options
        """
        self.options = options or ConfigOptions()
        
        # Set up logging
        self.logger = self.options.logger or logging.getLogger(__name__)
        self.logger.setLevel(getattr(logging, self.options.log_level.upper()))
        
        # Configuration data
        self._data: Dict[str, Any] = {}
        self._metadata: Dict[str, Any] = {}
        self._sources: List[Source] = []
        self._watchers: List[Any] = []
        
        # Change callbacks
        self._change_callbacks: List[Callable[[Any], None]] = []
        
        # State
        self._loaded = False
        self._watching = False
        self._watch_task: Optional[asyncio.Task] = None
        
        # Cache
        self._cache: Dict[str, Any] = {}
        self._cache_timestamps: Dict[str, datetime] = {}
        
        # Initialize components
        self._setup_components()
    
    def _setup_components(self) -> None:
        """Set up configuration components."""
        # Set up sources
        for source_spec in self.options.sources:
            if isinstance(source_spec, str):
                source = create_source(source_spec, **self.options.source_options)
            else:
                source = source_spec
            
            if source:
                self._sources.append(source)
        
        # Set up merger (placeholder implementation)
        if isinstance(self.options.merger, str):
            # self.merger = create_merger(self.options.merger, **self.options.merger_options)
            self.merger = None  # Placeholder
        else:
            self.merger = self.options.merger
        
        # Set up validators (placeholder implementation)
        self.validators = []
        for validator_spec in self.options.validators:
            if isinstance(validator_spec, str):
                # validator = create_validator(validator_spec, **self.options.validator_options)
                validator = None  # Placeholder
            else:
                validator = validator_spec
            
            if validator:
                self.validators.append(validator)
        
        # Set up transformers (placeholder implementation)
        self.transformers = []
        for transformer_spec in self.options.transformers:
            if isinstance(transformer_spec, str):
                # transformer = create_transformer(transformer_spec, **self.options.transformer_options)
                transformer = None  # Placeholder
            else:
                transformer = transformer_spec
            
            if transformer:
                 self.transformers.append(transformer)
    
    def Load(self, **kwargs) -> bool:
        """Load configuration from all configured sources (Go-style naming, sync version).
        
        Args:
            **kwargs: Additional options for loading
            
        Returns:
            True if loading was successful, False otherwise
        """
        return self.load_sync(**kwargs)
    
    def load_sync(self, **kwargs) -> bool:
        """Load configuration from all configured sources (synchronous version).
        
        Args:
            **kwargs: Additional options for loading
            
        Returns:
            True if loading was successful, False otherwise
        """
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.load(**kwargs))
        except RuntimeError:
            # No event loop running, create a new one
            return asyncio.run(self.load(**kwargs))
    
    async def load(self, **kwargs) -> bool:
        """Load configuration from all configured sources.
        
        Args:
            **kwargs: Additional options for loading
            
        Returns:
            True if loading was successful, False otherwise
        """
        try:
            if not self._sources:
                self.logger.warning("No sources configured for loading")
                return True
            
            # Load from all sources
            change_sets = []
            
            if self.options.async_load:
                # Load asynchronously with concurrency limit
                semaphore = asyncio.Semaphore(self.options.max_concurrent)
                
                async def load_source(source: Source) -> Optional[ChangeSet]:
                    async with semaphore:
                        try:
                            return await asyncio.wait_for(
                                source.read(),
                                timeout=self.options.load_timeout
                            )
                        except Exception as e:
                            if self.options.strict_mode:
                                raise
                            self.logger.error(f"Failed to load from source {source}: {e}")
                            return None
                
                tasks = [load_source(source) for source in self._sources]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for result in results:
                    if isinstance(result, Exception):
                        if self.options.strict_mode:
                            raise result
                        self.logger.error(f"Source loading failed: {result}")
                    elif result is not None:
                        change_sets.append(result)
            else:
                # Load synchronously
                for source in self._sources:
                    try:
                        change_set = await source.read()
                        if change_set:
                            change_sets.append(change_set)
                    except Exception as e:
                        if self.options.strict_mode:
                            raise
                        self.logger.error(f"Failed to load from source {source}: {e}")
                        if not self.options.continue_on_error:
                            return False
            
            # Merge all change sets
            merged_data = {}
            for change_set in change_sets:
                if change_set.data:
                    merged_data = await self.merger.merge(merged_data, change_set.data)
            
            # Apply transformers
            for transformer in self.transformers:
                merged_data = await transformer.transform(merged_data)
            
            # Validate data
            for validator in self.validators:
                validation_result = await validator.validate(merged_data)
                if not validation_result.valid:
                    if self.options.strict_mode:
                        raise ValueError(f"Validation failed: {validation_result.errors}")
                    self.logger.warning(f"Validation warnings: {validation_result.errors}")
            
            # Update configuration data
            self._data = merged_data
            self._metadata = {
                'loaded_at': datetime.now(),
                'sources': [str(source) for source in self._sources],
                'change_sets': len(change_sets),
                'total_keys': self._count_keys(merged_data)
            }
            
            self._loaded = True
            self.logger.info(f"Loaded configuration from {len(change_sets)} sources")
            
            # Clear cache
            if self.options.cache_enabled:
                self._cache.clear()
                self._cache_timestamps.clear()
            
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to load configuration: {e}")
            if self.options.strict_mode:
                raise
            return False
    
    async def load_from_file(self, file_path: Union[str, Path], **kwargs) -> bool:
        """Load configuration from a file.
        
        Args:
            file_path: Path to configuration file
            **kwargs: Additional options
            
        Returns:
            True if loading was successful, False otherwise
        """
        try:
            file_source = create_source('file', path=str(file_path), **kwargs)
            if not file_source:
                return False
            
            change_set = await file_source.read()
            if not change_set or not change_set.data:
                return False
            
            # Apply transformers
            data = change_set.data
            for transformer in self.transformers:
                data = await transformer.transform(data)
            
            # Validate data
            for validator in self.validators:
                validation_result = await validator.validate(data)
                if not validation_result.valid:
                    if self.options.strict_mode:
                        raise ValueError(f"Validation failed: {validation_result.errors}")
                    self.logger.warning(f"Validation warnings: {validation_result.errors}")
            
            # Merge with existing data
            if self._data:
                self._data = await self.merger.merge(self._data, data)
            else:
                self._data = data
            
            self._loaded = True
            self.logger.info(f"Loaded configuration from file: {file_path}")
            
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to load from file {file_path}: {e}")
            if self.options.strict_mode:
                raise
            return False
    
    async def load_from_uri(self, uri: str, **kwargs) -> bool:
        """Load configuration from a URI.
        
        Args:
            uri: URI to load from
            **kwargs: Additional options
            
        Returns:
            True if loading was successful, False otherwise
        """
        try:
            source = create_source(uri, **kwargs)
            if not source:
                return False
            
            change_set = await source.read()
            if not change_set or not change_set.data:
                return False
            
            # Apply transformers
            data = change_set.data
            for transformer in self.transformers:
                data = await transformer.transform(data)
            
            # Validate data
            for validator in self.validators:
                validation_result = await validator.validate(data)
                if not validation_result.valid:
                    if self.options.strict_mode:
                        raise ValueError(f"Validation failed: {validation_result.errors}")
                    self.logger.warning(f"Validation warnings: {validation_result.errors}")
            
            # Merge with existing data
            if self._data:
                self._data = await self.merger.merge(self._data, data)
            else:
                self._data = data
            
            self._loaded = True
            self.logger.info(f"Loaded configuration from URI: {uri}")
            
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to load from URI {uri}: {e}")
            if self.options.strict_mode:
                raise
            return False
    
    def Get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by key (Go-style naming).
        
        Args:
            key: Configuration key (supports dot notation)
            default: Default value if key not found
            
        Returns:
            Configuration value or default
        """
        return self.get(key, default)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by key.
        
        Args:
            key: Configuration key (supports dot notation)
            default: Default value if key not found
            
        Returns:
            Configuration value or default
        """
        if not self._loaded:
            self.logger.warning("Configuration not loaded yet")
            return default
        
        # Check cache first
        if self.options.cache_enabled and key in self._cache:
            cache_time = self._cache_timestamps.get(key)
            if cache_time and (self.options.cache_ttl is None or 
                              (datetime.now() - cache_time).total_seconds() < self.options.cache_ttl):
                return self._cache[key]
        
        # Navigate through nested dictionaries
        try:
            value = self._data
            for part in key.split('.'):
                if isinstance(value, dict) and part in value:
                    value = value[part]
                else:
                    return default
            
            # Cache the result
            if self.options.cache_enabled:
                self._cache[key] = value
                self._cache_timestamps[key] = datetime.now()
            
            return value
        
        except Exception:
            return default
    
    def Set(self, key: str, value: Any) -> None:
        """Set configuration value by key (Go-style naming).
        
        Args:
            key: Configuration key (supports dot notation)
            value: Value to set
        """
        self.set(key, value)
    
    def set(self, key: str, value: Any) -> None:
        """Set configuration value by key.
        
        Args:
            key: Configuration key (supports dot notation)
            value: Value to set
        """
        # Navigate and create nested structure
        current = self._data
        parts = key.split('.')
        
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            elif not isinstance(current[part], dict):
                current[part] = {}
            current = current[part]
        
        current[parts[-1]] = value
        
        # Clear cache for this key and related keys
        if self.options.cache_enabled:
            keys_to_remove = [k for k in self._cache.keys() if k.startswith(key)]
            for k in keys_to_remove:
                self._cache.pop(k, None)
                self._cache_timestamps.pop(k, None)
        
        self.logger.debug(f"Set configuration key: {key}")
    
    def get_sync(self, key: str, default: Any = None) -> Any:
        """Get configuration value by key (synchronous version).
        
        Args:
            key: Configuration key (supports dot notation)
            default: Default value if key not found
            
        Returns:
            Configuration value or default
        """
        return self.get(key, default)
    
    def set_sync(self, key: str, value: Any) -> None:
        """Set configuration value by key (synchronous version).
        
        Args:
            key: Configuration key (supports dot notation)
            value: Value to set
        """
        self.set(key, value)
    
    def Clear(self) -> None:
        """Clear all configuration data (Go-style naming)."""
        self.clear()
    
    def clear(self) -> None:
        """Clear all configuration data."""
        self._data.clear()
        if self.options.cache_enabled:
            self._cache.clear()
            self._cache_timestamps.clear()
        self.logger.debug("Cleared all configuration data")
    
    def Has(self, key: str) -> bool:
        """Check if configuration key exists (Go-style naming).
        
        Args:
            key: Configuration key (supports dot notation)
            
        Returns:
            True if key exists, False otherwise
        """
        return self.has(key)
    
    def has(self, key: str) -> bool:
        """Check if configuration key exists.
        
        Args:
            key: Configuration key (supports dot notation)
            
        Returns:
            True if key exists, False otherwise
        """
        return self.get(key, object()) is not object()
    
    def delete(self, key: str) -> bool:
        """Delete configuration key.
        
        Args:
            key: Configuration key (supports dot notation)
            
        Returns:
            True if key was deleted, False if not found
        """
        try:
            current = self._data
            parts = key.split('.')
            
            # Navigate to parent
            for part in parts[:-1]:
                if isinstance(current, dict) and part in current:
                    current = current[part]
                else:
                    return False
            
            # Delete the key
            if isinstance(current, dict) and parts[-1] in current:
                del current[parts[-1]]
                
                # Clear cache
                if self.options.cache_enabled:
                    keys_to_remove = [k for k in self._cache.keys() if k.startswith(key)]
                    for k in keys_to_remove:
                        self._cache.pop(k, None)
                        self._cache_timestamps.pop(k, None)
                
                self.logger.debug(f"Deleted configuration key: {key}")
                return True
            
            return False
        
        except Exception:
            return False
    
    def Keys(self, prefix: str = '') -> List[str]:
        """Get all configuration keys (Go-style naming).
        
        Args:
            prefix: Key prefix to filter by
            
        Returns:
            List of configuration keys
        """
        return self.keys(prefix)
    
    def keys(self, prefix: str = '') -> List[str]:
        """Get all configuration keys.
        
        Args:
            prefix: Key prefix to filter by
            
        Returns:
            List of configuration keys
        """
        def collect_keys(data: Dict[str, Any], current_prefix: str = '') -> List[str]:
            keys = []
            for key, value in data.items():
                full_key = f"{current_prefix}.{key}" if current_prefix else key
                keys.append(full_key)
                
                if isinstance(value, dict):
                    keys.extend(collect_keys(value, full_key))
            
            return keys
        
        all_keys = collect_keys(self._data)
        
        if prefix:
            return [key for key in all_keys if key.startswith(prefix)]
        
        return all_keys
    
    def to_dict(self) -> Dict[str, Any]:
        """Get configuration as dictionary.
        
        Returns:
            Configuration data as dictionary
        """
        return self._data.copy()
    
    def Update(self, data: Dict[str, Any]) -> None:
        """Update configuration with new data (Go-style naming).
        
        Args:
            data: Data to merge into configuration
        """
        self.update(data)
    
    def update(self, data: Dict[str, Any]) -> None:
        """Update configuration with new data.
        
        Args:
            data: Data to merge into configuration
        """
        if data:
            asyncio.create_task(self._update_async(data))
    
    async def _update_async(self, data: Dict[str, Any]) -> None:
        """Async update helper."""
        self._data = await self.merger.merge(self._data, data)
        
        # Clear cache
        if self.options.cache_enabled:
            self._cache.clear()
            self._cache_timestamps.clear()
    
    def on_change(self, callback: Callable[[Any], None]) -> None:
        """Register change callback.
        
        Args:
            callback: Function to call when configuration changes
        """
        self._change_callbacks.append(callback)
    
    def off_change(self, callback: Callable[[Any], None]) -> None:
        """Unregister change callback.
        
        Args:
            callback: Function to remove from callbacks
        """
        if callback in self._change_callbacks:
            self._change_callbacks.remove(callback)
    
    async def start_watching(self) -> None:
        """Start watching for configuration changes."""
        if self._watching:
            return
        
        if not self.options.watch:
            self.logger.warning("Watching not enabled in options")
            return
        
        # Set up watchers for all sources
        for source in self._sources:
            try:
                watcher = await source.watch()
                if watcher:
                    self._watchers.append(watcher)
            except Exception as e:
                self.logger.error(f"Failed to create watcher for source {source}: {e}")
        
        if not self._watchers:
            self.logger.warning("No watchers available")
            return
        
        self._watching = True
        self._watch_task = asyncio.create_task(self._watch_loop())
        self.logger.info("Started watching for configuration changes")
    
    async def stop_watching(self) -> None:
        """Stop watching for configuration changes."""
        if not self._watching:
            return
        
        self._watching = False
        
        if self._watch_task:
            self._watch_task.cancel()
            try:
                await self._watch_task
            except asyncio.CancelledError:
                pass
            self._watch_task = None
        
        # Stop all watchers
        for watcher in self._watchers:
            try:
                await watcher.stop()
            except Exception as e:
                self.logger.error(f"Failed to stop watcher: {e}")
        
        self._watchers.clear()
        self.logger.info("Stopped watching for configuration changes")
    
    async def _watch_loop(self) -> None:
        """Main watch loop."""
        try:
            while self._watching:
                # Check all watchers for changes
                for watcher in self._watchers:
                    try:
                        if await watcher.has_changes():
                            # Reload configuration
                            await self.load()
                            
                            # Notify callbacks
                            event = ChangeEvent(
                                type=ChangeType.UPDATE,
                                path='',
                                old_value=None,
                                new_value=self._data,
                                source=str(watcher),
                                timestamp=datetime.now()
                            )
                            
                            for callback in self._change_callbacks:
                                try:
                                    if asyncio.iscoroutinefunction(callback):
                                        await callback(event)
                                    else:
                                        callback(event)
                                except Exception as e:
                                    self.logger.error(f"Change callback failed: {e}")
                    
                    except Exception as e:
                        self.logger.error(f"Watcher check failed: {e}")
                
                # Wait before next check
                await asyncio.sleep(self.options.watch_interval)
        
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self.logger.error(f"Watch loop failed: {e}")
    
    def _count_keys(self, data: Dict[str, Any]) -> int:
        """Count total number of keys in nested dictionary."""
        count = 0
        for value in data.values():
            count += 1
            if isinstance(value, dict):
                count += self._count_keys(value)
        return count
    
    @asynccontextmanager
    async def watch_context(self):
        """Context manager for watching configuration changes."""
        await self.start_watching()
        try:
            yield self
        finally:
            await self.stop_watching()
    
    def get_metadata(self) -> Dict[str, Any]:
        """Get configuration metadata.
        
        Returns:
            Dictionary containing metadata about the configuration
        """
        return self._metadata.copy()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get configuration statistics.
        
        Returns:
            Dictionary containing configuration statistics
        """
        return {
            'loaded': self._loaded,
            'watching': self._watching,
            'sources_count': len(self._sources),
            'watchers_count': len(self._watchers),
            'callbacks_count': len(self._change_callbacks),
            'total_keys': self._count_keys(self._data),
            'cache_size': len(self._cache) if self.options.cache_enabled else 0,
            'metadata': self._metadata
        }
    
    def clear_cache(self) -> None:
        """Clear configuration cache."""
        if self.options.cache_enabled:
            self._cache.clear()
            self._cache_timestamps.clear()
            self.logger.debug("Cleared configuration cache")
    
    async def reload(self) -> bool:
        """Reload configuration from all sources.
        
        Returns:
            True if reload was successful, False otherwise
        """
        self.logger.info("Reloading configuration")
        return await self.load()
    
    def __getitem__(self, key: str) -> Any:
        """Get configuration value using bracket notation."""
        value = self.get(key)
        if value is None:
            raise KeyError(f"Configuration key not found: {key}")
        return value
    
    def __setitem__(self, key: str, value: Any) -> None:
        """Set configuration value using bracket notation."""
        self.set(key, value)
    
    def __contains__(self, key: str) -> bool:
        """Check if configuration key exists using 'in' operator."""
        return self.has(key)
    
    def __str__(self) -> str:
        """String representation of configuration."""
        return f"Config(sources={len(self._sources)}, keys={self._count_keys(self._data)}, loaded={self._loaded})"
    
    def __repr__(self) -> str:
        """Detailed string representation of configuration."""
        return (
            f"Config("
            f"sources={len(self._sources)}, "
            f"keys={self._count_keys(self._data)}, "
            f"loaded={self._loaded}, "
            f"watching={self._watching}"
            f")"
        )


# Convenience functions
async def load_config(
    sources: Union[str, List[str]],
    **options
) -> Config:
    """Load configuration from sources.
    
    Args:
        sources: Source URI(s) to load from
        **options: Additional configuration options
        
    Returns:
        Loaded Config instance
    """
    if isinstance(sources, str):
        sources = [sources]
    
    config_options = ConfigOptions(sources=sources, **options)
    config = Config(config_options)
    await config.load()
    return config


async def load_config_file(file_path: Union[str, Path], **options) -> Config:
    """Load configuration from a file.
    
    Args:
        file_path: Path to configuration file
        **options: Additional configuration options
        
    Returns:
        Loaded Config instance
    """
    config = Config(ConfigOptions(**options))
    await config.load_from_file(file_path)
    return config


# Event types for configuration changes
class ConfigEvent:
    """Configuration change event."""
    
    def __init__(self, path: str, value: Any, action: str = "set"):
        self.path = path
        self.value = value
        self.action = action  # set, delete, create
        self.timestamp = datetime.now()


# Configuration event handler type
ConfigEventHandler = Callable[[ConfigEvent], None]