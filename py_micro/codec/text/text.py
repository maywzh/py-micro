import io
from typing import Any, Union
from ...codec.codec import BaseCodec
from .marshaler import Marshaler


class Frame:
    """Frame gives us the ability to define raw data to send over the pipes"""
    
    def __init__(self, data: bytes = b""):
        self.data = data


class Codec(BaseCodec):
    """Text codec implementation for handling text/* content types"""
    
    def __init__(self, conn: io.IOBase):
        super().__init__(conn)
        self.marshaler = Marshaler()
        self.conn = conn  # Keep conn for compatibility
    
    def read_header(self, message, message_type=None):
        """Read message header (no-op for text codec)
        
        Args:
            message: The message object to populate
            message_type: Optional message type (unused in text codec)
            
        Returns:
            None if successful, error string if failed
        """
        # Text codec doesn't use headers
        return None
    
    def read_body(self, body):
        """Read text data from connection
        
        Args:
            body: The target object to read into (string, bytes, Frame, or container)
            
        Returns:
            None if successful, error string if failed
        """
        try:
            # Read all data from connection
            data = self.conn.read()
            if data is None:
                data = b""
            
            # Handle different target types
            if isinstance(body, list) and len(body) == 1:
                # Pointer-like behavior with single-element list
                target = body[0]
                if isinstance(target, str):
                    body[0] = data.decode('utf-8')
                elif isinstance(target, bytes):
                    body[0] = data
                elif isinstance(target, Frame):
                    body[0].data = data
                else:
                    return f"Unsupported read target type in list: {type(target)}"
            
            elif hasattr(body, 'data'):
                # Frame-like object
                body.data = data
            
            elif isinstance(body, dict):
                # Dictionary target
                if 'value' in body:
                    body['value'] = data.decode('utf-8')
                else:
                    body['data'] = data
            
            elif hasattr(body, '__dict__'):
                # Object with attributes
                if hasattr(body, 'value'):
                    body.value = data.decode('utf-8')
                elif hasattr(body, 'data'):
                    body.data = data
                else:
                    # Try to set a generic attribute
                    body.content = data.decode('utf-8')
            
            else:
                return f"Unsupported read target type: {type(body)}"
            
            return None
            
        except Exception as e:
            return f"Read body error: {e}"
    
    def write(self, message, body):
        """Write text data to connection
        
        Args:
            message: The message metadata (unused in text codec)
            body: The data to write (string, bytes, Frame, or other)
            
        Returns:
            None if successful, error string if failed
        """
        try:
            # Convert body to bytes
            if isinstance(body, Frame):
                data = body.data
            elif isinstance(body, bytes):
                data = body
            elif isinstance(body, str):
                data = body.encode('utf-8')
            elif isinstance(body, list) and len(body) == 1:
                # Handle pointer-like behavior
                target = body[0]
                if isinstance(target, Frame):
                    data = target.data
                elif isinstance(target, bytes):
                    data = target
                elif isinstance(target, str):
                    data = target.encode('utf-8')
                else:
                    return f"Unsupported write source type in list: {type(target)}"
            elif hasattr(body, 'data'):
                # Object with data attribute
                if isinstance(body.data, bytes):
                    data = body.data
                elif isinstance(body.data, str):
                    data = body.data.encode('utf-8')
                else:
                    return f"Unsupported data type in body.data: {type(body.data)}"
            else:
                # Try to convert to string and then bytes
                try:
                    data = str(body).encode('utf-8')
                except Exception as e:
                    return f"Cannot convert body to bytes: {e}"
            
            # Write data to connection
            self.conn.write(data)
            if hasattr(self.conn, 'flush'):
                self.conn.flush()
            
            return None
            
        except Exception as e:
            return f"Write error: {e}"
    
    def string(self) -> str:
        """Return codec name"""
        return "text"


def new_codec(conn: io.IOBase) -> Codec:
    """Create a new text codec
    
    Args:
        conn: The I/O connection
        
    Returns:
        Codec: A new text codec instance
    """
    return Codec(conn)