from typing import Any, Union


class Marshaler:
    """Text marshaler for encoding/decoding text data
    
    Note: This file is a Python-specific enhancement that provides additional
    marshaling capabilities for text data. While go-micro's text codec doesn't
    have a separate marshaler.go file, this implementation offers more flexible
    data conversion patterns that are idiomatic in Python.
    
    The core text codec functionality in text.py maintains 1:1 compatibility
    with go-micro, while this marshaler provides optional enhanced features.
    """
    
    def marshal(self, v: Any) -> bytes:
        """Marshal data to bytes
        
        Args:
            v: The data to marshal (string, bytes, or Frame)
            
        Returns:
            bytes: The marshaled data
            
        Raises:
            ValueError: If v cannot be converted to bytes
        """
        if isinstance(v, bytes):
            return v
        elif isinstance(v, str):
            return v.encode('utf-8')
        elif hasattr(v, 'data') and isinstance(v.data, bytes):
            # Frame-like object
            return v.data
        elif hasattr(v, 'data') and isinstance(v.data, str):
            # Frame-like object with string data
            return v.data.encode('utf-8')
        else:
            # Try to convert to string first
            try:
                return str(v).encode('utf-8')
            except Exception as e:
                raise ValueError(f"Cannot marshal {type(v)} to bytes: {e}")
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal bytes into target object
        
        Args:
            data: The bytes to unmarshal
            v: The target object to unmarshal into
            
        Raises:
            ValueError: If v is not a supported type
        """
        if isinstance(v, list) and len(v) == 1:
            # Handle pointer-like behavior for single-element lists
            target = v[0]
            if isinstance(target, str):
                v[0] = data.decode('utf-8')
            elif isinstance(target, bytes):
                v[0] = data
            else:
                raise ValueError(f"Unsupported unmarshal target type in list: {type(target)}")
        elif hasattr(v, 'data'):
            # Frame-like object
            v.data = data
        elif isinstance(v, dict) and 'value' in v:
            # Dictionary with value key
            v['value'] = data.decode('utf-8')
        else:
            raise ValueError(f"Unsupported unmarshal target type: {type(v)}")
    
    def string(self) -> str:
        """Return the marshaler name"""
        return "text"