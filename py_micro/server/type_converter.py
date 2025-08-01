"""Type conversion system for Go-Python interoperability.

This module provides comprehensive type conversion between Go and Python types,
enabling seamless 1:1 compatibility between go-micro/server and py-micro/server.
"""

import json
import struct
import base64
import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Union, Type, get_type_hints, get_origin, get_args
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
import logging

from .rpc_event import GoError
from .rpc_helper import TypeChecker, ReflectionUtils


logger = logging.getLogger(__name__)


@dataclass
class ConversionResult:
    """Result of type conversion operation."""
    value: Any
    error: Optional[GoError] = None
    warnings: List[str] = None
    
    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []
    
    @property
    def success(self) -> bool:
        """Check if conversion was successful."""
        return self.error is None


class GoTypeMapping:
    """Mapping between Go and Python types."""
    
    # Go basic types to Python types
    GO_TO_PYTHON = {
        'bool': bool,
        'int': int,
        'int8': int,
        'int16': int,
        'int32': int,
        'int64': int,
        'uint': int,
        'uint8': int,
        'uint16': int,
        'uint32': int,
        'uint64': int,
        'float32': float,
        'float64': float,
        'string': str,
        'byte': int,
        'rune': str,
        '[]byte': bytes,
        'time.Time': datetime.datetime,
        'time.Duration': datetime.timedelta,
        'error': Exception,
        'interface{}': Any,
        'map[string]interface{}': Dict[str, Any],
        '[]interface{}': List[Any],
    }
    
    # Python types to Go types
    PYTHON_TO_GO = {
        bool: 'bool',
        int: 'int64',
        float: 'float64',
        str: 'string',
        bytes: '[]byte',
        list: '[]interface{}',
        dict: 'map[string]interface{}',
        tuple: '[]interface{}',
        set: '[]interface{}',
        datetime.datetime: 'time.Time',
        datetime.timedelta: 'time.Duration',
        Exception: 'error',
        type(None): 'interface{}',
    }
    
    @classmethod
    def get_python_type(cls, go_type: str) -> Type:
        """Get Python type for Go type.
        
        Args:
            go_type: Go type string
        
        Returns:
            Corresponding Python type
        """
        return cls.GO_TO_PYTHON.get(go_type, Any)
    
    @classmethod
    def get_go_type(cls, python_type: Type) -> str:
        """Get Go type for Python type.
        
        Args:
            python_type: Python type
        
        Returns:
            Corresponding Go type string
        """
        return cls.PYTHON_TO_GO.get(python_type, 'interface{}')
    
    @classmethod
    def is_compatible(cls, go_type: str, python_type: Type) -> bool:
        """Check if Go and Python types are compatible.
        
        Args:
            go_type: Go type string
            python_type: Python type
        
        Returns:
            True if types are compatible
        """
        expected_python_type = cls.get_python_type(go_type)
        return TypeChecker.is_type_compatible(python_type, expected_python_type)


class NumericConverter:
    """Converter for numeric types with Go-style constraints."""
    
    # Go numeric type constraints
    TYPE_CONSTRAINTS = {
        'int8': (-128, 127),
        'int16': (-32768, 32767),
        'int32': (-2147483648, 2147483647),
        'int64': (-9223372036854775808, 9223372036854775807),
        'uint8': (0, 255),
        'uint16': (0, 65535),
        'uint32': (0, 4294967295),
        'uint64': (0, 18446744073709551615),
        'float32': (-3.4028235e+38, 3.4028235e+38),
        'float64': (-1.7976931348623157e+308, 1.7976931348623157e+308),
    }
    
    @classmethod
    def convert_to_go_numeric(cls, value: Union[int, float], go_type: str) -> ConversionResult:
        """Convert Python numeric to Go numeric with constraints.
        
        Args:
            value: Python numeric value
            go_type: Target Go numeric type
        
        Returns:
            Conversion result
        """
        try:
            if go_type not in cls.TYPE_CONSTRAINTS:
                return ConversionResult(value, GoError(f"Unknown Go numeric type: {go_type}"))
            
            min_val, max_val = cls.TYPE_CONSTRAINTS[go_type]
            
            # Convert to appropriate Python type
            if go_type.startswith('int') or go_type.startswith('uint'):
                converted_value = int(value)
            else:  # float types
                converted_value = float(value)
            
            # Check constraints
            if converted_value < min_val or converted_value > max_val:
                return ConversionResult(
                    converted_value,
                    GoError(f"Value {converted_value} out of range for {go_type} [{min_val}, {max_val}]")
                )
            
            return ConversionResult(converted_value)
        
        except (ValueError, TypeError) as e:
            return ConversionResult(None, GoError(f"Numeric conversion failed: {e}"))
    
    @classmethod
    def convert_from_go_numeric(cls, value: Union[int, float], go_type: str) -> ConversionResult:
        """Convert Go numeric to Python numeric.
        
        Args:
            value: Go numeric value
            go_type: Source Go numeric type
        
        Returns:
            Conversion result
        """
        try:
            # Go numerics are already compatible with Python
            if go_type.startswith('int') or go_type.startswith('uint'):
                return ConversionResult(int(value))
            else:  # float types
                return ConversionResult(float(value))
        
        except (ValueError, TypeError) as e:
            return ConversionResult(None, GoError(f"Numeric conversion failed: {e}"))


class StringConverter:
    """Converter for string and byte types."""
    
    @classmethod
    def convert_to_go_string(cls, value: Any) -> ConversionResult:
        """Convert Python value to Go string.
        
        Args:
            value: Python value
        
        Returns:
            Conversion result
        """
        try:
            if isinstance(value, str):
                return ConversionResult(value)
            elif isinstance(value, bytes):
                return ConversionResult(value.decode('utf-8'))
            else:
                return ConversionResult(str(value))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"String conversion failed: {e}"))
    
    @classmethod
    def convert_to_go_bytes(cls, value: Any) -> ConversionResult:
        """Convert Python value to Go []byte.
        
        Args:
            value: Python value
        
        Returns:
            Conversion result
        """
        try:
            if isinstance(value, bytes):
                return ConversionResult(value)
            elif isinstance(value, str):
                return ConversionResult(value.encode('utf-8'))
            elif isinstance(value, (list, tuple)):
                # Convert list of integers to bytes
                return ConversionResult(bytes(value))
            else:
                # Convert to string first, then to bytes
                return ConversionResult(str(value).encode('utf-8'))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Bytes conversion failed: {e}"))
    
    @classmethod
    def convert_from_go_bytes(cls, value: bytes) -> ConversionResult:
        """Convert Go []byte to Python bytes.
        
        Args:
            value: Go byte slice
        
        Returns:
            Conversion result
        """
        try:
            if isinstance(value, bytes):
                return ConversionResult(value)
            elif isinstance(value, str):
                # Base64 encoded bytes
                return ConversionResult(base64.b64decode(value))
            else:
                return ConversionResult(bytes(value))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Bytes conversion failed: {e}"))


class TimeConverter:
    """Converter for time and duration types."""
    
    @classmethod
    def convert_to_go_time(cls, value: Any) -> ConversionResult:
        """Convert Python value to Go time.Time.
        
        Args:
            value: Python value (datetime, timestamp, string)
        
        Returns:
            Conversion result
        """
        try:
            if isinstance(value, datetime.datetime):
                return ConversionResult(value)
            elif isinstance(value, (int, float)):
                # Unix timestamp
                return ConversionResult(datetime.datetime.fromtimestamp(value))
            elif isinstance(value, str):
                # ISO format string
                try:
                    return ConversionResult(datetime.datetime.fromisoformat(value))
                except ValueError:
                    # Try RFC3339 format
                    return ConversionResult(datetime.datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ'))
            else:
                return ConversionResult(None, GoError(f"Cannot convert {type(value)} to time.Time"))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Time conversion failed: {e}"))
    
    @classmethod
    def convert_to_go_duration(cls, value: Any) -> ConversionResult:
        """Convert Python value to Go time.Duration.
        
        Args:
            value: Python value (timedelta, seconds, string)
        
        Returns:
            Conversion result
        """
        try:
            if isinstance(value, datetime.timedelta):
                return ConversionResult(value)
            elif isinstance(value, (int, float)):
                # Seconds
                return ConversionResult(datetime.timedelta(seconds=value))
            elif isinstance(value, str):
                # Parse duration string (e.g., "1h30m", "5s")
                return ConversionResult(cls._parse_duration_string(value))
            else:
                return ConversionResult(None, GoError(f"Cannot convert {type(value)} to time.Duration"))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Duration conversion failed: {e}"))
    
    @classmethod
    def _parse_duration_string(cls, duration_str: str) -> datetime.timedelta:
        """Parse Go-style duration string.
        
        Args:
            duration_str: Duration string (e.g., "1h30m5s")
        
        Returns:
            Python timedelta
        """
        import re
        
        # Pattern for Go duration format
        pattern = r'(\d+(?:\.\d+)?)([a-zA-Z]+)'
        matches = re.findall(pattern, duration_str)
        
        total_seconds = 0
        for value_str, unit in matches:
            value = float(value_str)
            
            if unit == 'ns':
                total_seconds += value / 1e9
            elif unit == 'us' or unit == 'μs':
                total_seconds += value / 1e6
            elif unit == 'ms':
                total_seconds += value / 1e3
            elif unit == 's':
                total_seconds += value
            elif unit == 'm':
                total_seconds += value * 60
            elif unit == 'h':
                total_seconds += value * 3600
            else:
                raise ValueError(f"Unknown duration unit: {unit}")
        
        return datetime.timedelta(seconds=total_seconds)


class StructConverter:
    """Converter for struct/dataclass types."""
    
    @classmethod
    def convert_to_go_struct(cls, value: Any, target_type: Type = None) -> ConversionResult:
        """Convert Python object to Go struct.
        
        Args:
            value: Python object
            target_type: Target Go struct type (dataclass)
        
        Returns:
            Conversion result
        """
        try:
            if target_type and is_dataclass(target_type):
                # Convert to target dataclass
                if isinstance(value, dict):
                    return cls._dict_to_dataclass(value, target_type)
                elif is_dataclass(value):
                    return cls._dataclass_to_dataclass(value, target_type)
                else:
                    return ConversionResult(None, GoError(f"Cannot convert {type(value)} to dataclass"))
            else:
                # Convert to dict (generic struct)
                if hasattr(value, '__dict__'):
                    return ConversionResult(value.__dict__)
                elif isinstance(value, dict):
                    return ConversionResult(value)
                else:
                    return ConversionResult(None, GoError(f"Cannot convert {type(value)} to struct"))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Struct conversion failed: {e}"))
    
    @classmethod
    def _dict_to_dataclass(cls, data: Dict[str, Any], target_type: Type) -> ConversionResult:
        """Convert dictionary to dataclass.
        
        Args:
            data: Dictionary data
            target_type: Target dataclass type
        
        Returns:
            Conversion result
        """
        try:
            # Get field types
            field_types = get_type_hints(target_type)
            converted_data = {}
            
            for field in fields(target_type):
                field_name = field.name
                field_type = field_types.get(field_name, Any)
                
                if field_name in data:
                    # Convert field value
                    converter = TypeConverter()
                    conversion_result = converter.convert_value(data[field_name], field_type)
                    if conversion_result.error:
                        return conversion_result
                    converted_data[field_name] = conversion_result.value
                elif field.default != field.default_factory:
                    # Use default value
                    converted_data[field_name] = field.default
                elif field.default_factory != field.default_factory:
                    # Use default factory
                    converted_data[field_name] = field.default_factory()
            
            return ConversionResult(target_type(**converted_data))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Dict to dataclass conversion failed: {e}"))
    
    @classmethod
    def _dataclass_to_dataclass(cls, source: Any, target_type: Type) -> ConversionResult:
        """Convert dataclass to another dataclass.
        
        Args:
            source: Source dataclass
            target_type: Target dataclass type
        
        Returns:
            Conversion result
        """
        try:
            # Convert to dict first, then to target dataclass
            source_dict = {field.name: getattr(source, field.name) for field in fields(source)}
            return cls._dict_to_dataclass(source_dict, target_type)
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Dataclass conversion failed: {e}"))


class CollectionConverter:
    """Converter for collection types (slices, maps)."""
    
    @classmethod
    def convert_to_go_slice(cls, value: Any, element_type: Type = Any) -> ConversionResult:
        """Convert Python collection to Go slice.
        
        Args:
            value: Python collection
            element_type: Element type for conversion
        
        Returns:
            Conversion result
        """
        try:
            if isinstance(value, (list, tuple, set)):
                converter = TypeConverter()
                converted_elements = []
                
                for item in value:
                    conversion_result = converter.convert_value(item, element_type)
                    if conversion_result.error:
                        return conversion_result
                    converted_elements.append(conversion_result.value)
                
                return ConversionResult(converted_elements)
            else:
                return ConversionResult(None, GoError(f"Cannot convert {type(value)} to slice"))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Slice conversion failed: {e}"))
    
    @classmethod
    def convert_to_go_map(cls, value: Any, key_type: Type = str, value_type: Type = Any) -> ConversionResult:
        """Convert Python mapping to Go map.
        
        Args:
            value: Python mapping
            key_type: Key type for conversion
            value_type: Value type for conversion
        
        Returns:
            Conversion result
        """
        try:
            if isinstance(value, dict):
                converter = TypeConverter()
                converted_map = {}
                
                for k, v in value.items():
                    # Convert key
                    key_result = converter.convert_value(k, key_type)
                    if key_result.error:
                        return key_result
                    
                    # Convert value
                    value_result = converter.convert_value(v, value_type)
                    if value_result.error:
                        return value_result
                    
                    converted_map[key_result.value] = value_result.value
                
                return ConversionResult(converted_map)
            else:
                return ConversionResult(None, GoError(f"Cannot convert {type(value)} to map"))
        
        except Exception as e:
            return ConversionResult(None, GoError(f"Map conversion failed: {e}"))


class TypeConverter:
    """Main type converter for Go-Python interoperability."""
    
    def __init__(self):
        self.numeric_converter = NumericConverter()
        self.string_converter = StringConverter()
        self.time_converter = TimeConverter()
        self.struct_converter = StructConverter()
        self.collection_converter = CollectionConverter()
    
    def convert_value(self, value: Any, target_type: Type) -> ConversionResult:
        """Convert value to target type.
        
        Args:
            value: Value to convert
            target_type: Target type
        
        Returns:
            Conversion result
        """
        if value is None:
            return ConversionResult(None)
        
        # Handle Union types (Optional)
        if TypeChecker.is_optional_type(target_type):
            # Get the non-None type from Optional[T]
            args = get_args(target_type)
            if args:
                non_none_type = next((arg for arg in args if arg != type(None)), Any)
                return self.convert_value(value, non_none_type)
        
        # Handle List types
        if TypeChecker.is_list_type(target_type):
            element_type = get_args(target_type)[0] if get_args(target_type) else Any
            return self.collection_converter.convert_to_go_slice(value, element_type)
        
        # Handle Dict types
        if TypeChecker.is_dict_type(target_type):
            args = get_args(target_type)
            key_type = args[0] if len(args) > 0 else str
            value_type = args[1] if len(args) > 1 else Any
            return self.collection_converter.convert_to_go_map(value, key_type, value_type)
        
        # Handle basic types
        if target_type == bool:
            return ConversionResult(bool(value))
        elif target_type in (int, float):
            try:
                return ConversionResult(target_type(value))
            except (ValueError, TypeError) as e:
                return ConversionResult(None, GoError(f"Cannot convert to {target_type.__name__}: {e}"))
        elif target_type == str:
            return self.string_converter.convert_to_go_string(value)
        elif target_type == bytes:
            return self.string_converter.convert_to_go_bytes(value)
        elif target_type == datetime.datetime:
            return self.time_converter.convert_to_go_time(value)
        elif target_type == datetime.timedelta:
            return self.time_converter.convert_to_go_duration(value)
        
        # Handle dataclass types
        if is_dataclass(target_type):
            return self.struct_converter.convert_to_go_struct(value, target_type)
        
        # Handle Any type
        if target_type == Any:
            return ConversionResult(value)
        
        # Default: try direct assignment
        try:
            if isinstance(value, target_type):
                return ConversionResult(value)
            else:
                return ConversionResult(target_type(value))
        except Exception as e:
            return ConversionResult(None, GoError(f"Type conversion failed: {e}"))
    
    def convert_go_type_string(self, value: Any, go_type: str) -> ConversionResult:
        """Convert value using Go type string.
        
        Args:
            value: Value to convert
            go_type: Go type string
        
        Returns:
            Conversion result
        """
        # Handle numeric types
        if go_type in NumericConverter.TYPE_CONSTRAINTS:
            return self.numeric_converter.convert_to_go_numeric(value, go_type)
        
        # Handle other Go types
        if go_type == 'string':
            return self.string_converter.convert_to_go_string(value)
        elif go_type == '[]byte':
            return self.string_converter.convert_to_go_bytes(value)
        elif go_type == 'time.Time':
            return self.time_converter.convert_to_go_time(value)
        elif go_type == 'time.Duration':
            return self.time_converter.convert_to_go_duration(value)
        elif go_type == 'bool':
            return ConversionResult(bool(value))
        elif go_type.startswith('[]'):
            # Slice type
            element_go_type = go_type[2:]
            if isinstance(value, (list, tuple, set)):
                converted_elements = []
                for item in value:
                    result = self.convert_go_type_string(item, element_go_type)
                    if result.error:
                        return result
                    converted_elements.append(result.value)
                return ConversionResult(converted_elements)
            else:
                return ConversionResult(None, GoError(f"Cannot convert {type(value)} to {go_type}"))
        elif go_type.startswith('map['):
            # Map type
            if isinstance(value, dict):
                # For simplicity, assume string keys and interface{} values
                return ConversionResult(value)
            else:
                return ConversionResult(None, GoError(f"Cannot convert {type(value)} to {go_type}"))
        else:
            # Unknown type, return as-is
            return ConversionResult(value)
    
    def convert_from_go(self, value: Any, go_type: str) -> ConversionResult:
        """Convert Go value to Python.
        
        Args:
            value: Go value
            go_type: Go type string
        
        Returns:
            Conversion result
        """
        # Most Go types are already compatible with Python
        # Just handle special cases
        
        if go_type == '[]byte' and isinstance(value, str):
            # Base64 encoded bytes
            return self.string_converter.convert_from_go_bytes(value)
        elif go_type in NumericConverter.TYPE_CONSTRAINTS:
            return self.numeric_converter.convert_from_go_numeric(value, go_type)
        else:
            return ConversionResult(value)


# Global converter instance
_global_converter = TypeConverter()


def convert_to_go(value: Any, target_type: Union[Type, str]) -> ConversionResult:
    """Convert Python value to Go-compatible value.
    
    Args:
        value: Python value
        target_type: Target type (Python type or Go type string)
    
    Returns:
        Conversion result
    """
    if isinstance(target_type, str):
        return _global_converter.convert_go_type_string(value, target_type)
    else:
        return _global_converter.convert_value(value, target_type)


def convert_from_go(value: Any, go_type: str) -> ConversionResult:
    """Convert Go value to Python value.
    
    Args:
        value: Go value
        go_type: Go type string
    
    Returns:
        Conversion result
    """
    return _global_converter.convert_from_go(value, go_type)


def get_converter() -> TypeConverter:
    """Get global type converter instance.
    
    Returns:
        Global type converter
    """
    return _global_converter