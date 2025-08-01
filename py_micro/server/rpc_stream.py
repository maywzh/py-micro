"""RPC stream implementation.

This module provides RPC stream functionality that matches go-micro's server/rpc_stream.go
Corresponds to go-micro/server/rpc_stream.go
"""

import asyncio
import io
import threading
from typing import Any, Optional

from ..codec import codec
from . import server


# RWLock implementation for Python (synchronous version)
class RWLock:
    """Read-Write lock implementation."""
    
    def __init__(self):
        self._read_ready = threading.Condition(threading.RLock())
        self._readers = 0
    
    def reader_lock(self):
        """Acquire reader lock."""
        with self._read_ready:
            self._readers += 1
    
    def reader_unlock(self):
        """Release reader lock."""
        with self._read_ready:
            self._readers -= 1
            if self._readers == 0:
                self._read_ready.notify_all()
    
    def writer_lock(self):
        """Acquire writer lock."""
        self._read_ready.acquire()
        while self._readers > 0:
            self._read_ready.wait()
    
    def writer_unlock(self):
        """Release writer lock."""
        self._read_ready.release()


# Error for last stream response
ERR_LAST_STREAM_RESPONSE = Exception("EOS")


class RPCStream:
    """RPC stream implementation.
    
    Corresponds to go-micro rpcStream struct.
    Implements the Streamer interface.
    """
    
    def __init__(self):
        """Initialize RPC stream."""
        self.err: Optional[Exception] = None
        self.request: Optional['server.Request'] = None
        self.codec: Optional[codec.Codec] = None
        self.context: Optional[Any] = None
        self.id: str = ""
        self._rwlock = RWLock()
        self.closed = False
    
    def context(self) -> Any:
        """Get stream context.
        
        Corresponds to Context() context.Context
        
        Returns:
            Stream context
        """
        return self.context
    
    def request(self) -> 'server.Request':
        """Get stream request.
        
        Corresponds to Request() Request
        
        Returns:
            Stream request
        """
        return self.request
    
    def send(self, msg: Any) -> Optional[Exception]:
        """Send message to stream.
        
        Corresponds to Send(msg interface{}) error
        
        Args:
            msg: Message to send
            
        Returns:
            Error if any
        """
        # Use write lock like Go version
        self._rwlock.writer_lock()
        try:
            resp = codec.Message(
                target=self.request.service(),
                method=self.request.method(),
                endpoint=self.request.endpoint(),
                id=self.id,
                type=codec.Response
            )
            
            try:
                err = self.codec.write(resp, msg)
                if err:
                    self.err = err
            except Exception as e:
                self.err = e
            
            return None
        finally:
            self._rwlock.writer_unlock()
    
    def recv(self, msg: Any) -> Optional[Exception]:
        """Receive message from stream.
        
        Corresponds to Recv(msg interface{}) error
        
        Args:
            msg: Message to receive into
            
        Returns:
            Error if any
        """
        req = codec.Message()
        req.type = codec.Request
        
        err = self.codec.read_header(req, req.type)
        self._rwlock.writer_lock()
        try:
            if err:
                # discard body
                self.codec.read_body(None)
                self.err = err
                return err
            
            # check the error
            if req.error and len(req.error) > 0:
                # Check the client closed the stream
                if req.error == ERR_LAST_STREAM_RESPONSE.args[0]:
                    # discard body
                    self._rwlock.writer_unlock()
                    self.codec.read_body(None)
                    self._rwlock.writer_lock()
                    self.err = io.EOF
                    return io.EOF
                else:
                    return Exception(req.error)
            
            # we need to stay up to date with sequence numbers
            self.id = req.id
            self._rwlock.writer_unlock()
            err = self.codec.read_body(msg)
            self._rwlock.writer_lock()
            if err:
                self.err = err
                return err
            
            return None
        finally:
            self._rwlock.writer_unlock()
    
    def error(self) -> Optional[Exception]:
        """Get stream error.
        
        Corresponds to Error() error
        
        Returns:
            Stream error if any
        """
        self._rwlock.reader_lock()
        try:
            return self.err
        finally:
            self._rwlock.reader_unlock()
    
    def close(self) -> Optional[Exception]:
        """Close stream.
        
        Corresponds to Close() error
        
        Returns:
            Error if any
        """
        self._rwlock.writer_lock()
        try:
            self.closed = True
            return self.codec.close()
        finally:
            self._rwlock.writer_unlock()