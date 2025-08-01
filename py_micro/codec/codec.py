"""Core codec implementations and utilities.

This module provides base implementations and utility functions for codecs.
"""

from typing import Any, Dict, Optional, Union, BinaryIO
import io
from . import Codec, Message, MessageType, Reader, Writer


class BaseCodec(Codec):
    """Base codec implementation providing common functionality."""
    
    def __init__(self, rwc: Union[BinaryIO, io.BytesIO]):
        """Initialize base codec.
        
        Args:
            rwc: Read/write/close stream
        """
        self.rwc = rwc
        self._closed = False
    
    def close(self) -> Optional[Exception]:
        """Close the codec.
        
        Returns:
            Exception if error occurred, None otherwise
        """
        if self._closed:
            return None
            
        try:
            if hasattr(self.rwc, 'close'):
                self.rwc.close()
            self._closed = True
            return None
        except Exception as e:
            return e
    
    def string(self) -> str:
        """Return string representation of codec.
        
        Returns:
            String representation
        """
        return f"{self.__class__.__name__}"
    
    def read_header(self, message: Message, message_type: MessageType) -> Optional[Exception]:
        """Default implementation - no header reading.
        
        Args:
            message: Message object to populate
            message_type: Type of message
            
        Returns:
            None (no error)
        """
        return None
    
    def read_body(self, body: Any) -> Optional[Exception]:
        """Read body - must be implemented by subclasses.
        
        Args:
            body: Object to populate
            
        Returns:
            Exception if error occurred, None otherwise
        """
        raise NotImplementedError("read_body must be implemented by subclass")
    
    def write(self, message: Message, body: Any) -> Optional[Exception]:
        """Write message - must be implemented by subclasses.
        
        Args:
            message: Message to write
            body: Body to write
            
        Returns:
            Exception if error occurred, None otherwise
        """
        raise NotImplementedError("write must be implemented by subclass")


class NoopCodec(BaseCodec):
    """No-operation codec that does nothing."""
    
    def read_body(self, body: Any) -> Optional[Exception]:
        """No-op read body.
        
        Args:
            body: Ignored
            
        Returns:
            None
        """
        return None
    
    def write(self, message: Message, body: Any) -> Optional[Exception]:
        """No-op write.
        
        Args:
            message: Ignored
            body: Ignored
            
        Returns:
            None
        """
        return None
    
    def string(self) -> str:
        """Return string representation.
        
        Returns:
            String representation
        """
        return "noop"


def new_noop_codec(rwc: Union[BinaryIO, io.BytesIO]) -> Codec:
    """Create a new no-op codec.
    
    Args:
        rwc: Read/write/close stream
        
    Returns:
        NoopCodec instance
    """
    return NoopCodec(rwc)