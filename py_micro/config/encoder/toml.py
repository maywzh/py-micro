"""TOML encoder implementation for py-micro config."""

from typing import Any, Dict, Optional, Union, List
from datetime import datetime, date, time
from decimal import Decimal
from .encoder import Encoder

import tomli
import tomli_w
import toml as pytoml


class TOMLEncoder(Encoder):
    """Enhanced TOML configuration encoder with custom serialization support."""
    
    def __init__(
        self,
        multiline_strings: bool = False,
        preserve_inline_tables: bool = True,
        sort_keys: bool = False,
        encoder_backend: str = 'auto',  # 'auto', 'tomli_w', 'pytoml'
        custom_serializers: Optional[Dict[type, callable]] = None
    ):
        """Initialize TOML encoder with advanced options."""
        self.multiline_strings = multiline_strings
        self.preserve_inline_tables = preserve_inline_tables
        self.sort_keys = sort_keys
        self.encoder_backend = encoder_backend
        
        # Determine which backend to use
        self._setup_backend()
        
        # Default custom serializers
        self.custom_serializers = {
            datetime: self._serialize_datetime,
            date: self._serialize_date,
            time: self._serialize_time,
            Decimal: self._serialize_decimal,
            bytes: self._serialize_bytes,
            set: self._serialize_set,
            frozenset: self._serialize_frozenset,
            tuple: self._serialize_tuple,
        }
        
        # Add user-provided serializers
        if custom_serializers:
            self.custom_serializers.update(custom_serializers)
    
    def _setup_backend(self):
        """Setup the TOML backend based on availability and preference."""
        if self.encoder_backend == 'auto':
            if tomli and tomli_w:
                self.backend = 'tomli_w'
                self._encode_func = tomli_w.dumps
                self._decode_func = tomli.loads
            elif pytoml:
                self.backend = 'pytoml'
                self._encode_func = pytoml.dumps
                self._decode_func = pytoml.loads
            else:
                raise ImportError(
                    "No TOML library found. Install with: "
                    "pip install tomli tomli-w or pip install toml"
                )
        elif self.encoder_backend == 'tomli_w':
            if not (tomli and tomli_w):
                raise ImportError("tomli and tomli-w are required. Install with: pip install tomli tomli-w")
            self.backend = 'tomli_w'
            self._encode_func = tomli_w.dumps
            self._decode_func = tomli.loads
        elif self.encoder_backend == 'pytoml':
            if not pytoml:
                raise ImportError("pytoml is required. Install with: pip install toml")
            self.backend = 'pytoml'
            self._encode_func = pytoml.dumps
            self._decode_func = pytoml.loads
        else:
            raise ValueError(f"Unknown encoder backend: {self.encoder_backend}")
    
    def _serialize_datetime(self, obj: datetime) -> str:
        """Serialize datetime objects to TOML format."""
        return obj.isoformat()
    
    def _serialize_date(self, obj: date) -> str:
        """Serialize date objects to TOML format."""
        return obj.isoformat()
    
    def _serialize_time(self, obj: time) -> str:
        """Serialize time objects to TOML format."""
        return obj.isoformat()
    
    def _serialize_decimal(self, obj: Decimal) -> float:
        """Serialize Decimal objects to float."""
        return float(obj)
    
    def _serialize_bytes(self, obj: bytes) -> str:
        """Serialize bytes objects to string."""
        try:
            return obj.decode('utf-8')
        except UnicodeDecodeError:
            # Use base64 encoding for binary data
            import base64
            return base64.b64encode(obj).decode('ascii')
    
    def _serialize_set(self, obj: set) -> List[Any]:
        """Serialize set objects to list."""
        return list(obj)
    
    def _serialize_frozenset(self, obj: frozenset) -> List[Any]:
        """Serialize frozenset objects to list."""
        return list(obj)
    
    def _serialize_tuple(self, obj: tuple) -> List[Any]:
        """Serialize tuple objects to list."""
        return list(obj)
    
    def _preprocess_data(self, data: Any) -> Any:
        """Preprocess data to handle custom types."""
        if isinstance(data, dict):
            return {key: self._preprocess_data(value) for key, value in data.items()}
        elif isinstance(data, (list, tuple)):
            return [self._preprocess_data(item) for item in data]
        else:
            # Check if we have a custom serializer for this type
            for obj_type, serializer in self.custom_serializers.items():
                if isinstance(data, obj_type):
                    return self._preprocess_data(serializer(data))
            
            # Handle objects with __dict__
            if hasattr(data, '__dict__') and not isinstance(data, (str, bytes, int, float, bool)):
                return self._preprocess_data(data.__dict__)
            
            # Handle namedtuples
            if hasattr(data, '_asdict'):
                return self._preprocess_data(data._asdict())
            
            return data
    
    def _validate_toml_structure(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and fix TOML structure constraints."""
        def is_valid_toml_key(key: str) -> bool:
            """Check if a key is valid for TOML."""
            if not isinstance(key, str):
                return False
            # TOML keys can contain letters, numbers, underscores, and hyphens
            # but cannot be empty
            return bool(key) and all(c.isalnum() or c in '_-' for c in key)
        
        def fix_key(key: str) -> str:
            """Fix invalid TOML keys."""
            if not key:
                return 'empty_key'
            # Replace invalid characters with underscores
            fixed = ''.join(c if c.isalnum() or c in '_-' else '_' for c in str(key))
            # Ensure it doesn't start with a number
            if fixed and fixed[0].isdigit():
                fixed = 'key_' + fixed
            return fixed or 'invalid_key'
        
        def process_value(value: Any) -> Any:
            """Process values to ensure TOML compatibility."""
            if isinstance(value, dict):
                return {fix_key(k): process_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                # TOML arrays must be homogeneous
                if not value:
                    return value
                
                # Check if all elements are of the same type
                first_type = type(value[0])
                if all(isinstance(item, first_type) for item in value):
                    return [process_value(item) for item in value]
                else:
                    # Convert to strings if types are mixed
                    return [str(item) for item in value]
            else:
                return value
        
        return process_value(data)
    
    def encode(self, data: Dict[str, Any]) -> bytes:
        """Encode data to TOML bytes."""
        try:
            # Preprocess data to handle custom types
            processed_data = self._preprocess_data(data)
            
            # Validate TOML structure
            validated_data = self._validate_toml_structure(processed_data)
            
            # Encode to TOML string
            if self.backend == 'tomli_w':
                toml_str = self._encode_func(
                    validated_data,
                    multiline_strings=self.multiline_strings
                )
            else:  # pytoml
                toml_str = self._encode_func(validated_data)
            
            return toml_str.encode('utf-8')
        except (TypeError, ValueError, AttributeError) as e:
            raise ValueError(f"Failed to encode TOML: {e}")
    
    def decode(self, data: bytes) -> Dict[str, Any]:
        """Decode TOML bytes to data."""
        try:
            toml_str = data.decode('utf-8')
            result = self._decode_func(toml_str)
            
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
        except Exception as e:  # TOML libraries have different exception types
            raise ValueError(f"Failed to decode TOML: {e}")
    
    def encode_pretty(self, data: Dict[str, Any]) -> bytes:
        """Encode data to pretty-formatted TOML bytes."""
        original_multiline = self.multiline_strings
        
        try:
            self.multiline_strings = True
            return self.encode(data)
        finally:
            self.multiline_strings = original_multiline
    
    def encode_compact(self, data: Dict[str, Any]) -> bytes:
        """Encode data to compact TOML bytes."""
        original_multiline = self.multiline_strings
        
        try:
            self.multiline_strings = False
            return self.encode(data)
        finally:
            self.multiline_strings = original_multiline
    
    def validate(self, data: bytes) -> bool:
        """Validate if data is valid TOML."""
        try:
            self.decode(data)
            return True
        except ValueError:
            return False
    
    def merge(self, *data_list: bytes) -> bytes:
        """Merge multiple TOML objects."""
        try:
            merged = {}
            for data in data_list:
                decoded = self.decode(data)
                merged.update(decoded)
            return self.encode(merged)
        except ValueError as e:
            raise ValueError(f"Failed to merge TOML: {e}")
    
    def extract_keys(self, data: bytes, keys: list[str]) -> bytes:
        """Extract specific keys from TOML object."""
        try:
            decoded = self.decode(data)
            extracted = {key: decoded[key] for key in keys if key in decoded}
            return self.encode(extracted)
        except ValueError as e:
            raise ValueError(f"Failed to extract keys from TOML: {e}")
    
    def filter_keys(self, data: bytes, exclude_keys: list[str]) -> bytes:
        """Filter out specific keys from TOML object."""
        try:
            decoded = self.decode(data)
            filtered = {key: value for key, value in decoded.items() if key not in exclude_keys}
            return self.encode(filtered)
        except ValueError as e:
            raise ValueError(f"Failed to filter keys from TOML: {e}")
    
    def add_custom_serializer(self, obj_type: type, serializer: callable) -> None:
        """Add a custom serializer for a specific type."""
        self.custom_serializers[obj_type] = serializer
    
    def remove_custom_serializer(self, obj_type: type) -> None:
        """Remove a custom serializer for a specific type."""
        self.custom_serializers.pop(obj_type, None)
    
    def get_sections(self, data: bytes) -> List[str]:
        """Get all section names from TOML data."""
        try:
            decoded = self.decode(data)
            sections = []
            
            def extract_sections(obj: dict, prefix: str = ''):
                for key, value in obj.items():
                    current_path = f"{prefix}.{key}" if prefix else key
                    if isinstance(value, dict):
                        sections.append(current_path)
                        extract_sections(value, current_path)
            
            extract_sections(decoded)
            return sections
        except ValueError as e:
            raise ValueError(f"Failed to extract sections from TOML: {e}")
    
    def get_section(self, data: bytes, section: str) -> bytes:
        """Get a specific section from TOML data."""
        try:
            decoded = self.decode(data)
            
            # Navigate to the section
            current = decoded
            for part in section.split('.'):
                if isinstance(current, dict) and part in current:
                    current = current[part]
                else:
                    return self.encode({})
            
            # If the section value is a dict, return it; otherwise wrap it
            if isinstance(current, dict):
                return self.encode(current)
            else:
                return self.encode({'value': current})
        except ValueError as e:
            raise ValueError(f"Failed to get section from TOML: {e}")
    
    def string(self) -> str:
        """String representation of encoder."""
        return (
            f"TOMLEncoder("
            f"backend={self.backend}, "
            f"multiline_strings={self.multiline_strings}, "
            f"sort_keys={self.sort_keys}, "
            f"custom_serializers={len(self.custom_serializers)}"
            f")"
        )
    
    def __repr__(self) -> str:
        """Representation of encoder."""
        return self.string()