import io
from typing import Any, Optional
from ...codec.codec import BaseCodec
from .marshaler import Marshaler, InvalidMessageError

from google.protobuf.message import Message as ProtoMessage


class Codec(BaseCodec):
    """Protocol Buffers codec implementation"""
    
    def __init__(self, conn: io.IOBase):
        super().__init__(conn)
        self.marshaler = Marshaler()
    
    def read_header(self, message, message_type=None):
        """Read message header (no-op for proto codec)
        
        Args:
            message: The message object to populate
            message_type: Optional message type (unused in proto codec)
            
        Returns:
            None if successful, error string if failed
        """
        # Proto codec doesn't use headers
        return None
    
    def read_body(self, body):
        """Read and unmarshal protobuf message body
        
        Args:
            body: The protobuf message object to unmarshal into
            
        Returns:
            None if successful, error string if failed
        """
        if body is None:
            return None
        
        if ProtoMessage is None:
            return "google.protobuf is required for proto codec"
        
        try:
            # Read all data from connection
            data = self.conn.read()
            if not data:
                return "No data to read"
            
            # Unmarshal protobuf message
            self.marshaler.unmarshal(data, body)
            return None
            
        except InvalidMessageError as e:
            return str(e)
        except Exception as e:
            return f"Read body error: {e}"
    
    def write(self, message, body):
        """Marshal and write protobuf message
        
        Args:
            message: The message metadata (unused in proto codec)
            body: The protobuf message to marshal and write
            
        Returns:
            None if successful, error string if failed
        """
        if body is None:
            # Nothing to write
            return None
        
        if ProtoMessage is None:
            return "google.protobuf is required for proto codec"
        
        try:
            # Marshal protobuf message
            data = self.marshaler.marshal(body)
            
            # Write to connection
            self.conn.write(data)
            if hasattr(self.conn, 'flush'):
                self.conn.flush()
            
            return None
            
        except InvalidMessageError as e:
            return str(e)
        except Exception as e:
            return f"Write error: {e}"
    
    def string(self) -> str:
        """Return codec name"""
        return "proto"


def new_codec(conn: io.IOBase) -> Codec:
    """Create a new Protocol Buffers codec
    
    Args:
        conn: The I/O connection
        
    Returns:
        Codec: A new proto codec instance
    """
    return Codec(conn)