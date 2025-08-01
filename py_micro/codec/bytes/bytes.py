"""Bytes codec implementation.

This module provides the main bytes codec functionality,
corresponding to go-micro/codec/bytes/bytes.go.
"""

from typing import Any, Optional, Union, BinaryIO
import io
from .. import Message, MessageType
from ..codec import BaseCodec
from .marshaler import Marshaler, Message as BytesMessage


class Frame:
    """Frame represents a data frame for bytes codec.
    
    This corresponds to the Frame struct in go-micro/codec/bytes/bytes.go
    """
    
    def __init__(self, data: bytes = b''):
        """Initialize frame.
        
        Args:
            data: Frame data
        """
        self.data = data


class Codec(BaseCodec):
    """Bytes codec for handling raw byte data.
    
    This corresponds to the Codec struct in go-micro/codec/bytes/bytes.go
    """
    
    def __init__(self, rwc: Union[BinaryIO, io.BytesIO]):
        """Initialize bytes codec.
        
        Args:
            rwc: Read/write/close stream
        """
        super().__init__(rwc)
        self.marshaler = Marshaler()
    
    def read_body(self, body: Any) -> Optional[Exception]:
        """Read message body.
        
        Args:
            body: Object to populate with body data
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            # Read all available data from the stream
            data = self.rwc.read()
            
            if isinstance(body, list) and len(body) == 1:
                # Handle mutable reference like *[]byte in Go
                body[0] = data
                return None
            elif isinstance(body, Frame):
                body.data = data
                return None
            elif hasattr(body, '__setitem__'):
                # Handle dict-like objects
                body['data'] = data
                return None
            else:
                # Try to use marshaler for unmarshaling
                return self.marshaler.unmarshal(data, body)
                
        except Exception as e:
            return e
    
    def write(self, message: Message, body: Any) -> Optional[Exception]:
        """Write message and body.
        
        Args:
            message: Message header (ignored for bytes codec)
            body: Message body to write
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            # Marshal the body to bytes
            if isinstance(body, bytes):
                data = body
            elif isinstance(body, bytearray):
                data = bytes(body)
            elif isinstance(body, Frame):
                data = body.data
            elif isinstance(body, BytesMessage):
                data = body.body
            elif hasattr(body, 'data'):
                data = body.data
            else:
                # Try to use marshaler for marshaling
                data = self.marshaler.marshal(body)
            
            # Write data to stream
            self.rwc.write(data)
            
            # Flush if possible
            if hasattr(self.rwc, 'flush'):
                self.rwc.flush()
                
            return None
            
        except Exception as e:
            return e
    
    def string(self) -> str:
        """Return string representation of codec.
        
        Returns:
            String representation
        """
        return "bytes"


def new_codec(rwc: Union[BinaryIO, io.BytesIO]) -> Codec:
    """Create a new bytes codec.
    
    This corresponds to the NewCodec function in go-micro/codec/bytes/bytes.go
    
    Args:
        rwc: Read/write/close stream
        
    Returns:
        Bytes codec instance
    """
    return Codec(rwc)