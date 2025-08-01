"""RPC request implementation.

This module provides RPC request functionality that matches go-micro's server/rpc_request.go
Corresponds to go-micro/server/rpc_request.go
"""

import io
from typing import Any, Dict, Optional

from ..codec import codec
from ..transport import transport
from ..util.buf import buf


class RPCRequest:
    """RPC request implementation.
    
    Corresponds to go-micro rpcRequest struct.
    """
    
    def __init__(self, rcodec: codec.Codec, header: Dict[str, str]):
        """Initialize RPC request.
        
        Args:
            rcodec: RPC codec
            header: Request headers
        """
        self.socket: Optional[transport.Socket] = None
        self._codec = rcodec
        self.raw_body: Any = None
        self._header = header or {}
        self._service = ""
        self._method = ""
        self._endpoint = ""
        self._content_type = ""
        self._body = b""
        self._stream = False
        self.first = True
    
    def codec(self) -> codec.Reader:
        """Get codec reader.
        
        Corresponds to Codec() codec.Reader
        
        Returns:
            Codec reader
        """
        return self._codec
    
    def content_type(self) -> str:
        """Get content type.
        
        Corresponds to ContentType() string
        
        Returns:
            Content type
        """
        return self._content_type
    
    def service(self) -> str:
        """Get service name.
        
        Corresponds to Service() string
        
        Returns:
            Service name
        """
        return self._service
    
    def method(self) -> str:
        """Get method name.
        
        Corresponds to Method() string
        
        Returns:
            Method name
        """
        return self._method
    
    def endpoint(self) -> str:
        """Get endpoint name.
        
        Corresponds to Endpoint() string
        
        Returns:
            Endpoint name
        """
        return self._endpoint
    
    def header(self) -> Dict[str, str]:
        """Get headers.
        
        Corresponds to Header() map[string]string
        
        Returns:
            Headers dictionary
        """
        return self._header
    
    def body(self) -> Any:
        """Get body.
        
        Corresponds to Body() interface{}
        
        Returns:
            Request body
        """
        return self.raw_body
    
    def read(self) -> tuple[bytes, Optional[Exception]]:
        """Read request data.
        
        Corresponds to Read() ([]byte, error)
        
        Returns:
            Tuple of (data, error)
        """
        # Got a body
        if self.first:
            b = self._body
            self.first = False
            return b, None
        
        if not self.socket:
            return b"", Exception("no socket available")
        
        msg = transport.Message()
        err = self.socket.recv(msg)
        if err:
            return b"", err
        
        self._header = msg.header
        return msg.body, None
    
    def stream(self) -> bool:
        """Check if request is a stream.
        
        Corresponds to Stream() bool
        
        Returns:
            True if stream request
        """
        return self._stream


class RPCMessage:
    """RPC message implementation.
    
    Corresponds to go-micro rpcMessage struct.
    """
    
    def __init__(self):
        """Initialize RPC message."""
        self._payload: Any = None
        self._header: Dict[str, str] = {}
        self._codec: Optional[codec.NewCodec] = None
        self._topic = ""
        self._content_type = ""
        self._body = b""
    
    def content_type(self) -> str:
        """Get content type.
        
        Corresponds to ContentType() string
        
        Returns:
            Content type
        """
        return self._content_type
    
    def topic(self) -> str:
        """Get topic name.
        
        Corresponds to Topic() string
        
        Returns:
            Topic name
        """
        return self._topic
    
    def payload(self) -> Any:
        """Get payload.
        
        Corresponds to Payload() interface{}
        
        Returns:
            Message payload
        """
        return self._payload
    
    def header(self) -> Dict[str, str]:
        """Get headers.
        
        Corresponds to Header() map[string]string
        
        Returns:
            Headers dictionary
        """
        return self._header
    
    def body(self) -> bytes:
        """Get body.
        
        Corresponds to Body() []byte
        
        Returns:
            Message body
        """
        return self._body
    
    def codec(self) -> codec.Reader:
        """Get codec reader.
        
        Corresponds to Codec() codec.Reader
        
        Returns:
            Codec reader
        """
        b = buf.new(io.BytesIO(self._body))
        return self._codec(b)