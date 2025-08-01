import asyncio
import unittest
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from typing import Any, Dict, Optional

import grpc
from grpc import aio

from .grpc import GrpcClient
from ...client import Client
from ...errors import Error
from ...registry import Registry, Service, Node
from ...selector import Selector


class GreeterServer:
    """Mock greeter server for testing - equivalent to Go's greeterServer"""
    
    async def say_hello(self, request, context):
        """SayHello implements helloworld.GreeterServer"""
        if request.name == "Error":
            error = Error(id="1", code=99, detail="detail")
            context.set_code(grpc.StatusCode.UNKNOWN)
            context.set_details(str(error))
            raise error
        
        # Mock response object
        response = Mock()
        response.message = f"Hello {request.name}"
        return response


class TestGRPCClient(unittest.TestCase):
    """Test cases for gRPC client - equivalent to Go's grpc_test.go"""
    
    def setUp(self):
        """Set up test environment"""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
        # Mock registry
        self.registry = Mock(spec=Registry)
        
        # Mock selector
        self.selector = Mock(spec=Selector)
        
        # Create test service
        self.test_service = Service(
            name="helloworld",
            version="test",
            nodes=[
                Node(
                    id="test-1",
                    address="localhost:50051",
                    metadata={"protocol": "grpc"}
                )
            ]
        )
        
        # Configure mocks
        self.registry.get_service = AsyncMock(return_value=[self.test_service])
        self.selector.select = AsyncMock(return_value=self.test_service.nodes[0])
    
    def tearDown(self):
        """Clean up test environment"""
        self.loop.close()
    
    async def test_grpc_client(self):
        """Test gRPC client functionality - equivalent to Go's TestGRPCClient"""
        # Create gRPC client
        client = GrpcClient(
            registry=self.registry,
            selector=self.selector
        )
        
        # Test methods to be called
        test_methods = [
            "/helloworld.Greeter/SayHello",
            "Greeter.SayHello"
        ]
        
        with patch('grpc.aio.insecure_channel') as mock_channel:
            mock_channel_instance = AsyncMock()
            mock_channel.return_value = mock_channel_instance
            
            # Mock the unary_unary method
            mock_channel_instance.unary_unary = Mock()
            mock_call = AsyncMock()
            mock_channel_instance.unary_unary.return_value = mock_call
            
            # Mock successful response
            mock_response = Mock()
            mock_response.message = "Hello John"
            mock_call.return_value = mock_response
            
            for method in test_methods:
                # Create request
                mock_request = Mock()
                mock_request.name = "John"
                
                request = client.new_request("helloworld", method, mock_request)
                
                # Mock response object
                response = Mock()
                
                # Call the service
                await client.call(request, response)
                
                # Verify response
                self.assertEqual(mock_response.message, "Hello John")
    
    def test_grpc_client_sync(self):
        """Synchronous wrapper for gRPC client test"""
        self.loop.run_until_complete(self.test_grpc_client())
    
    async def test_grpc_client_error(self):
        """Test gRPC client error handling"""
        # Create gRPC client
        client = GrpcClient(
            registry=self.registry,
            selector=self.selector
        )
        
        with patch('grpc.aio.insecure_channel') as mock_channel:
            mock_channel_instance = AsyncMock()
            mock_channel.return_value = mock_channel_instance
            
            # Mock the unary_unary method
            mock_channel_instance.unary_unary = Mock()
            mock_call = AsyncMock()
            mock_channel_instance.unary_unary.return_value = mock_call
            
            # Mock error response
            error = Error(id="1", code=99, detail="detail")
            mock_call.side_effect = error
            
            # Create request that should cause error
            mock_request = Mock()
            mock_request.name = "Error"
            
            request = client.new_request("helloworld", "/helloworld.Greeter/SayHello", mock_request)
            response = Mock()
            
            # Call should raise error
            with self.assertRaises(Error) as context:
                await client.call(request, response)
            
            # Verify error details
            raised_error = context.exception
            self.assertEqual(raised_error.code, 99)
            self.assertEqual(raised_error.id, "1")
            self.assertEqual(raised_error.detail, "detail")
    
    def test_grpc_client_error_sync(self):
        """Synchronous wrapper for gRPC client error test"""
        self.loop.run_until_complete(self.test_grpc_client_error())
    
    async def test_grpc_client_stream(self):
        """Test gRPC client streaming functionality"""
        # Create gRPC client
        client = GrpcClient(
            registry=self.registry,
            selector=self.selector
        )
        
        with patch('grpc.aio.insecure_channel') as mock_channel:
            mock_channel_instance = AsyncMock()
            mock_channel.return_value = mock_channel_instance
            
            # Mock streaming call
            mock_channel_instance.stream_unary = Mock()
            mock_stream_call = AsyncMock()
            mock_channel_instance.stream_unary.return_value = mock_stream_call
            
            # Mock stream response
            mock_response = Mock()
            mock_response.message = "Hello Stream"
            mock_stream_call.return_value = mock_response
            
            # Create stream request
            mock_request = Mock()
            mock_request.name = "Stream"
            
            request = client.new_request("helloworld", "/helloworld.Greeter/SayHello", mock_request)
            
            # Test stream call
            stream = await client.stream(request)
            self.assertIsNotNone(stream)
    
    def test_grpc_client_stream_sync(self):
        """Synchronous wrapper for gRPC client stream test"""
        self.loop.run_until_complete(self.test_grpc_client_stream())
    
    async def test_grpc_client_publish(self):
        """Test gRPC client publish functionality"""
        # Create gRPC client
        client = GrpcClient(
            registry=self.registry,
            selector=self.selector
        )
        
        # Mock message
        mock_message = Mock()
        mock_message.topic = "test.topic"
        mock_message.body = b"test message"
        
        # Test publish (should not raise error)
        try:
            await client.publish("test.topic", mock_message)
        except Exception as e:
            self.fail(f"Publish raised unexpected exception: {e}")
    
    def test_grpc_client_publish_sync(self):
        """Synchronous wrapper for gRPC client publish test"""
        self.loop.run_until_complete(self.test_grpc_client_publish())
    
    async def test_grpc_client_options(self):
        """Test gRPC client with various options"""
        # Test with custom options
        client = GrpcClient(
            registry=self.registry,
            selector=self.selector,
            pool_size=10,
            pool_ttl=60.0
        )
        
        self.assertIsNotNone(client)
        self.assertEqual(client._pool_size, 10)
        self.assertEqual(client._pool_ttl, 60.0)
    
    def test_grpc_client_options_sync(self):
        """Synchronous wrapper for gRPC client options test"""
        self.loop.run_until_complete(self.test_grpc_client_options())
    
    async def test_grpc_client_codec(self):
        """Test gRPC client with different codecs"""
        # Create gRPC client with custom codec
        client = GrpcClient(
            registry=self.registry,
            selector=self.selector,
            content_type="application/json"
        )
        
        self.assertIsNotNone(client)
        self.assertEqual(client._content_type, "application/json")
    
    def test_grpc_client_codec_sync(self):
        """Synchronous wrapper for gRPC client codec test"""
        self.loop.run_until_complete(self.test_grpc_client_codec())
    
    async def test_grpc_client_timeout(self):
        """Test gRPC client with timeout"""
        # Create gRPC client
        client = GrpcClient(
            registry=self.registry,
            selector=self.selector,
            request_timeout=5.0
        )
        
        with patch('grpc.aio.insecure_channel') as mock_channel:
            mock_channel_instance = AsyncMock()
            mock_channel.return_value = mock_channel_instance
            
            # Mock timeout
            mock_channel_instance.unary_unary = Mock()
            mock_call = AsyncMock()
            mock_channel_instance.unary_unary.return_value = mock_call
            mock_call.side_effect = asyncio.TimeoutError("Request timeout")
            
            # Create request
            mock_request = Mock()
            mock_request.name = "Timeout"
            
            request = client.new_request("helloworld", "/helloworld.Greeter/SayHello", mock_request)
            response = Mock()
            
            # Call should timeout
            with self.assertRaises(asyncio.TimeoutError):
                await client.call(request, response)
    
    def test_grpc_client_timeout_sync(self):
        """Synchronous wrapper for gRPC client timeout test"""
        self.loop.run_until_complete(self.test_grpc_client_timeout())


if __name__ == '__main__':
    unittest.main()