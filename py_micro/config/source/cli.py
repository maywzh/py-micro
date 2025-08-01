"""Command line argument configuration source for py-micro config."""

from typing import Any, Dict, Optional, List, Union
from datetime import datetime
import sys
import argparse
import json
import hashlib
import asyncio
from .source import Source, ChangeSet, BaseWatcher


class CLIWatcher(BaseWatcher):
    """CLI argument watcher implementation."""
    
    def __init__(self, source: 'CLISource', poll_interval: float = 10.0):
        """Initialize CLI watcher."""
        super().__init__(source, poll_interval)
        self._cli_source = source
        self._last_args_snapshot: List[str] = []
    
    async def _watch_loop(self) -> None:
        """Watch loop for CLI arguments (mainly for testing)."""
        try:
            while self._running:
                try:
                    # Get current CLI arguments
                    current_args = sys.argv.copy()
                    
                    # Check if arguments have changed
                    if current_args != self._last_args_snapshot:
                        self._last_args_snapshot = current_args.copy()
                        changeset = await self._cli_source.read()
                        
                        # Only notify if checksum actually changed
                        if self._last_checksum != changeset.checksum:
                            self._last_checksum = changeset.checksum
                            await self._queue.put(changeset)
                    
                    await asyncio.sleep(self.poll_interval)
                except Exception as e:
                    print(f"Error in CLI watch loop: {e}")
                    await asyncio.sleep(self.poll_interval)
        except asyncio.CancelledError:
            pass
    
    def string(self) -> str:
        """String representation of CLI watcher."""
        return f"CLIWatcher(source={self._cli_source.name}, poll_interval={self.poll_interval})"


class CLISource(Source):
    """Command line argument configuration source."""
    
    def __init__(
        self,
        args: Optional[List[str]] = None,
        name: str = 'cli',
        prefix: str = '--config-',
        strip_prefix: bool = True,
        case_sensitive: bool = False,
        type_conversion: bool = True,
        parser: Optional[argparse.ArgumentParser] = None,
        config_args: Optional[Dict[str, Any]] = None
    ):
        """Initialize CLI source.
        
        Args:
            args: Command line arguments (defaults to sys.argv)
            name: Source name
            prefix: Prefix for configuration arguments
            strip_prefix: Whether to strip prefix from keys
            case_sensitive: Whether to preserve case in keys
            type_conversion: Whether to convert string values to appropriate types
            parser: Custom argument parser
            config_args: Pre-parsed configuration arguments
        """
        self.args = args if args is not None else sys.argv[1:]
        self.name = name
        self.prefix = prefix
        self.strip_prefix = strip_prefix
        self.case_sensitive = case_sensitive
        self.type_conversion = type_conversion
        self.parser = parser
        self.config_args = config_args or {}
        
        self._watchers: List[CLIWatcher] = []
        self._parsed_args: Optional[argparse.Namespace] = None
    
    def _create_parser(self) -> argparse.ArgumentParser:
        """Create argument parser if not provided."""
        if self.parser:
            return self.parser
        
        parser = argparse.ArgumentParser(
            description='Configuration arguments',
            add_help=False  # Don't interfere with main app help
        )
        
        # Add common configuration arguments
        parser.add_argument(
            f'{self.prefix}file',
            type=str,
            help='Configuration file path'
        )
        parser.add_argument(
            f'{self.prefix}format',
            type=str,
            choices=['json', 'yaml', 'toml', 'ini'],
            help='Configuration format'
        )
        parser.add_argument(
            f'{self.prefix}env-prefix',
            type=str,
            help='Environment variable prefix'
        )
        parser.add_argument(
            f'{self.prefix}debug',
            action='store_true',
            help='Enable debug mode'
        )
        parser.add_argument(
            f'{self.prefix}verbose',
            action='store_true',
            help='Enable verbose logging'
        )
        
        return parser
    
    def _parse_args(self) -> argparse.Namespace:
        """Parse command line arguments."""
        if self._parsed_args is not None:
            return self._parsed_args
        
        parser = self._create_parser()
        
        try:
            # Parse known args to avoid conflicts with main app
            self._parsed_args, _ = parser.parse_known_args(self.args)
        except SystemExit:
            # Handle parser errors gracefully
            self._parsed_args = argparse.Namespace()
        
        return self._parsed_args
    
    def _extract_config_args(self) -> Dict[str, Any]:
        """Extract configuration arguments from command line."""
        config_data = {}
        
        # Use pre-parsed config args if available
        if self.config_args:
            config_data.update(self.config_args)
        
        # Parse arguments
        parsed_args = self._parse_args()
        
        # Extract configuration arguments
        for key, value in vars(parsed_args).items():
            if value is None:
                continue
            
            # Process key
            processed_key = self._process_key(key)
            if processed_key:
                processed_value = self._convert_value(value)
                config_data[processed_key] = processed_value
        
        # Also parse custom key-value pairs
        custom_args = self._parse_custom_args()
        config_data.update(custom_args)
        
        return config_data
    
    def _parse_custom_args(self) -> Dict[str, Any]:
        """Parse custom key-value arguments."""
        config_data = {}
        
        i = 0
        while i < len(self.args):
            arg = self.args[i]
            
            # Look for configuration arguments
            if arg.startswith(self.prefix):
                key = arg[len(self.prefix):]
                
                # Check if next argument is the value
                if i + 1 < len(self.args) and not self.args[i + 1].startswith('-'):
                    value = self.args[i + 1]
                    i += 1  # Skip the value argument
                else:
                    # Boolean flag
                    value = True
                
                # Process key and value
                processed_key = self._process_key(key)
                if processed_key:
                    processed_value = self._convert_value(value)
                    config_data[processed_key] = processed_value
            
            # Look for key=value format
            elif '=' in arg and arg.startswith(self.prefix):
                key_value = arg[len(self.prefix):]
                if '=' in key_value:
                    key, value = key_value.split('=', 1)
                    processed_key = self._process_key(key)
                    if processed_key:
                        processed_value = self._convert_value(value)
                        config_data[processed_key] = processed_value
            
            i += 1
        
        return config_data
    
    def _process_key(self, key: str) -> Optional[str]:
        """Process argument key."""
        if not key:
            return None
        
        # Strip prefix if requested
        if self.strip_prefix and key.startswith(self.prefix.lstrip('-')):
            key = key[len(self.prefix.lstrip('-')):]
        
        # Convert case if not case sensitive
        if not self.case_sensitive:
            key = key.lower()
        
        # Convert hyphens to underscores
        key = key.replace('-', '_')
        
        return key if key else None
    
    def _convert_value(self, value: Any) -> Any:
        """Convert string value to appropriate type."""
        if not self.type_conversion or not isinstance(value, str):
            return value
        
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
            # Split key by dots or underscores
            if '.' in key:
                parts = key.split('.')
            elif '__' in key:
                parts = key.split('__')
            else:
                parts = [key]
            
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
        """Read command line arguments."""
        # Extract configuration arguments
        config_args = self._extract_config_args()
        
        # Build nested structure
        nested_data = self._build_nested_dict(config_args)
        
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
                'arg_count': len(self.args),
                'config_count': len(config_args),
                'type_conversion': self.type_conversion,
                'case_sensitive': self.case_sensitive,
                'type': 'cli'
            }
        )
    
    async def watch(self) -> CLIWatcher:
        """Create a new watcher for CLI arguments."""
        watcher = CLIWatcher(self)
        self._watchers.append(watcher)
        return watcher
    
    async def write(self, changeset: ChangeSet) -> None:
        """CLI source doesn't support write operations."""
        raise NotImplementedError("CLI source is read-only")
    
    async def close(self) -> None:
        """Close the CLI source."""
        # Stop all watchers
        for watcher in self._watchers:
            await watcher.stop()
        self._watchers.clear()
    
    def supports_write(self) -> bool:
        """CLI source doesn't support write operations."""
        return False
    
    def supports_watch(self) -> bool:
        """CLI source supports watch operations."""
        return True
    
    # Utility methods
    def get_arg(self, key: str, default: Any = None) -> Any:
        """Get a specific argument value."""
        config_args = self._extract_config_args()
        processed_key = self._process_key(key)
        return config_args.get(processed_key, default)
    
    def has_arg(self, key: str) -> bool:
        """Check if argument exists."""
        config_args = self._extract_config_args()
        processed_key = self._process_key(key)
        return processed_key in config_args
    
    def list_args(self) -> List[str]:
        """List all configuration argument keys."""
        config_args = self._extract_config_args()
        return list(config_args.keys())
    
    def count_args(self) -> int:
        """Count configuration arguments."""
        config_args = self._extract_config_args()
        return len(config_args)
    
    def get_raw_args(self) -> List[str]:
        """Get raw command line arguments."""
        return self.args.copy()
    
    def string(self) -> str:
        """String representation of CLI source."""
        return (
            f"CLISource("
            f"name={self.name}, "
            f"prefix={self.prefix}, "
            f"args={self.count_args()}, "
            f"type_conversion={self.type_conversion}"
            f")"
        )
    
    def __repr__(self) -> str:
        """Representation of CLI source."""
        return self.string()


class FlagSource(CLISource):
    """Simple flag-based CLI source."""
    
    def __init__(self, flags: Dict[str, Any], name: str = 'flags'):
        """Initialize flag source.
        
        Args:
            flags: Dictionary of flag names to values
            name: Source name
        """
        super().__init__(
            args=[],
            name=name,
            prefix='',
            strip_prefix=False,
            case_sensitive=False,
            type_conversion=False,
            config_args=flags
        )


class ArgumentSource(CLISource):
    """Argument parser-based CLI source."""
    
    def __init__(
        self,
        parser: argparse.ArgumentParser,
        args: Optional[List[str]] = None,
        name: str = 'arguments'
    ):
        """Initialize argument source.
        
        Args:
            parser: Configured argument parser
            args: Command line arguments (defaults to sys.argv)
            name: Source name
        """
        super().__init__(
            args=args,
            name=name,
            prefix='',
            strip_prefix=False,
            case_sensitive=True,
            type_conversion=False,
            parser=parser
        )