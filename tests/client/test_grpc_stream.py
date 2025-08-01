"""Tests for gRPC stream implementation.

This module contains unit tests for the gRPC stream functionality,
testing stream creation, manipulation, and lifecycle management.
"""

import pytest
import asyncio
import grpc
from unittest.mock import Mock, AsyncMock, patch
from typing import Any, Dict, List, AsyncIterator, Iterator

from py_micro.client.grpc_stream import (
    GrpcStream, GrpcClientStream, GrpcServerStream, GrpcBidirectionalStream
)
from py_micro.client.grpc_request import GrpcRequest
from py_micro.client.grpc_response import GrpcResponse


class TestGrpcStream:
    """Test cases for GrpcStream abstract base class."""
    
    def test_cannot_instantiate_abstract_class(self):
        """Test that GrpcStream cannot be instantiated directly."""
        with pytest.raises(TypeError):
            GrpcStream()
    
    def test_abstract_methods_defined(self):
        """Test that all abstract methods are defined."""
        abstract_methods = GrpcStream.__abstractmethods__
        expected_methods = {
            'send', 'receive', 'close', 'is_closed',
            '__aenter__', '__aexit__', '__aiter__', '__anext__'
        }
        
        assert abstract_methods == expected_methods


class TestGrpcClientStream:
    """Test cases for GrpcClientStream."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mock_call = Mock()
        self.mock_call.cancel = Mock()
        self.mock_call.cancelled = Mock(return_value=False)
        self.mock_call.done = Mock(return_value=False)
        
        self.request = GrpcRequest(
            service="test.Service",
            method="StreamMethod"
        )
        
        self.stream = GrpcClientStream(
            call=self.mock_call,
            request=self.request
        )
    
    def test_init(self):
        """Test client stream initialization."""
        assert self.stream.call == self.mock_call
        assert self.stream.request == self.request
        assert self.stream.response is None
        assert self.stream.error is None
        assert not self.stream.is_closed()
    
    def test_init_with_optional_params(self):
        """Test initialization with optional parameters."""
        response = GrpcResponse(status_code=200, body={})
        error = Exception("Test error")
        metadata = [("key", "value")]
        
        stream = GrpcClientStream(
            call=self.mock_call,
            request=self.request,
            response=response,
            error=error,
            metadata=metadata
        )
        
        assert stream.response == response
        assert stream.error == error
        assert stream.metadata == metadata
    
    @pytest.mark.asyncio
    async def test_send_success(self):
        """Test successful message sending."""
        message = {"data": "test"}
        
        # Mock successful send
        async def mock_write(msg):
            return None
        
        self.mock_call.write = AsyncMock(side_effect=mock_write)
        
        await self.stream.send(message)
        
        self.mock_call.write.assert_called_once_with(message)
    
    @pytest.mark.asyncio
    async def test_send_error(self):
        """Test error during message sending."""
        message = {"data": "test"}
        error = grpc.RpcError("Send failed")
        
        self.mock_call.write = AsyncMock(side_effect=error)
        
        with pytest.raises(grpc.RpcError):
            await self.stream.send(message)
    
    @pytest.mark.asyncio
    async def test_send_when_closed(self):
        """Test sending when stream is closed."""
        message = {"data": "test"}
        
        # Close the stream first
        self.mock_call.cancelled.return_value = True
        
        with pytest.raises(RuntimeError, match="Stream is closed"):
            await self.stream.send(message)
    
    @pytest.mark.asyncio
    async def test_receive_success(self):
        """Test successful message receiving."""
        expected_message = {"result": "success"}
        
        # Mock successful receive
        async def mock_read():
            return expected_message
        
        self.mock_call.read = AsyncMock(side_effect=mock_read)
        
        message = await self.stream.receive()
        
        assert message == expected_message
        self.mock_call.read.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_receive_end_of_stream(self):
        """Test receiving when stream ends."""
        # Mock end of stream
        self.mock_call.read = AsyncMock(return_value=None)
        
        message = await self.stream.receive()
        
        assert message is None
    
    @pytest.mark.asyncio
    async def test_receive_error(self):
        """Test error during message receiving."""
        error = grpc.RpcError("Receive failed")
        
        self.mock_call.read = AsyncMock(side_effect=error)
        
        with pytest.raises(grpc.RpcError):
            await self.stream.receive()
    
    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing the stream."""
        self.mock_call.cancel = Mock()
        
        await self.stream.close()
        
        self.mock_call.cancel.assert_called_once()
    
    def test_is_closed_false(self):
        """Test is_closed returns False for active stream."""
        self.mock_call.cancelled.return_value = False
        self.mock_call.done.return_value = False
        
        assert not self.stream.is_closed()
    
    def test_is_closed_true_cancelled(self):
        """Test is_closed returns True for cancelled stream."""
        self.mock_call.cancelled.return_value = True
        
        assert self.stream.is_closed()
    
    def test_is_closed_true_done(self):
        """Test is_closed returns True for completed stream."""
        self.mock_call.cancelled.return_value = False
        self.mock_call.done.return_value = True
        
        assert self.stream.is_closed()
    
    @pytest.mark.asyncio
    async def test_context_manager(self):
        """Test using stream as async context manager."""
        self.mock_call.cancel = Mock()
        
        async with self.stream as stream:
            assert stream == self.stream
        
        # Should close automatically
        self.mock_call.cancel.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_context_manager_with_exception(self):
        """Test context manager cleanup on exception."""
        self.mock_call.cancel = Mock()
        
        with pytest.raises(ValueError):
            async with self.stream:
                raise ValueError("Test error")
        
        # Should still close on exception
        self.mock_call.cancel.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_async_iterator(self):
        """Test using stream as async iterator."""
        messages = [
            {"chunk": 1},
            {"chunk": 2},
            {"chunk": 3},
            None  # End of stream
        ]
        
        self.mock_call.read = AsyncMock(side_effect=messages)
        
        received_messages = []
        async for message in self.stream:
            received_messages.append(message)
        
        assert len(received_messages) == 3
        assert received_messages[0] == {"chunk": 1}
        assert received_messages[1] == {"chunk": 2}
        assert received_messages[2] == {"chunk": 3}
    
    @pytest.mark.asyncio
    async def test_async_iterator_with_error(self):
        """Test async iterator with error."""
        error = grpc.RpcError("Stream error")
        self.mock_call.read = AsyncMock(side_effect=error)
        
        with pytest.raises(grpc.RpcError):
            async for message in self.stream:
                pass
    
    def test_get_metadata(self):
        """Test getting metadata."""
        metadata = [("key1", "value1"), ("key2", "value2")]
        stream = GrpcClientStream(
            call=self.mock_call,
            request=self.request,
            metadata=metadata
        )
        
        assert stream.get_metadata("key1") == "value1"
        assert stream.get_metadata("key2") == "value2"
        assert stream.get_metadata("non-existent") is None
        assert stream.get_metadata("non-existent", "default") == "default"
    
    def test_set_response(self):
        """Test setting response."""
        response = GrpcResponse(status_code=200, body={"result": "success"})
        
        self.stream.set_response(response)
        
        assert self.stream.response == response
    
    def test_set_error(self):
        """Test setting error."""
        error = Exception("Test error")
        
        self.stream.set_error(error)
        
        assert self.stream.error == error


class TestGrpcServerStream:
    """Test cases for GrpcServerStream."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mock_call = Mock()
        self.mock_call.cancel = Mock()
        self.mock_call.cancelled = Mock(return_value=False)
        self.mock_call.done = Mock(return_value=False)
        
        self.request = GrpcRequest(
            service="test.Service",
            method="ServerStreamMethod"
        )
        
        self.stream = GrpcServerStream(
            call=self.mock_call,
            request=self.request
        )
    
    def test_init(self):
        """Test server stream initialization."""
        assert self.stream.call == self.mock_call
        assert self.stream.request == self.request
        assert not self.stream.is_closed()
    
    @pytest.mark.asyncio
    async def test_send_not_supported(self):
        """Test that sending is not supported for server streams."""
        message = {"data": "test"}
        
        with pytest.raises(NotImplementedError, match="Server streams are read-only"):
            await self.stream.send(message)
    
    @pytest.mark.asyncio
    async def test_receive_success(self):
        """Test successful message receiving from server stream."""
        expected_message = {"result": "success"}
        
        self.mock_call.read = AsyncMock(return_value=expected_message)
        
        message = await self.stream.receive()
        
        assert message == expected_message
    
    @pytest.mark.asyncio
    async def test_async_iteration(self):
        """Test async iteration over server stream."""
        messages = [
            {"chunk": 1},
            {"chunk": 2},
            {"chunk": 3},
            None
        ]
        
        self.mock_call.read = AsyncMock(side_effect=messages)
        
        received_messages = []
        async for message in self.stream:
            received_messages.append(message)
        
        assert len(received_messages) == 3
        assert received_messages[0] == {"chunk": 1}
        assert received_messages[1] == {"chunk": 2}
        assert received_messages[2] == {"chunk": 3}


class TestGrpcBidirectionalStream:
    """Test cases for GrpcBidirectionalStream."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mock_call = Mock()
        self.mock_call.cancel = Mock()
        self.mock_call.cancelled = Mock(return_value=False)
        self.mock_call.done = Mock(return_value=False)
        self.mock_call.write = AsyncMock()
        self.mock_call.read = AsyncMock()
        
        self.request = GrpcRequest(
            service="test.Service",
            method="BidirectionalStreamMethod"
        )
        
        self.stream = GrpcBidirectionalStream(
            call=self.mock_call,
            request=self.request
        )
    
    def test_init(self):
        """Test bidirectional stream initialization."""
        assert self.stream.call == self.mock_call
        assert self.stream.request == self.request
        assert not self.stream.is_closed()
    
    @pytest.mark.asyncio
    async def test_send_and_receive(self):
        """Test sending and receiving messages."""
        send_message = {"request": "data"}
        receive_message = {"response": "result"}
        
        self.mock_call.read = AsyncMock(return_value=receive_message)
        
        # Send message
        await self.stream.send(send_message)
        self.mock_call.write.assert_called_once_with(send_message)
        
        # Receive message
        message = await self.stream.receive()
        assert message == receive_message
    
    @pytest.mark.asyncio
    async def test_concurrent_send_receive(self):
        """Test concurrent sending and receiving."""
        send_messages = [{"request": i} for i in range(3)]
        receive_messages = [{"response": i} for i in range(3)] + [None]
        
        self.mock_call.read = AsyncMock(side_effect=receive_messages)
        
        # Start receiving task
        async def receive_task():
            received = []
            async for message in self.stream:
                received.append(message)
            return received
        
        # Start sending task
        async def send_task():
            for message in send_messages:
                await self.stream.send(message)
        
        # Run both tasks concurrently
        receive_result, _ = await asyncio.gather(
            receive_task(),
            send_task()
        )
        
        assert len(receive_result) == 3
        assert self.mock_call.write.call_count == 3
    
    @pytest.mark.asyncio
    async def test_close_write_stream(self):
        """Test closing write stream while keeping read stream open."""
        self.mock_call.done_writing = AsyncMock()
        
        await self.stream.close_write()
        
        self.mock_call.done_writing.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_full_duplex_communication(self):
        """Test full duplex communication pattern."""
        # Simulate echo server behavior
        echo_responses = []
        
        async def mock_read():
            if echo_responses:
                return echo_responses.pop(0)
            return None
        
        async def mock_write(message):
            # Echo the message back
            echo_responses.append({"echo": message})
        
        self.mock_call.read = AsyncMock(side_effect=mock_read)
        self.mock_call.write = AsyncMock(side_effect=mock_write)
        
        # Send a message
        await self.stream.send({"hello": "world"})
        
        # Receive the echo
        response = await self.stream.receive()
        
        assert response == {"echo": {"hello": "world"}}


class TestGrpcStreamIntegration:
    """Integration tests for gRPC stream functionality."""
    
    @pytest.mark.asyncio
    async def test_client_stream_lifecycle(self):
        """Test complete client stream lifecycle."""
        mock_call = Mock()
        mock_call.cancel = Mock()
        mock_call.cancelled = Mock(return_value=False)
        mock_call.done = Mock(return_value=False)
        mock_call.write = AsyncMock()
        mock_call.read = AsyncMock(side_effect=[
            {"response": 1},
            {"response": 2},
            None
        ])
        
        request = GrpcRequest(
            service="test.Service",
            method="ClientStreamMethod"
        )
        
        async with GrpcClientStream(call=mock_call, request=request) as stream:
            # Send messages
            await stream.send({"data": 1})
            await stream.send({"data": 2})
            
            # Receive responses
            responses = []
            async for response in stream:
                responses.append(response)
            
            assert len(responses) == 2
            assert responses[0] == {"response": 1}
            assert responses[1] == {"response": 2}
        
        # Stream should be closed
        mock_call.cancel.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_server_stream_consumption(self):
        """Test consuming server stream."""
        mock_call = Mock()
        mock_call.cancel = Mock()
        mock_call.cancelled = Mock(return_value=False)
        mock_call.done = Mock(return_value=False)
        
        # Simulate server streaming multiple responses
        responses = [
            {"user_id": 1, "name": "Alice"},
            {"user_id": 2, "name": "Bob"},
            {"user_id": 3, "name": "Charlie"},
            None  # End of stream
        ]
        mock_call.read = AsyncMock(side_effect=responses)
        
        request = GrpcRequest(
            service="user.UserService",
            method="ListUsers"
        )
        
        stream = GrpcServerStream(call=mock_call, request=request)
        
        users = []
        async for user in stream:
            users.append(user)
        
        assert len(users) == 3
        assert users[0]["name"] == "Alice"
        assert users[1]["name"] == "Bob"
        assert users[2]["name"] == "Charlie"
    
    @pytest.mark.asyncio
    async def test_bidirectional_stream_chat(self):
        """Test bidirectional stream for chat-like communication."""
        mock_call = Mock()
        mock_call.cancel = Mock()
        mock_call.cancelled = Mock(return_value=False)
        mock_call.done = Mock(return_value=False)
        mock_call.write = AsyncMock()
        mock_call.done_writing = AsyncMock()
        
        # Simulate chat responses
        chat_responses = [
            {"message": "Hello!", "user": "server"},
            {"message": "How are you?", "user": "server"},
            None
        ]
        mock_call.read = AsyncMock(side_effect=chat_responses)
        
        request = GrpcRequest(
            service="chat.ChatService",
            method="Chat"
        )
        
        async with GrpcBidirectionalStream(call=mock_call, request=request) as stream:
            # Send initial message
            await stream.send({"message": "Hi there!", "user": "client"})
            
            # Receive and respond to messages
            conversation = []
            async for message in stream:
                conversation.append(message)
                if len(conversation) >= 2:  # Stop after receiving 2 messages
                    break
            
            # Close write stream
            await stream.close_write()
            
            assert len(conversation) == 2
            assert conversation[0]["message"] == "Hello!"
            assert conversation[1]["message"] == "How are you?"
        
        # Verify interactions
        mock_call.write.assert_called_once()
        mock_call.done_writing.assert_called_once()
        mock_call.cancel.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_stream_error_handling(self):
        """Test error handling in streams."""
        mock_call = Mock()
        mock_call.cancel = Mock()
        mock_call.cancelled = Mock(return_value=False)
        mock_call.done = Mock(return_value=False)
        
        # Simulate error during read
        error = grpc.RpcError("Connection lost")
        mock_call.read = AsyncMock(side_effect=error)
        
        request = GrpcRequest(
            service="test.Service",
            method="ErrorStream"
        )
        
        stream = GrpcClientStream(call=mock_call, request=request)
        
        with pytest.raises(grpc.RpcError, match="Connection lost"):
            async for message in stream:
                pass
    
    @pytest.mark.asyncio
    async def test_stream_timeout_handling(self):
        """Test timeout handling in streams."""
        mock_call = Mock()
        mock_call.cancel = Mock()
        mock_call.cancelled = Mock(return_value=False)
        mock_call.done = Mock(return_value=False)
        
        # Simulate timeout
        timeout_error = asyncio.TimeoutError("Operation timed out")
        mock_call.read = AsyncMock(side_effect=timeout_error)
        
        request = GrpcRequest(
            service="test.Service",
            method="SlowStream"
        )
        
        stream = GrpcClientStream(call=mock_call, request=request)
        
        with pytest.raises(asyncio.TimeoutError):
            await stream.receive()


if __name__ == "__main__":
    pytest.main([__file__])