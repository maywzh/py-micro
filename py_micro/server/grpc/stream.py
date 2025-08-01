"""gRPC server stream implementation."""

from typing import Any, Dict, Optional

import grpc

from ...server import Stream, Request


class RpcStream(Stream):
    """RPC stream implementation for gRPC server."""
    
    def __init__(self, s: Any, request: Request):
        self.s = s  # grpc.ServerStream
        self._request = request
    
    def close(self) -> Optional[Exception]:
        """Close the stream."""
        # No explicit close needed for gRPC streams
        return None
    
    def error(self) -> Optional[Exception]:
        """Return stream error if any."""
        # No error tracking in basic implementation
        return None
    
    def request(self) -> Request:
        """Return the stream request."""
        return self._request
    
    def context(self) -> Dict[str, Any]:
        """Return stream context."""
        if grpc and hasattr(self.s, 'context'):
            # Convert gRPC context to dict
            ctx = self.s.context()
            if hasattr(ctx, 'invocation_metadata'):
                return dict(ctx.invocation_metadata())
        return {}
    
    def send(self, m: Any) -> Optional[Exception]:
        """Send message to stream."""
        try:
            if hasattr(self.s, 'send_message'):
                self.s.send_message(m)
            elif hasattr(self.s, 'SendMsg'):
                self.s.SendMsg(m)
            else:
                return Exception("stream does not support sending")
            return None
        except Exception as e:
            return e
    
    def recv(self, m: Any) -> Optional[Exception]:
        """Receive message from stream."""
        try:
            if hasattr(self.s, 'recv_message'):
                msg = self.s.recv_message()
                if hasattr(m, '__dict__') and hasattr(msg, '__dict__'):
                    m.__dict__.update(msg.__dict__)
            elif hasattr(self.s, 'RecvMsg'):
                self.s.RecvMsg(m)
            else:
                return Exception("stream does not support receiving")
            return None
        except Exception as e:
            return e


# Go-style alias
rpcStream = RpcStream