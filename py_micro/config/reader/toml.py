"""TOML configuration reader for py-micro config."""

from typing import Any, Dict, List, Optional, Union
from datetime import datetime, date, time
from decimal import Decimal
from .reader import BaseReader, ReadResult

import tomllib  # Python 3.11+
import toml  # Alternative TOML library


class TOMLReader(BaseReader):
    """TOML configuration reader."""
    
    def __init__(
        self,
        strict: bool = True,
        encoding: str = 'utf-8',
        backend: str = 'auto',  # 'auto', 'tomllib', 'toml'
        preserve_comments: bool = False,
        allow_unicode_keys: bool = True,
        datetime_format: str = 'iso'
    ):
        """Initialize TOML reader.
        
        Args:
            strict: Whether to use strict parsing
            encoding: Text encoding for data
            backend: TOML parsing backend ('auto', 'tomllib', 'toml')
            preserve_comments: Whether to preserve comments (if supported)
            allow_unicode_keys: Whether to allow Unicode in keys
            datetime_format: Format for datetime parsing ('iso', 'rfc3339')
        """
        super().__init__('toml', strict, encoding)
        self.backend = backend.lower()
        self.preserve_comments = preserve_comments
        self.allow_unicode_keys = allow_unicode_keys
        self.datetime_format = datetime_format.lower()
        
        # Determine which backend to use
        self._setup_backend()
    
    def _setup_backend(self) -> None:
        """Set up TOML parsing backend."""
        if self.backend == 'auto':
            # Prefer tomllib (built-in Python 3.11+), then toml
            if tomllib is not None:
                self.backend = 'tomllib'
                self.parser = tomllib
            elif toml is not None:
                self.backend = 'toml'
                self.parser = toml
            else:
                raise ImportError(
                    "No TOML library available. Install with: pip install tomli (Python <3.11) or pip install toml"
                )
        elif self.backend == 'tomllib':
            if tomllib is None:
                raise ImportError("tomllib/tomli not available. Install with: pip install tomli")
            self.parser = tomllib
        elif self.backend == 'toml':
            if toml is None:
                raise ImportError("toml library not available. Install with: pip install toml")
            self.parser = toml
        else:
            raise ValueError(f"Unknown TOML backend: {self.backend}")
    
    def _parse_toml(self, text: str) -> Dict[str, Any]:
        """Parse TOML text using the configured backend."""
        try:
            if self.backend == 'tomllib':
                # tomllib only accepts bytes
                return self.parser.loads(text)
            elif self.backend == 'toml':
                # toml library accepts string
                return self.parser.loads(text)
            else:
                raise ValueError(f"Unsupported backend: {self.backend}")
        
        except Exception as e:
            # Provide more detailed error information
            error_msg = str(e)
            if 'line' in error_msg.lower():
                raise ValueError(f"TOML parsing error: {error_msg}")
            else:
                raise ValueError(f"TOML parsing error: {error_msg}")
    
    def _process_values(self, data: Any) -> Any:
        """Process parsed values for better type handling."""
        if isinstance(data, dict):
            return {key: self._process_values(value) for key, value in data.items()}
        elif isinstance(data, list):
            return [self._process_values(item) for item in data]
        elif isinstance(data, datetime):
            # Handle datetime objects
            if self.datetime_format == 'iso':
                return data.isoformat()
            else:
                return data
        elif isinstance(data, (date, time)):
            # Handle date and time objects
            return data.isoformat()
        else:
            return data
    
    def _validate_keys(self, data: Dict[str, Any]) -> List[str]:
        """Validate keys in TOML data."""
        warnings = []
        
        def check_keys(obj: Any, path: str = '') -> None:
            if isinstance(obj, dict):
                for key, value in obj.items():
                    current_path = f"{path}.{key}" if path else key
                    
                    # Check Unicode keys if not allowed
                    if not self.allow_unicode_keys:
                        try:
                            key.encode('ascii')
                        except UnicodeEncodeError:
                            warnings.append(f"Unicode key found at {current_path}")
                    
                    # Check for reserved keys or patterns
                    if key.startswith('_') and key.endswith('_'):
                        warnings.append(f"Reserved key pattern at {current_path}")
                    
                    # Recursively check nested objects
                    check_keys(value, current_path)
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    check_keys(item, f"{path}[{i}]")
        
        check_keys(data)
        return warnings
    
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read TOML configuration data."""
        errors = []
        warnings = []
        metadata = {
            'size': len(data),
            'backend': self.backend,
            'preserve_comments': self.preserve_comments,
            'allow_unicode_keys': self.allow_unicode_keys,
            'datetime_format': self.datetime_format,
            'type': 'toml'
        }
        
        try:
            # Decode bytes to string
            text = self._decode_data(data)
            metadata['text_length'] = len(text)
            
            # Parse TOML
            parsed_data = self._parse_toml(text)
            
            # Process values for better type handling
            if not self.strict:
                parsed_data = self._process_values(parsed_data)
            
            # Validate keys
            key_warnings = self._validate_keys(parsed_data)
            warnings.extend(key_warnings)
            
            # Add parsing metadata
            metadata.update({
                'key_count': len(parsed_data),
                'nested_levels': self._count_nested_levels(parsed_data),
                'total_values': self._count_total_values(parsed_data),
                'table_count': self._count_tables(parsed_data)
            })
            
            return self._create_result(
                data=parsed_data,
                source=source,
                errors=errors,
                warnings=warnings,
                metadata=metadata
            )
        
        except Exception as e:
            return self._handle_error(e, source)
    
    def _count_nested_levels(self, data: Any, current_level: int = 0) -> int:
        """Count maximum nested levels in data structure."""
        if isinstance(data, dict):
            if not data:
                return current_level
            return max(
                self._count_nested_levels(value, current_level + 1)
                for value in data.values()
            )
        elif isinstance(data, list):
            if not data:
                return current_level
            return max(
                self._count_nested_levels(item, current_level + 1)
                for item in data
            )
        else:
            return current_level
    
    def _count_total_values(self, data: Any) -> int:
        """Count total number of values in data structure."""
        if isinstance(data, dict):
            return sum(self._count_total_values(value) for value in data.values())
        elif isinstance(data, list):
            return sum(self._count_total_values(item) for item in data)
        else:
            return 1
    
    def _count_tables(self, data: Dict[str, Any]) -> int:
        """Count number of TOML tables (sections)."""
        count = 0
        
        def count_nested_tables(obj: Any) -> int:
            nonlocal count
            if isinstance(obj, dict):
                count += 1
                for value in obj.values():
                    count_nested_tables(value)
            elif isinstance(obj, list):
                for item in obj:
                    count_nested_tables(item)
            return count
        
        return count_nested_tables(data)
    
    def validate(self, data: bytes) -> bool:
        """Validate TOML data format."""
        try:
            text = self._decode_data(data)
            self._parse_toml(text)
            return True
        except Exception:
            return False
    
    def supports_format(self, format: str) -> bool:
        """Check if reader supports the given format."""
        return format.lower() == 'toml'
    
    def string(self) -> str:
        """String representation of TOML reader."""
        features = []
        if self.preserve_comments:
            features.append('comments')
        if self.allow_unicode_keys:
            features.append('unicode_keys')
        if self.datetime_format != 'iso':
            features.append(f'dt_fmt={self.datetime_format}')
        
        feature_str = f" ({', '.join(features)})" if features else ""
        return f"TOMLReader(backend={self.backend}{feature_str})"


class TOMLTableReader(BaseReader):
    """TOML table reader for reading specific tables from TOML files."""
    
    def __init__(
        self,
        table_path: str,
        strict: bool = True,
        encoding: str = 'utf-8',
        backend: str = 'auto',
        create_if_missing: bool = False
    ):
        """Initialize TOML table reader.
        
        Args:
            table_path: Dot-separated path to the table (e.g., 'database.connection')
            strict: Whether to use strict parsing
            encoding: Text encoding for data
            backend: TOML parsing backend
            create_if_missing: Whether to create empty table if missing
        """
        super().__init__('toml', strict, encoding)
        self.table_path = table_path
        self.table_keys = table_path.split('.') if table_path else []
        self.create_if_missing = create_if_missing
        self.backend = backend.lower()
        
        # Set up backend
        self._setup_backend()
    
    def _setup_backend(self) -> None:
        """Set up TOML parsing backend."""
        if self.backend == 'auto':
            if tomllib is not None:
                self.backend = 'tomllib'
                self.parser = tomllib
            elif toml is not None:
                self.backend = 'toml'
                self.parser = toml
            else:
                raise ImportError("No TOML library available")
        elif self.backend == 'tomllib':
            if tomllib is None:
                raise ImportError("tomllib/tomli not available")
            self.parser = tomllib
        elif self.backend == 'toml':
            if toml is None:
                raise ImportError("toml library not available")
            self.parser = toml
        else:
            raise ValueError(f"Unknown TOML backend: {self.backend}")
    
    def _extract_table(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract specific table from TOML data."""
        current = data
        
        for key in self.table_keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                if self.create_if_missing:
                    return {}
                else:
                    raise KeyError(f"Table path '{self.table_path}' not found")
        
        if not isinstance(current, dict):
            if self.strict:
                raise ValueError(f"Path '{self.table_path}' does not point to a table")
            else:
                return {'value': current}
        
        return current
    
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read specific TOML table."""
        errors = []
        warnings = []
        metadata = {
            'size': len(data),
            'backend': self.backend,
            'table_path': self.table_path,
            'create_if_missing': self.create_if_missing,
            'type': 'toml_table'
        }
        
        try:
            # Decode bytes to string
            text = self._decode_data(data)
            metadata['text_length'] = len(text)
            
            # Parse TOML
            if self.backend == 'tomllib':
                full_data = self.parser.loads(text)
            else:
                full_data = self.parser.loads(text)
            
            # Extract specific table
            table_data = self._extract_table(full_data)
            
            # Add parsing metadata
            metadata.update({
                'key_count': len(table_data),
                'nested_levels': self._count_nested_levels(table_data),
                'total_values': self._count_total_values(table_data)
            })
            
            return self._create_result(
                data=table_data,
                source=source,
                errors=errors,
                warnings=warnings,
                metadata=metadata
            )
        
        except Exception as e:
            return self._handle_error(e, source)
    
    def _count_nested_levels(self, data: Any, current_level: int = 0) -> int:
        """Count maximum nested levels in data structure."""
        if isinstance(data, dict):
            if not data:
                return current_level
            return max(
                self._count_nested_levels(value, current_level + 1)
                for value in data.values()
            )
        elif isinstance(data, list):
            if not data:
                return current_level
            return max(
                self._count_nested_levels(item, current_level + 1)
                for item in data
            )
        else:
            return current_level
    
    def _count_total_values(self, data: Any) -> int:
        """Count total number of values in data structure."""
        if isinstance(data, dict):
            return sum(self._count_total_values(value) for value in data.values())
        elif isinstance(data, list):
            return sum(self._count_total_values(item) for item in data)
        else:
            return 1
    
    def string(self) -> str:
        """String representation of TOML table reader."""
        return f"TOMLTableReader(table='{self.table_path}', backend={self.backend})"