"""JSON encoder implementation for py-micro config."""

from typing import Any, Dict, Optional, Union
import json
from datetime import datetime, date
from decimal import Decimal
from .encoder import Encoder


class JSONEncoder(Encoder):
    """Enhanced JSON configuration encoder with custom serialization support."""
    
    def __init__(
        self,
        indent: Optional[int] = None,
        ensure_ascii: bool = False,
        sort_keys: bool = False,
        separators: Optional[tuple] = None,
        skipkeys: bool = False,
        check_circular: bool = True,
        allow_nan: bool = True,
        custom_serializers: Optional[Dict[type, callable]] = None
    ):
        """Initialize JSON encoder with advanced options."""
        self.indent = indent
        self.ensure_ascii = ensure_ascii
        self.sort_keys = sort_keys
        self.separators = separators or ((',', ':') if indent is None else (',', ': '))
        self.skipkeys = skipkeys
        self.check_circular = check_circular
        self.allow_nan = allow_nan
        
        # Default custom serializers
        self.custom_serializers = {
            datetime: lambda obj: obj.isoformat(),
            date: lambda obj: obj.isoformat(),
            Decimal: lambda obj: float(obj),
            bytes: lambda obj: obj.decode('utf-8', errors='replace'),
            set: lambda obj: list(obj),
            frozenset: lambda obj: list(obj),
        }
        
        # Add user-provided serializers
        if custom_serializers:
            self.custom_serializers.update(custom_serializers)
    
    def _default_serializer(self, obj: Any) -> Any:
        """Default serializer for non-JSON-serializable objects."""
        obj_type = type(obj)
        
        # Check custom serializers
        for serializer_type, serializer_func in self.custom_serializers.items():
            if isinstance(obj, serializer_type):
                return serializer_func(obj)
        
        # Handle common types
        if hasattr(obj, '__dict__'):
            # Handle objects with __dict__
            return obj.__dict__
        elif hasattr(obj, '_asdict'):
            # Handle namedtuples
            return obj._asdict()
        elif hasattr(obj, '__iter__') and not isinstance(obj, (str, bytes)):
            # Handle iterables
            return list(obj)
        
        # Fallback to string representation
        return str(obj)
    
    def encode(self, data: Dict[str, Any]) -> bytes:
        """Encode data to JSON bytes."""
        try:
            json_str = json.dumps(
                data,
                indent=self.indent,
                ensure_ascii=self.ensure_ascii,
                sort_keys=self.sort_keys,
                separators=self.separators,
                skipkeys=self.skipkeys,
                check_circular=self.check_circular,
                allow_nan=self.allow_nan,
                default=self._default_serializer
            )
            return json_str.encode('utf-8')
        except (TypeError, ValueError, OverflowError) as e:
            raise ValueError(f"Failed to encode JSON: {e}")
    
    def decode(self, data: bytes) -> Dict[str, Any]:
        """Decode JSON bytes to data."""
        try:
            json_str = data.decode('utf-8')
            result = json.loads(json_str)
            
            # Ensure we return a dictionary
            if not isinstance(result, dict):
                if isinstance(result, list):
                    # Convert list to dict with numeric keys
                    return {str(i): item for i, item in enumerate(result)}
                elif result is None:
                    return {}
                else:
                    # Wrap scalar values
                    return {'value': result}
            
            return result
        except UnicodeDecodeError as e:
            raise ValueError(f"Failed to decode bytes as UTF-8: {e}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to decode JSON: {e}")
    
    def encode_pretty(self, data: Dict[str, Any]) -> bytes:
        """Encode data to pretty-formatted JSON bytes."""
        original_indent = self.indent
        original_separators = self.separators
        
        try:
            self.indent = 2
            self.separators = (',', ': ')
            return self.encode(data)
        finally:
            self.indent = original_indent
            self.separators = original_separators
    
    def encode_compact(self, data: Dict[str, Any]) -> bytes:
        """Encode data to compact JSON bytes."""
        original_indent = self.indent
        original_separators = self.separators
        
        try:
            self.indent = None
            self.separators = (',', ':')
            return self.encode(data)
        finally:
            self.indent = original_indent
            self.separators = original_separators
    
    def validate(self, data: bytes) -> bool:
        """Validate if data is valid JSON."""
        try:
            self.decode(data)
            return True
        except ValueError:
            return False
    
    def minify(self, data: bytes) -> bytes:
        """Minify JSON data by removing whitespace."""
        try:
            # Decode and re-encode with compact settings
            decoded = self.decode(data)
            return self.encode_compact(decoded)
        except ValueError as e:
            raise ValueError(f"Failed to minify JSON: {e}")
    
    def prettify(self, data: bytes) -> bytes:
        """Prettify JSON data with indentation."""
        try:
            # Decode and re-encode with pretty settings
            decoded = self.decode(data)
            return self.encode_pretty(decoded)
        except ValueError as e:
            raise ValueError(f"Failed to prettify JSON: {e}")
    
    def merge(self, *data_list: bytes) -> bytes:
        """Merge multiple JSON objects."""
        try:
            merged = {}
            for data in data_list:
                decoded = self.decode(data)
                merged.update(decoded)
            return self.encode(merged)
        except ValueError as e:
            raise ValueError(f"Failed to merge JSON: {e}")
    
    def extract_keys(self, data: bytes, keys: list[str]) -> bytes:
        """Extract specific keys from JSON object."""
        try:
            decoded = self.decode(data)
            extracted = {key: decoded[key] for key in keys if key in decoded}
            return self.encode(extracted)
        except ValueError as e:
            raise ValueError(f"Failed to extract keys from JSON: {e}")
    
    def filter_keys(self, data: bytes, exclude_keys: list[str]) -> bytes:
        """Filter out specific keys from JSON object."""
        try:
            decoded = self.decode(data)
            filtered = {key: value for key, value in decoded.items() if key not in exclude_keys}
            return self.encode(filtered)
        except ValueError as e:
            raise ValueError(f"Failed to filter keys from JSON: {e}")
    
    def add_custom_serializer(self, obj_type: type, serializer: callable) -> None:
        """Add a custom serializer for a specific type."""
        self.custom_serializers[obj_type] = serializer
    
    def remove_custom_serializer(self, obj_type: type) -> None:
        """Remove a custom serializer for a specific type."""
        self.custom_serializers.pop(obj_type, None)
    
    def string(self) -> str:
        """String representation of encoder."""
        return (
            f"JSONEncoder("
            f"indent={self.indent}, "
            f"ensure_ascii={self.ensure_ascii}, "
            f"sort_keys={self.sort_keys}, "
            f"separators={self.separators}, "
            f"custom_serializers={len(self.custom_serializers)}"
            f")"
        )
    
    def __repr__(self) -> str:
        """Representation of encoder."""
        return self.string()