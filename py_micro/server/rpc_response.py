"""RPC response implementation.

This module provides RPC response functionality that matches go-micro's server/rpc_response.go
Corresponds to go-micro/server/rpc_response.go
"""

import mimetypes
from typing import Dict, Optional

from ..codec import codec
from ..transport import transport


class RPCResponse:
    """RPC response implementation.
    
    Corresponds to go-micro rpcResponse struct.
    """
    
    def __init__(self):
        """Initialize RPC response."""
        self._header: Dict[str, str] = {}
        self.socket: Optional[transport.Socket] = None
        self._codec: Optional[codec.Codec] = None
    
    def codec(self) -> codec.Writer:
        """Get codec writer.
        
        Corresponds to Codec() codec.Writer
        
        Returns:
            Codec writer
        """
        return self._codec
    
    def write_header(self, hdr: Dict[str, str]) -> None:
        """Write headers.
        
        Corresponds to WriteHeader(hdr map[string]string)
        
        Args:
            hdr: Headers to write
        """
        for k, v in hdr.items():
            self._header[k] = v
    
    def write(self, b: bytes) -> Optional[Exception]:
        """Write response data.
        
        Corresponds to Write(b []byte) error
        
        Args:
            b: Data to write
            
        Returns:
            Error if any
        """
        # Detect content type if not set (matches Go's http.DetectContentType)
        if "Content-Type" not in self._header:
            self._header["Content-Type"] = self._detect_content_type(b)
        
        if not self.socket:
            return Exception("no socket available")
        
        # Send via transport (matches Go's socket.Send)
        msg = transport.Message(
            header=self._header,
            body=b
        )
        
        return self.socket.send(msg)
    
    def _detect_content_type(self, data: bytes) -> str:
        """Detect content type from data.
        
        Mimics Go's http.DetectContentType functionality.
        
        Args:
            data: Data to analyze
            
        Returns:
            Detected content type
        """
        if not data:
            return "application/octet-stream"
        
        # Basic content type detection similar to Go's http.DetectContentType
        if data.startswith(b'\x89PNG\r\n\x1a\n'):
            return "image/png"
        elif data.startswith(b'\xff\xd8\xff'):
            return "image/jpeg"
        elif data.startswith(b'GIF87a') or data.startswith(b'GIF89a'):
            return "image/gif"
        elif data.startswith(b'<'):
            return "text/html; charset=utf-8"
        elif data.startswith(b'{') or data.startswith(b'['):
            return "application/json"
        else:
            # Try to decode as text
            try:
                data.decode('utf-8')
                return "text/plain; charset=utf-8"
            except UnicodeDecodeError:
                return "application/octet-stream"