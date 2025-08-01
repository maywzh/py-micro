import io
from typing import Optional
from ...codec.codec import BaseCodec
from .client import ClientCodec, new_client_codec
from .server import ServerCodec, new_server_codec


class Codec(BaseCodec):
    """JSON-RPC codec that delegates to client or server codec based on message type"""
    
    def __init__(self, conn: io.IOBase):
        super().__init__(conn)
        self.client_codec = new_client_codec(conn)
        self.server_codec = new_server_codec(conn)
        self._is_client_mode = True  # Default to client mode
    
    def read_header(self, message):
        """Read message header and determine if it's a request or response"""
        # Try to peek at the message to determine type
        # For simplicity, we'll use server codec for reading
        # In a real implementation, you might need to peek at the JSON to determine type
        return self.server_codec.read_header(message)
    
    def read_body(self, body):
        """Read message body using appropriate codec"""
        if self._is_client_mode:
            return self.client_codec.read_body(body)
        else:
            return self.server_codec.read_body(body)
    
    def write(self, message, body):
        """Write message using appropriate codec based on message type"""
        # Determine if this is a request (has method) or response (has error or result)
        if message.method and not message.error:
            # This is a request - use client codec
            self._is_client_mode = True
            return self.client_codec.write(message, body)
        else:
            # This is a response - use server codec
            self._is_client_mode = False
            return self.server_codec.write(message, body)
    
    def close(self):
        """Close the connection"""
        return super().close()
    
    def string(self) -> str:
        """Return codec name"""
        return "json-rpc"


def new_codec(conn: io.IOBase) -> Codec:
    """Create a new JSON-RPC codec"""
    return Codec(conn)