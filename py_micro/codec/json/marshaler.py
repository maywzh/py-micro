"""JSON marshaler implementation.

This module provides marshaling functionality for JSON data,
corresponding to go-micro/codec/json/marshaler.go.
"""

import json
from typing import Any, Optional
from .. import Marshaler as BaseMarshaler

# Import protobuf support
from google.protobuf.message import Message as ProtoMessage
from google.protobuf.json_format import MessageToJson, Parse
PROTOBUF_AVAILABLE = True


class Marshaler(BaseMarshaler):
    """JSON marshaler for handling JSON data.
    
    This corresponds to the Marshaler struct in go-micro/codec/json/marshaler.go
    """
    
    def marshal(self, data: Any) -> bytes:
        """Marshal data to JSON bytes.
        
        Args:
            data: Data to marshal
            
        Returns:
            Marshaled JSON bytes
            
        Raises:
            ValueError: If data cannot be marshaled
        """
        try:
            # Handle protobuf messages if available
            if PROTOBUF_AVAILABLE and isinstance(data, ProtoMessage):
                json_str = MessageToJson(data, preserving_proto_field_name=True)
                return json_str.encode('utf-8')
            
            # Handle regular JSON serializable objects
            json_str = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
            return json_str.encode('utf-8')
            
        except Exception as e:
            raise ValueError(f"Failed to marshal data to JSON: {e}")
    
    def unmarshal(self, data: bytes, obj: Any) -> Optional[Exception]:
        """Unmarshal JSON bytes to object.
        
        Args:
            data: JSON bytes to unmarshal
            obj: Object to populate with unmarshaled data
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            json_str = data.decode('utf-8')
            
            # Handle protobuf messages if available
            if PROTOBUF_AVAILABLE and isinstance(obj, ProtoMessage):
                Parse(json_str, obj)
                return None
            
            # Handle regular objects
            if hasattr(obj, '__dict__'):
                # For objects with attributes, update them
                parsed_data = json.loads(json_str)
                if isinstance(parsed_data, dict):
                    for key, value in parsed_data.items():
                        setattr(obj, key, value)
                else:
                    # If parsed data is not a dict, try to set it as a single attribute
                    if hasattr(obj, 'value'):
                        obj.value = parsed_data
                    else:
                        raise ValueError(f"Cannot unmarshal non-dict JSON to object without 'value' attribute")
                return None
            elif isinstance(obj, dict):
                # For dict objects, update them
                parsed_data = json.loads(json_str)
                obj.clear()
                obj.update(parsed_data)
                return None
            elif isinstance(obj, list) and len(obj) == 1:
                # Handle mutable reference pattern
                obj[0] = json.loads(json_str)
                return None
            else:
                return ValueError(f"Cannot unmarshal JSON to object of type {type(obj)}")
                
        except Exception as e:
            return e
    
    def string(self) -> str:
        """Return string representation of marshaler.
        
        Returns:
            String representation
        """
        return "json"