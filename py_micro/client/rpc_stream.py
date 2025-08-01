"""RPC stream implementation for py-micro.

This module provides RPC streaming functionality that mirrors
Go-Micro's rpc_stream.go implementation.
"""

import asyncio
import json
import websockets
from typing import Any, AsyncIterator, Dict, Optional, Union
from .client import Stream
from .rpc_request import RpcRequest
from .rpc_response import RpcResponse


class RpcStream(Stream):
    """RPC stream implementation.
    
    This mirrors the Go-Micro RPC stream functionality and provides
    bidirectional streaming for RPC calls.
    """
    
    def __init__(
        self,
        request: RpcRequest,
        websocket: Optional[websockets.WebSocketServerProtocol] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """Initialize RPC stream.
        
        Args:
            request: RPC request
            websocket: WebSocket connection
            context: Stream context
        """
        super().__init__()
        self._request = request
        self._websocket = websocket
        self._context = context or {}
        self._closed = False
        self._error = None
        self._send_queue = asyncio.Queue()
        self._receive_queue = asyncio.Queue()
        self._tasks = set()
    
    def request(self) -> RpcRequest:
        """Get the stream request.
        
        This mirrors the Go-Micro Request() method.
        
        Returns:
            Stream request
        """
        return self._request
    
    def context(self) -> Dict[str, Any]:
        """Get stream context.
        
        This mirrors the Go-Micro Context() method.
        
        Returns:
            Stream context
        """
        return self._context.copy()
    
    def error(self) -> Optional[str]:
        """Get stream error.
        
        This mirrors the Go-Micro Error() method.
        
        Returns:
            Error message or None
        """
        return self._error
    
    async def send(self, message: Any) -> None:
        """Send message to stream.
        
        This mirrors the Go-Micro Send() method.
        
        Args:
            message: Message to send
            
        Raises:
            RuntimeError: If stream is closed or has error
        """
        if self._closed:
            raise RuntimeError("Stream is closed")
        
        if self._error:
            raise RuntimeError(f"Stream has error: {self._error}")
        
        try:
            if self._websocket:
                # WebSocket streaming
                if isinstance(message, (dict, list)):
                    await self._websocket.send(json.dumps(message))
                else:
                    await self._websocket.send(str(message))
            else:
                # Queue-based streaming (for testing or internal use)
                await self._send_queue.put(message)
        except Exception as e:
            self._error = str(e)
            raise RuntimeError(f"Failed to send message: {e}")
    
    async def receive(self) -> Any:
        """Receive message from stream.
        
        This mirrors the Go-Micro Recv() method.
        
        Returns:
            Received message
            
        Raises:
            RuntimeError: If stream is closed or has error
        """
        if self._closed:
            raise RuntimeError("Stream is closed")
        
        if self._error:
            raise RuntimeError(f"Stream has error: {self._error}")
        
        try:
            if self._websocket:
                # WebSocket streaming
                message = await self._websocket.recv()
                try:
                    return json.loads(message)
                except json.JSONDecodeError:
                    return message
            else:
                # Queue-based streaming
                return await self._receive_queue.get()
        except Exception as e:
            self._error = str(e)
            raise RuntimeError(f"Failed to receive message: {e}")
    
    async def send_message(self, message: Any) -> None:
        """Send a message (alias for send).
        
        Args:
            message: Message to send
        """
        await self.send(message)
    
    async def receive_message(self) -> Any:
        """Receive a message (alias for receive).
        
        Returns:
            Received message
        """
        return await self.receive()
    
    async def close(self) -> None:
        """Close the stream.
        
        This mirrors the Go-Micro Close() method.
        """
        if self._closed:
            return
        
        self._closed = True
        
        # Cancel all running tasks
        for task in self._tasks:
            if not task.done():
                task.cancel()
        
        # Wait for tasks to complete
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        
        # Close WebSocket if exists
        if self._websocket:
            try:
                await self._websocket.close()
            except Exception:
                pass  # Ignore close errors
        
        # Clear queues
        while not self._send_queue.empty():
            try:
                self._send_queue.get_nowait()
            except asyncio.QueueEmpty:
                break
        
        while not self._receive_queue.empty():
            try:
                self._receive_queue.get_nowait()
            except asyncio.QueueEmpty:
                break
    
    def is_closed(self) -> bool:
        """Check if stream is closed.
        
        Returns:
            True if closed, False otherwise
        """
        return self._closed
    
    def has_error(self) -> bool:
        """Check if stream has error.
        
        Returns:
            True if has error, False otherwise
        """
        return self._error is not None
    
    async def __aenter__(self) -> 'RpcStream':
        """Async context manager entry.
        
        Returns:
            Self
        """
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit.
        
        Args:
            exc_type: Exception type
            exc_val: Exception value
            exc_tb: Exception traceback
        """
        await self.close()
    
    def __aiter__(self) -> AsyncIterator[Any]:
        """Async iterator for receiving messages.
        
        Returns:
            Async iterator
        """
        return self._message_iterator()
    
    async def _message_iterator(self) -> AsyncIterator[Any]:
        """Internal async iterator for messages.
        
        Yields:
            Received messages
        """
        while not self._closed and not self._error:
            try:
                message = await self.receive()
                yield message
            except RuntimeError:
                break
    
    def set_context(self, key: str, value: Any) -> None:
        """Set context value.
        
        Args:
            key: Context key
            value: Context value
        """
        self._context[key] = value
    
    def get_context(self, key: str, default: Any = None) -> Any:
        """Get context value.
        
        Args:
            key: Context key
            default: Default value if key not found
            
        Returns:
            Context value or default
        """
        return self._context.get(key, default)
    
    def __str__(self) -> str:
        """String representation of the stream.
        
        Returns:
            String representation
        """
        status = "closed" if self._closed else "open"
        error_part = f", error={self._error}" if self._error else ""
        return f"RpcStream(status={status}{error_part})"
    
    def __repr__(self) -> str:
        """Detailed string representation of the stream.
        
        Returns:
            Detailed string representation
        """
        return (
            f"RpcStream("
            f"request={self._request}, "
            f"closed={self._closed}, "
            f"error={self._error}, "
            f"context={self._context}"
            f")"
        )


class RpcClientStream(RpcStream):
    """RPC client-side stream implementation.
    
    This provides client-side streaming functionality.
    """
    
    def __init__(
        self,
        request: RpcRequest,
        websocket: Optional[websockets.WebSocketServerProtocol] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """Initialize RPC client stream.
        
        Args:
            request: RPC request
            websocket: WebSocket connection
            context: Stream context
        """
        super().__init__(request, websocket, context)
        self._response_received = False
        self._final_response = None
    
    async def close_and_receive(self) -> RpcResponse:
        """Close send side and receive final response.
        
        This mirrors the Go-Micro CloseAndRecv() method.
        
        Returns:
            Final response
        """
        if not self._response_received:
            # Signal end of client streaming
            if self._websocket:
                await self._websocket.send(json.dumps({"type": "close"}))
            
            # Receive final response
            try:
                response_data = await self.receive()
                self._final_response = RpcResponse(
                    status_code=response_data.get('status_code', 200),
                    headers=response_data.get('headers', {}),
                    body=response_data.get('body')
                )
                self._response_received = True
            except Exception as e:
                self._final_response = RpcResponse(
                    status_code=500,
                    body={"error": str(e)},
                    error=str(e)
                )
        
        await self.close()
        return self._final_response


class RpcServerStream(RpcStream):
    """RPC server-side stream implementation.
    
    This provides server-side streaming functionality.
    """
    
    def __init__(
        self,
        request: RpcRequest,
        websocket: Optional[websockets.WebSocketServerProtocol] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """Initialize RPC server stream.
        
        Args:
            request: RPC request
            websocket: WebSocket connection
            context: Stream context
        """
        super().__init__(request, websocket, context)
    
    async def send_and_close(self, response: RpcResponse) -> None:
        """Send final response and close stream.
        
        This mirrors the Go-Micro SendAndClose() method.
        
        Args:
            response: Final response to send
        """
        try:
            response_data = {
                "status_code": response.status_code,
                "headers": response.headers,
                "body": response.body
            }
            
            if response.response_error():
                response_data["error"] = response.response_error()
            
            await self.send(response_data)
        finally:
            await self.close()


# Export list
__all__ = [
    'RpcStream',
    'RpcClientStream',
    'RpcServerStream',
]