"""gRPC server request and message implementation."""

import grpc
from typing import Any, Dict, Optional

from ...codec import Codec, Reader
from ...codec.bytes import Frame
from ...server import Request, Message


class RpcRequest(Request):
    """RPC request implementation for gRPC server."""
    
    def __init__(self, service: str, method: str, content_type: str, 
                 codec: Codec, header: Dict[str, str], body: bytes, 
                 stream: bool, payload: Any):
        self._service = service
        self._method = method
        self._content_type = content_type
        self._codec = codec
        self._header = header
        self._body = body
        self._stream = stream
        self._payload = payload
    
    def content_type(self) -> str:
        """Return content type."""
        return self._content_type
    
    def service(self) -> str:
        """Return service name."""
        return self._service
    
    def method(self) -> str:
        """Return method name."""
        return self._method
    
    def endpoint(self) -> str:
        """Return endpoint name."""
        return self._method
    
    def codec(self) -> Reader:
        """Return codec reader."""
        return self._codec
    
    def header(self) -> Dict[str, str]:
        """Return request headers."""
        return self._header
    
    def read(self) -> bytes:
        """Read request body."""
        try:
            f = Frame()
            err = self._codec.read_body(f)
            if err:
                raise err
            return f.data
        except Exception as e:
            raise e
    
    def stream(self) -> bool:
        """Return whether this is a streaming request."""
        return self._stream
    
    def body(self) -> Any:
        """Return request payload."""
        return self._payload


class RpcMessage(Message):
    """RPC message implementation for gRPC server."""
    
    def __init__(self, topic: str, content_type: str, payload: Any, 
                 header: Dict[str, str], body: bytes, codec: Codec):
        self._topic = topic
        self._content_type = content_type
        self._payload = payload
        self._header = header
        self._body = body
        self._codec = codec
    
    def content_type(self) -> str:
        """Return content type."""
        return self._content_type
    
    def topic(self) -> str:
        """Return message topic."""
        return self._topic
    
    def payload(self) -> Any:
        """Return message payload."""
        return self._payload
    
    def header(self) -> Dict[str, str]:
        """Return message headers."""
        return self._header
    
    def body(self) -> bytes:
        """Return message body."""
        return self._body
    
    def codec(self) -> Reader:
        """Return codec reader."""
        return self._codec


# Go-style aliases
rpcRequest = RpcRequest
rpcMessage = RpcMessage