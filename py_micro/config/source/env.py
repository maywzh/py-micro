"""Environment variable configuration source for py-micro config."""

from typing import Any, Dict, Optional, List, Set
from datetime import datetime
import os
import json
import hashlib
import asyncio
from .source import Source, ChangeSet, BaseWatcher


class EnvWatcher(BaseWatcher):
    """Environment variable watcher implementation."""
    
    def __init__(self, source: 'EnvSource', poll_interval: float = 5.0):
        """Initialize environment watcher."""
        super().__init__(source, poll_interval)
        self._env_source = source
        self._last_env_snapshot: Dict[str, str] = {}
    
    async def _watch_loop(self) -> None:
        """Watch loop for environment variables."""
        try:
            while self._running:
                try:
                    # Get current environment snapshot
                    current_env = self._env_source._get_env_snapshot()
                    
                    # Check if environment has changed
                    if current_env != self._last_env_snapshot:
                        self._last_env_snapshot = current_env.copy()
                        changeset = await self._env_source.read()
                        
                        # Only notify if checksum actually changed
                        if self._last_checksum != changeset.checksum:
                            self._last_checksum = changeset.checksum
                            await self._queue.put(changeset)
                    
                    await asyncio.sleep(self.poll_interval)
                except Exception as e:
                    print(f"Error in env watch loop: {e}")
                    await asyncio.sleep(self.poll_interval)
        except asyncio.CancelledError:
            pass
    
    def string(self) -> str:
        """String representation of env watcher."""
        return f"EnvWatcher(source={self._env_source.name}, poll_interval={self.poll_interval})"


class EnvSource(Source):
    """Environment variable configuration source."""
    
    def __init__(
        self,
        prefix: str = '',
        name: str = 'env',
        strip_prefix: bool = True,
        case_sensitive: bool = True,
        separator: str = '_',
        nested_separator: str = '__',
        type_conversion: bool = True,
        whitelist: Optional[List[str]] = None,
        blacklist: Optional[List[str]] = None
    ):
        """Initialize environment source.
        
        Args:
            prefix: Environment variable prefix to filter by
            name: Source name
            strip_prefix: Whether to strip prefix from keys
            case_sensitive: Whether to preserve case in keys
            separator: Separator for nested keys
            nested_separator: Separator for deeply nested keys
            type_conversion: Whether to convert string values to appropriate types
            whitelist: List of allowed environment variable names
            blacklist: List of forbidden environment variable names
        """
        self.prefix = prefix.upper() if prefix else ''
        self.name = name
        self.strip_prefix = strip_prefix
        self.case_sensitive = case_sensitive
        self.separator = separator
        self.nested_separator = nested_separator
        self.type_conversion = type_conversion
        self.whitelist = set(whitelist) if whitelist else None
        self.blacklist = set(blacklist) if blacklist else set()
        
        self._watchers: List[EnvWatcher] = []
    
    def _get_env_snapshot(self) -> Dict[str, str]:
        """Get current environment variables snapshot."""
        env_vars = {}
        
        for key, value in os.environ.items():
            # Apply prefix filter
            if self.prefix and not key.startswith(self.prefix):
                continue
            
            # Apply whitelist/blacklist
            if self.whitelist and key not in self.whitelist:
                continue
            if key in self.blacklist:
                continue
            
            env_vars[key] = value
        
        return env_vars
    
    def _process_key(self, key: str) -> str:
        """Process environment variable key."""
        # Strip prefix if requested
        if self.strip_prefix and self.prefix and key.startswith(self.prefix):
            key = key[len(self.prefix):]
            # Remove leading separator
            if key.startswith(self.separator):
                key = key[len(self.separator):]
        
        # Convert case if not case sensitive
        if not self.case_sensitive:
            key = key.lower()
        
        return key
    
    def _convert_value(self, value: str) -> Any:
        """Convert string value to appropriate type."""
        if not self.type_conversion:
            return value
        
        # Try to convert to appropriate type
        value = value.strip()
        
        # Boolean values
        if value.lower() in ('true', 'yes', '1', 'on', 'enabled'):
            return True
        elif value.lower() in ('false', 'no', '0', 'off', 'disabled'):
            return False
        
        # Numeric values
        try:
            # Try integer first
            if '.' not in value and 'e' not in value.lower():
                return int(value)
            else:
                return float(value)
        except ValueError:
            pass
        
        # JSON values (lists, dicts)
        if value.startswith(('{', '[')) and value.endswith(('}', ']')):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                pass
        
        # Comma-separated lists
        if ',' in value:
            items = [item.strip() for item in value.split(',')]
            # Try to convert each item
            converted_items = []
            for item in items:
                converted_items.append(self._convert_value(item))
            return converted_items
        
        # Return as string
        return value
    
    def _build_nested_dict(self, flat_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Build nested dictionary from flat keys."""
        result = {}
        
        for key, value in flat_dict.items():
            # Split key by nested separator first, then by regular separator
            if self.nested_separator in key:
                parts = key.split(self.nested_separator)
            else:
                parts = key.split(self.separator)
            
            # Build nested structure
            current = result
            for part in parts[:-1]:
                if part not in current:
                    current[part] = {}
                elif not isinstance(current[part], dict):
                    # Convert to dict if it's not already
                    current[part] = {'_value': current[part]}
                current = current[part]
            
            # Set final value
            final_key = parts[-1]
            if final_key in current and isinstance(current[final_key], dict):
                current[final_key]['_value'] = value
            else:
                current[final_key] = value
        
        return result
    
    async def read(self) -> ChangeSet:
        """Read environment variables."""
        # Get environment snapshot
        env_vars = self._get_env_snapshot()
        
        # Process environment variables
        processed_vars = {}
        for key, value in env_vars.items():
            processed_key = self._process_key(key)
            processed_value = self._convert_value(value)
            processed_vars[processed_key] = processed_value
        
        # Build nested structure
        nested_data = self._build_nested_dict(processed_vars)
        
        # Convert to JSON
        json_data = json.dumps(nested_data, ensure_ascii=False, sort_keys=True)
        data_bytes = json_data.encode('utf-8')
        
        # Calculate checksum
        checksum = hashlib.md5(data_bytes).hexdigest()
        
        return ChangeSet(
            data=data_bytes,
            checksum=checksum,
            format='json',
            source=self.name,
            timestamp=datetime.now(),
            metadata={
                'prefix': self.prefix,
                'var_count': len(env_vars),
                'processed_count': len(processed_vars),
                'type_conversion': self.type_conversion,
                'case_sensitive': self.case_sensitive,
                'type': 'env'
            }
        )
    
    async def watch(self) -> EnvWatcher:
        """Create a new watcher for environment variables."""
        watcher = EnvWatcher(self)
        self._watchers.append(watcher)
        return watcher
    
    async def write(self, changeset: ChangeSet) -> None:
        """Write configuration to environment variables."""
        try:
            # Parse JSON data
            data = json.loads(changeset.data.decode('utf-8'))
            
            # Flatten nested structure
            flat_vars = self._flatten_dict(data)
            
            # Set environment variables
            for key, value in flat_vars.items():
                # Add prefix if configured
                if self.prefix:
                    env_key = f"{self.prefix}{self.separator}{key}"
                else:
                    env_key = key
                
                # Convert value to string
                if isinstance(value, (dict, list)):
                    env_value = json.dumps(value, ensure_ascii=False)
                elif isinstance(value, bool):
                    env_value = 'true' if value else 'false'
                else:
                    env_value = str(value)
                
                # Set environment variable
                os.environ[env_key] = env_value
        
        except Exception as e:
            raise ValueError(f"Failed to write environment variables: {e}")
    
    def _flatten_dict(self, data: Dict[str, Any], prefix: str = '') -> Dict[str, Any]:
        """Flatten nested dictionary."""
        result = {}
        
        for key, value in data.items():
            # Build full key
            if prefix:
                full_key = f"{prefix}{self.separator}{key}"
            else:
                full_key = key
            
            if isinstance(value, dict):
                # Handle special _value key
                if '_value' in value:
                    result[full_key] = value['_value']
                    # Process other keys
                    for sub_key, sub_value in value.items():
                        if sub_key != '_value':
                            sub_result = self._flatten_dict({sub_key: sub_value}, full_key)
                            result.update(sub_result)
                else:
                    # Recursively flatten
                    sub_result = self._flatten_dict(value, full_key)
                    result.update(sub_result)
            else:
                result[full_key] = value
        
        return result
    
    async def close(self) -> None:
        """Close the environment source."""
        # Stop all watchers
        for watcher in self._watchers:
            await watcher.stop()
        self._watchers.clear()
    
    def supports_write(self) -> bool:
        """Environment source supports write operations."""
        return True
    
    def supports_watch(self) -> bool:
        """Environment source supports watch operations."""
        return True
    
    # Utility methods
    def get_env_var(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Get a specific environment variable."""
        if self.prefix:
            full_key = f"{self.prefix}{self.separator}{key}"
        else:
            full_key = key
        
        return os.environ.get(full_key, default)
    
    def set_env_var(self, key: str, value: str) -> None:
        """Set a specific environment variable."""
        if self.prefix:
            full_key = f"{self.prefix}{self.separator}{key}"
        else:
            full_key = key
        
        os.environ[full_key] = value
    
    def delete_env_var(self, key: str) -> bool:
        """Delete a specific environment variable."""
        if self.prefix:
            full_key = f"{self.prefix}{self.separator}{key}"
        else:
            full_key = key
        
        if full_key in os.environ:
            del os.environ[full_key]
            return True
        return False
    
    def list_env_vars(self) -> List[str]:
        """List all matching environment variables."""
        env_vars = self._get_env_snapshot()
        return list(env_vars.keys())
    
    def count_env_vars(self) -> int:
        """Count matching environment variables."""
        return len(self._get_env_snapshot())
    
    def string(self) -> str:
        """String representation of environment source."""
        return (
            f"EnvSource("
            f"name={self.name}, "
            f"prefix={self.prefix}, "
            f"vars={self.count_env_vars()}, "
            f"type_conversion={self.type_conversion}"
            f")"
        )
    
    def __repr__(self) -> str:
        """Representation of environment source."""
        return self.string()


class SystemEnvSource(EnvSource):
    """System environment source with common system variables."""
    
    def __init__(self, name: str = 'system_env'):
        """Initialize system environment source."""
        # Common system environment variables
        system_vars = [
            'PATH', 'HOME', 'USER', 'SHELL', 'TERM', 'LANG', 'LC_ALL',
            'PWD', 'OLDPWD', 'TMPDIR', 'EDITOR', 'PAGER', 'HOSTNAME',
            'PYTHONPATH', 'VIRTUAL_ENV', 'CONDA_DEFAULT_ENV'
        ]
        
        super().__init__(
            prefix='',
            name=name,
            strip_prefix=False,
            case_sensitive=True,
            type_conversion=False,  # Keep system vars as strings
            whitelist=system_vars
        )


class AppEnvSource(EnvSource):
    """Application-specific environment source."""
    
    def __init__(self, app_name: str, name: Optional[str] = None):
        """Initialize application environment source."""
        prefix = app_name.upper()
        if name is None:
            name = f"{app_name.lower()}_env"
        
        super().__init__(
            prefix=prefix,
            name=name,
            strip_prefix=True,
            case_sensitive=False,
            type_conversion=True
        )