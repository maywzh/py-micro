"""gRPC transport socket implementation."""

import asyncio
from typing import Optional, AsyncIterator, Any
from grpc import aio
import grpc

from ..transport import Socket, Message
from .proto import transport_pb2, transport_pb2_grpc


class GRPCTransportClient(Socket):
    """gRPC transport client socket."""
    
    def __init__(self, conn: aio.Channel, local: str, remote: str):
        """Initialize gRPC transport client.
        
        Args:
            conn: gRPC channel connection
            local: Local address
            remote: Remote address
        """
        self.conn = conn
        self.stream: Optional[aio.StreamStreamCall] = None
        self._local = local
        self._remote = remote
        self._closed = False
        
    async def init_stream(self):
        """Initialize the gRPC stream."""
        if self.stream is None:
            stub = transport_pb2_grpc.TransportStub(self.conn)
            self.stream = stub.Stream()
    
    def local(self) -> str:
        """Get local address."""
        return self._local
    
    def remote(self) -> str:
        """Get remote address."""
        return self._remote
    
    async def recv(self) -> Optional[Message]:
        """Receive a message from the stream.
        
        Returns:
            Received message or None if stream is closed
        """
        if self._closed or self.stream is None:
            return None
            
        try:
            await self.init_stream()
            msg = await self.stream.read()
            if msg == aio.EOF:
                return None
                
            return Message(
                header=dict(msg.header),
                body=msg.body
            )
        except Exception:
            return None
    
    async def send(self, message: Message) -> None:
        """Send a message through the stream.
        
        Args:
            message: Message to send
        """
        if self._closed or message is None:
            return
            
        try:
            await self.init_stream()
            proto_msg = transport_pb2.Message(
                header=message.header or {},
                body=message.body or b''
            )
            await self.stream.write(proto_msg)
        except Exception:
            pass
    
    async def close(self) -> None:
        """Close the socket."""
        if self._closed:
            return
            
        self._closed = True
        if self.stream:
            await self.stream.done_writing()
            self.stream = None
        if self.conn:
            await self.conn.close()


class GRPCTransportSocket(Socket):
    """gRPC transport server socket."""
    
    def __init__(self, stream_server: bool = False, request_iterator: Optional[AsyncIterator] = None, 
                 context: Optional[Any] = None, local: str = "", remote: str = ""):
        """Initialize gRPC transport socket.
        
        Args:
            stream_server: Whether this is a server-side stream
            request_iterator: Iterator for incoming requests (server-side)
            context: gRPC context (server-side)
            local: Local address
            remote: Remote address
        """
        self.stream_server = stream_server
        self.request_iterator = request_iterator
        self.context = context
        self._local = local
        self._remote = remote
        self._closed = False
        self._message_queue = asyncio.Queue()
        self._response_queue = asyncio.Queue()
        
        if stream_server and request_iterator:
            # Start processing incoming messages
            asyncio.create_task(self._process_incoming_messages())
    
    def local(self) -> str:
        """Get local address."""
        return self._local
    
    def remote(self) -> str:
        """Get remote address."""
        return self._remote
    
    async def recv(self) -> Optional[Message]:
        """Receive a message.
        
        Returns:
            Received message or None if socket is closed
        """
        if self._closed:
            return None
            
        try:
            # Wait for message with timeout
            msg = await asyncio.wait_for(self._message_queue.get(), timeout=30.0)
            return msg
        except asyncio.TimeoutError:
            return None
    
    async def send(self, message: Message) -> None:
        """Send a message.
        
        Args:
            message: Message to send
        """
        if self._closed or message is None:
            return
            
        if self.stream_server:
            # Queue response for streaming
            proto_msg = transport_pb2.Message(
                header=message.header or {},
                body=message.body or b''
            )
            await self._response_queue.put(proto_msg)
    
    async def close(self) -> None:
        """Close the socket."""
        if self._closed:
            return
            
        self._closed = True
        # Signal end of responses
        await self._response_queue.put(None)
    
    async def _process_incoming_messages(self):
        """Process incoming messages from request iterator."""
        try:
            async for proto_msg in self.request_iterator:
                if self._closed:
                    break
                    
                message = Message(
                    header=dict(proto_msg.header),
                    body=proto_msg.body
                )
                await self._message_queue.put(message)
        except Exception:
            pass
        finally:
            # Signal end of messages
            await self._message_queue.put(None)
    
    async def stream_messages(self) -> AsyncIterator[transport_pb2.Message]:
        """Stream response messages (server-side).
        
        Yields:
            Protocol buffer messages
        """
        while not self._closed:
            try:
                msg = await self._response_queue.get()
                if msg is None:  # End signal
                    break
                yield msg
            except Exception:
                break