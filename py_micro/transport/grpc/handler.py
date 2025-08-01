"""gRPC transport handler implementation."""

import asyncio
import logging
from typing import Callable, AsyncIterator
from grpc import aio

from ..transport import Socket
from .socket import GRPCTransportSocket
from .proto import transport_pb2_grpc, transport_pb2


class MicroTransport(transport_pb2_grpc.TransportServicer):
    """gRPC transport servicer that satisfies the Transport interface."""
    
    def __init__(self, addr: str, fn: Callable[[Socket], None]):
        """Initialize the micro transport handler.
        
        Args:
            addr: Local address
            fn: Socket handler function
        """
        self.addr = addr
        self.fn = fn
        self.logger = logging.getLogger(__name__)
    
    async def Stream(self, request_iterator: AsyncIterator[transport_pb2.Message], context) -> AsyncIterator[transport_pb2.Message]:
        """Handle streaming gRPC transport.
        
        Args:
            request_iterator: Stream of incoming messages
            context: gRPC context
            
        Yields:
            Response messages
        """
        sock = GRPCTransportSocket(
            stream_server=True,
            request_iterator=request_iterator,
            context=context,
            local=self.addr
        )
        
        # Get remote address from peer info
        peer_info = context.peer()
        if peer_info:
            sock.remote = peer_info
        
        try:
            # Execute socket function in background
            task = asyncio.create_task(self._handle_socket(sock))
            
            # Stream messages from socket
            async for message in sock.stream_messages():
                yield message
                
            await task
            
        except Exception as e:
            self.logger.error(f"Error in gRPC stream: {e}", exc_info=True)
            await sock.close()
            raise
    
    async def _handle_socket(self, sock: GRPCTransportSocket):
        """Handle socket in background task.
        
        Args:
            sock: gRPC transport socket
        """
        try:
            # Execute the socket handler function
            if asyncio.iscoroutinefunction(self.fn):
                await self.fn(sock)
            else:
                # Run sync function in thread pool
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, self.fn, sock)
        except Exception as e:
            self.logger.error(f"Error in socket handler: {e}", exc_info=True)
            await sock.close()
            raise