import threading
from typing import Any, Callable, Optional
from ...client import Stream, Request, Response
from ...context import Context

import grpc


class grpcStream(Stream):
    """Implements the streamer interface."""
    
    def __init__(self, stream: Any, request: Request, response: Response, 
                 context: Context, cancel: Callable[[], None], release: Callable[[Optional[Exception]], None]):
        self._lock = threading.RLock()
        self.closed = False
        self.err: Optional[Exception] = None
        self.stream = stream
        self.request_obj = request
        self.response_obj = response
        self.context_obj = context
        self.cancel = cancel
        self.release = release
    
    def context(self) -> Context:
        """Get the stream context."""
        return self.context_obj
    
    def request(self) -> Request:
        """Get the stream request."""
        return self.request_obj
    
    def response(self) -> Response:
        """Get the stream response."""
        return self.response_obj
    
    def send(self, msg: Any) -> Optional[Exception]:
        """Send a message on the stream."""
        try:
            if self.stream and hasattr(self.stream, 'SendMsg'):
                err = self.stream.SendMsg(msg)
                if err:
                    self.set_error(err)
                    return err
            return None
        except Exception as err:
            self.set_error(err)
            return err
    
    def recv(self, msg: Any) -> Optional[Exception]:
        """Receive a message from the stream."""
        try:
            if self.stream and hasattr(self.stream, 'RecvMsg'):
                err = self.stream.RecvMsg(msg)
                if err:
                    # Check if it's EOF
                    if str(err) == 'EOF' or 'EOF' in str(err):
                        return err
                    self.set_error(err)
                return err
            return None
        except Exception as err:
            # Check if it's EOF
            if str(err) == 'EOF' or 'EOF' in str(err):
                return err
            self.set_error(err)
            return err
    
    def error(self) -> Optional[Exception]:
        """Get the stream error."""
        with self._lock:
            return self.err
    
    def set_error(self, e: Exception):
        """Set the stream error."""
        with self._lock:
            self.err = e
    
    def close_send(self) -> Optional[Exception]:
        """Close the send side of the stream."""
        try:
            if self.stream and hasattr(self.stream, 'CloseSend'):
                return self.stream.CloseSend()
            return None
        except Exception as err:
            return err
    
    def close(self) -> Optional[Exception]:
        """Close the stream."""
        with self._lock:
            if self.closed:
                return None
            
            # cancel the context
            if self.cancel:
                self.cancel()
            
            self.closed = True
            
            # release back to pool
            if self.release:
                self.release(self.err)
            
            return None