from typing import Any, Union
from google.protobuf.message import Message as ProtoMessage


class InvalidMessageError(Exception):
    """Error raised when message is not a valid protobuf message"""
    pass


class Marshaler:
    """Protocol Buffers marshaler for encoding/decoding protobuf messages"""
    
    def marshal(self, v: Any) -> bytes:
        """Marshal a protobuf message to bytes
        
        Args:
            v: The protobuf message to marshal
            
        Returns:
            bytes: The marshaled message
            
        Raises:
            InvalidMessageError: If v is not a protobuf message
        """
        if ProtoMessage is None:
            raise ImportError("google.protobuf is required for proto codec")
        
        if not isinstance(v, ProtoMessage):
            raise InvalidMessageError("Value is not a protobuf message")
        
        try:
            return v.SerializeToString()
        except Exception as e:
            raise InvalidMessageError(f"Failed to marshal protobuf message: {e}")
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal bytes into a protobuf message
        
        Args:
            data: The bytes to unmarshal
            v: The protobuf message to unmarshal into
            
        Raises:
            InvalidMessageError: If v is not a protobuf message
        """
        if ProtoMessage is None:
            raise ImportError("google.protobuf is required for proto codec")
        
        if not isinstance(v, ProtoMessage):
            raise InvalidMessageError("Value is not a protobuf message")
        
        try:
            v.ParseFromString(data)
        except Exception as e:
            raise InvalidMessageError(f"Failed to unmarshal protobuf message: {e}")
    
    def string(self) -> str:
        """Return the marshaler name"""
        return "proto"