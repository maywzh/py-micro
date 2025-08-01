"""gRPC server response implementation."""

import grpc
from typing import Dict, Optional

from ...codec import Codec, Writer, Message
from ...server import Response


class RpcResponse(Response):
    """RPC response implementation for gRPC server."""
    
    def __init__(self, header: Dict[str, str], codec: Codec):
        self._header = header
        self._codec = codec
    
    def codec(self) -> Writer:
        """Return codec writer."""
        return self._codec
    
    def write_header(self, hdr: Dict[str, str]) -> None:
        """Write response headers."""
        for k, v in hdr.items():
            self._header[k] = v
    
    def write(self, b: bytes) -> Optional[Exception]:
        """Write response body."""
        try:
            msg = Message(
                header=self._header,
                body=b
            )
            return self._codec.write(msg, None)
        except Exception as e:
            return e


# Go-style alias
rpcResponse = RpcResponse