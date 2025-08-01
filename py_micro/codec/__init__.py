"""Codec module for py-micro.

This module provides encoding and decoding functionality for various data formats
including JSON, Protocol Buffers, bytes, and more. It mirrors the go-micro/codec
module structure and functionality.
"""

from abc import ABC, abstractmethod
from enum import IntEnum
from typing import Any, Dict, Optional, Union, BinaryIO, Callable
import io


class MessageType(IntEnum):
    """Message types for codec operations.
    
    ERROR: Error message type for error responses
    REQUEST: Request message type for client requests
    RESPONSE: Response message type for server responses  
    EVENT: Event message type for asynchronous events and notifications
    """
    ERROR = 0
    REQUEST = 1
    RESPONSE = 2
    EVENT = 3


class Message:
    """Message represents a codec message.
    
    This corresponds to the Message struct in go-micro/codec/codec.go
    """
    
    def __init__(self, 
                 id: str = "",
                 type: MessageType = MessageType.REQUEST,
                 target: str = "",
                 method: str = "",
                 endpoint: str = "",
                 error: str = "",
                 header: Optional[Dict[str, str]] = None):
        self.id = id
        self.type = type
        self.target = target
        self.method = method
        self.endpoint = endpoint
        self.error = error
        self.header = header or {}


class Reader(ABC):
    """Reader interface for reading message headers and bodies.
    
    This corresponds to the Reader interface in go-micro/codec/codec.go
    """
    
    @abstractmethod
    def read_header(self, message: Message, message_type: MessageType) -> Optional[Exception]:
        """Read message header.
        
        Args:
            message: Message object to populate with header data
            message_type: Type of message being read
            
        Returns:
            Exception if error occurred, None otherwise
        """
        pass
    
    @abstractmethod
    def read_body(self, body: Any) -> Optional[Exception]:
        """Read message body.
        
        Args:
            body: Object to populate with body data
            
        Returns:
            Exception if error occurred, None otherwise
        """
        pass


class Writer(ABC):
    """Writer interface for writing messages.
    
    This corresponds to the Writer interface in go-micro/codec/codec.go
    """
    
    @abstractmethod
    def write(self, message: Message, body: Any) -> Optional[Exception]:
        """Write message and body.
        
        Args:
            message: Message header to write
            body: Message body to write
            
        Returns:
            Exception if error occurred, None otherwise
        """
        pass


class Marshaler(ABC):
    """Marshaler interface for marshaling/unmarshaling data.
    
    This corresponds to the Marshaler interface in go-micro/codec/codec.go
    """
    
    @abstractmethod
    def marshal(self, data: Any) -> bytes:
        """Marshal data to bytes.
        
        Args:
            data: Data to marshal
            
        Returns:
            Marshaled bytes
        """
        pass
    
    @abstractmethod
    def unmarshal(self, data: bytes, obj: Any) -> Optional[Exception]:
        """Unmarshal bytes to object.
        
        Args:
            data: Bytes to unmarshal
            obj: Object to populate with unmarshaled data
            
        Returns:
            Exception if error occurred, None otherwise
        """
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return string representation of marshaler.
        
        Returns:
            String representation
        """
        pass


class Codec(Reader, Writer, ABC):
    """Codec interface combining Reader and Writer.
    
    This corresponds to the Codec interface in go-micro/codec/codec.go
    """
    
    @abstractmethod
    def close(self) -> Optional[Exception]:
        """Close the codec.
        
        Returns:
            Exception if error occurred, None otherwise
        """
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return string representation of codec.
        
        Returns:
            String representation
        """
        pass


# NewCodec type alias for codec factory functions
NewCodec = Callable[[Union[BinaryIO, io.BytesIO]], Codec]

# CodecFactory type alias for codec factory functions
CodecFactory = NewCodec

# Default codec mappings
DefaultCodecs = {
    "application/json": lambda: json.new_codec,
    "application/json-rpc": lambda: jsonrpc.new_codec,
    "application/protobuf": lambda: proto.new_codec,
    "application/proto-rpc": lambda: protorpc.new_codec,
    "application/octet-stream": lambda: bytes.new_codec,
    "text/plain": lambda: text.new_codec,
    "application/grpc": lambda: grpc.new_codec,
    "application/grpc+proto": lambda: grpc.new_codec,
}


class CodecOptions:
    """Options for codec configuration"""
    
    def __init__(self, content_type: str = "application/json"):
        self.content_type = content_type


def get_codec(content_type: str = "application/json") -> NewCodec:
    """Get codec factory function by content type
    
    Args:
        content_type: The content type to get codec for
        
    Returns:
        NewCodec: Codec factory function
        
    Raises:
        ValueError: If content type is not supported
    """
    if content_type in DefaultCodecs:
        return DefaultCodecs[content_type]()
    else:
        # Default to JSON codec for unknown types
        return DefaultCodecs["application/json"]()


# Import all codec implementations
from . import bytes
from . import grpc
from . import json
from . import jsonrpc
from . import proto
from . import protorpc
from . import text

# Export all public interfaces and classes
__all__ = [
    'MessageType',
    'Message', 
    'Reader',
    'Writer',
    'Marshaler',
    'Codec',
    'NewCodec',
    'CodecFactory',
    'DefaultCodecs',
    'CodecOptions',
    'get_codec',
    'bytes',
    'grpc',
    'json',
    'jsonrpc',
    'proto',
    'protorpc',
    'text'
]