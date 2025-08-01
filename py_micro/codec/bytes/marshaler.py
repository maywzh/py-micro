"""Bytes marshaler implementation.

This module provides marshaling functionality for bytes data,
corresponding to go-micro/codec/bytes/marshaler.go.
"""

from typing import Any, Optional
from .. import Marshaler as BaseMarshaler


class Message:
    """Message represents a bytes message with header and body.
    
    This corresponds to the Message struct in go-micro/codec/bytes/marshaler.go
    """
    
    def __init__(self, header: Optional[dict] = None, body: Optional[bytes] = None):
        """Initialize message.
        
        Args:
            header: Message header
            body: Message body as bytes
        """
        self.header = header or {}
        self.body = body or b''


class Marshaler(BaseMarshaler):
    """Bytes marshaler for handling byte data.
    
    This corresponds to the Marshaler struct in go-micro/codec/bytes/marshaler.go
    """
    
    def marshal(self, data: Any) -> bytes:
        """Marshal data to bytes.
        
        Args:
            data: Data to marshal (bytes, bytearray, or Message)
            
        Returns:
            Marshaled bytes
            
        Raises:
            ValueError: If data type is not supported
        """
        if isinstance(data, bytes):
            return data
        elif isinstance(data, bytearray):
            return bytes(data)
        elif isinstance(data, Message):
            return data.body
        else:
            raise ValueError(f"Invalid message type: {type(data)}")
    
    def unmarshal(self, data: bytes, obj: Any) -> Optional[Exception]:
        """Unmarshal bytes to object.
        
        Args:
            data: Bytes to unmarshal
            obj: Object to populate (list for bytes or Message instance)
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            if isinstance(obj, list) and len(obj) == 1:
                # For mutable reference like *[]byte in Go
                obj[0] = data
                return None
            elif isinstance(obj, Message):
                obj.body = data
                return None
            else:
                return ValueError(f"Invalid message type: {type(obj)}")
        except Exception as e:
            return e
    
    def string(self) -> str:
        """Return string representation of marshaler.
        
        Returns:
            String representation
        """
        return "bytes"