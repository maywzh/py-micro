"""Tests for gRPC client implementation.

This module contains unit tests for the gRPC client functionality,
testing the core gRPC client operations and features.
"""

import pytest
import asyncio
import grpc
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from typing import Any, Dict, List

from py_micro.client.grpc_client import (
    BaseGrpcClient, GrpcClient, new_grpc_client
)
from py_micro.client.grpc_options import (
    GrpcClientOptions, GrpcCallOptions, GrpcChannelOptions,
    GrpcTLSConfig, GrpcRetryConfig, GrpcSecurity
)
from py_micro.client.grpc_request import GrpcRequest, GrpcStreamRequest
from py_micro.client.grpc_response import GrpcResponse, GrpcErrorResponse
from py_micro.client.grpc_error import GrpcError, GrpcErrorCode
from py_micro.client.grpc_codec import JsonGrpcCodec
from py_micro.context import Context
from py_micro.registry import Registry


class TestBaseGrpcClient:
    """Test cases for BaseGrpcClient."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.options = GrpcClientOptions(
            address="localhost:8080",
            default_timeout=30.0
        )
        self.registry = Mock(spec=Registry)
        self.client = BaseGrpcClient(options=self.options, registry=self.registry)
    
    def test_init(self):
        """Test client initialization."""
        assert self.client.options == self.options
        assert self.client.registry == self.registry
        assert self.client.channels == {}
        assert self.client.stubs == {}
    
    def test_init_with_defaults(self):
        """Test client initialization with default values."""
        client = BaseGrpcClient()
        assert client.options is not None
        assert client.registry is None
        assert isinstance(client.options, GrpcClientOptions)
    
    def test_get_service_address_with_registry(self):
        """Test service address resolution with registry."""
        service = "test.service"
        expected_address = "192.168.1.100:8080"
        
        # Mock registry response
        mock_node = Mock()
        mock_node.address = expected_address
        self.registry.get_service.return_value = [mock_node]
        
        address = self.client._get_service_address(service)
        assert address == expected_address
        self.registry.get_service.assert_called_once_with(service)
    
    def test_get_service_address_with_options(self):
        """Test service address resolution from options."""
        service = "test.service"
        expected_address = "localhost:8080"
        
        # No registry, should use options address
        client = BaseGrpcClient(options=self.options)
        address = client._get_service_address(service)
        assert address == expected_address
    
    def test_get_service_address_no_registry_no_address(self):
        """Test service address resolution failure."""
        service = "test.service"
        options = GrpcClientOptions()  # No address set
        client = BaseGrpcClient(options=options)
        
        with pytest.raises(ValueError, match="No address configured"):
            client._get_service_address(service)
    
    @patch('grpc.aio.insecure_channel')
    def test_get_channel_insecure(self, mock_insecure_channel):
        """Test getting insecure gRPC channel."""
        address = "localhost:8080"
        mock_channel = Mock()
        mock_insecure_channel.return_value = mock_channel
        
        channel = self.client._get_channel(address)
        
        assert channel == mock_channel
        assert self.client.channels[address] == mock_channel
        mock_insecure_channel.assert_called_once_with(
            address,
            options=self.options.get_channel_options()
        )
    
    @patch('grpc.aio.secure_channel')
    def test_get_channel_secure(self, mock_secure_channel):
        """Test getting secure gRPC channel."""
        address = "localhost:8080"
        mock_channel = Mock()
        mock_secure_channel.return_value = mock_channel
        
        # Configure for secure connection
        tls_config = GrpcTLSConfig()
        options = GrpcClientOptions(
            address=address,
            security=GrpcSecurity.TLS,
            tls_config=tls_config
        )
        client = BaseGrpcClient(options=options)
        
        channel = client._get_channel(address)
        
        assert channel == mock_channel
        assert client.channels[address] == mock_channel
        mock_secure_channel.assert_called_once()
    
    def test_get_channel_cached(self):
        """Test channel caching."""
        address = "localhost:8080"
        mock_channel = Mock()
        
        # Pre-populate cache
        self.client.channels[address] = mock_channel
        
        channel = self.client._get_channel(address)
        assert channel == mock_channel
    
    def test_create_stub(self):
        """Test gRPC stub creation."""
        channel = Mock()
        service = "test.Service"
        
        with patch('py_micro.client.grpc_client.grpc') as mock_grpc:
            mock_stub_class = Mock()
            mock_grpc.aio.UnaryUnaryMultiCallable = mock_stub_class
            
            stub = self.client._create_stub(channel, service)
            
            assert stub is not None
            assert self.client.stubs[(channel, service)] == stub
    
    def test_create_stub_cached(self):
        """Test stub caching."""
        channel = Mock()
        service = "test.Service"
        mock_stub = Mock()
        
        # Pre-populate cache
        self.client.stubs[(channel, service)] = mock_stub
        
        stub = self.client._create_stub(channel, service)
        assert stub == mock_stub
    
    def test_prepare_request(self):
        """Test request preparation."""
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            body={"key": "value"}
        )
        
        prepared = self.client._prepare_request(request)
        
        assert prepared is not None
        # The exact format depends on the codec implementation
    
    def test_prepare_metadata(self):
        """Test metadata preparation."""
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            headers={"custom-header": "value"}
        )
        
        metadata = self.client._prepare_metadata(request)
        
        assert isinstance(metadata, list)
        assert len(metadata) > 0
        # Should include default metadata plus custom headers
    
    def test_convert_response_success(self):
        """Test successful response conversion."""
        mock_grpc_response = Mock()
        mock_grpc_response.code.return_value = grpc.StatusCode.OK
        mock_grpc_response.details.return_value = ""
        mock_grpc_response.initial_metadata.return_value = []
        mock_grpc_response.trailing_metadata.return_value = []
        
        response_data = {"result": "success"}
        
        response = self.client._convert_response(mock_grpc_response, response_data)
        
        assert isinstance(response, GrpcResponse)
        assert response.is_success()
        assert not response.is_error()
    
    def test_convert_response_error(self):
        """Test error response conversion."""
        mock_grpc_response = Mock()
        mock_grpc_response.code.return_value = grpc.StatusCode.NOT_FOUND
        mock_grpc_response.details.return_value = "Service not found"
        mock_grpc_response.initial_metadata.return_value = []
        mock_grpc_response.trailing_metadata.return_value = []
        
        response = self.client._convert_response(mock_grpc_response, None)
        
        assert isinstance(response, GrpcErrorResponse)
        assert not response.is_success()
        assert response.is_error()
        assert response.grpc_code == grpc.StatusCode.NOT_FOUND
    
    @pytest.mark.asyncio
    async def test_call_success(self):
        """Test successful gRPC call."""
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            body={"input": "test"}
        )
        
        # Mock the entire call chain
        with patch.object(self.client, '_get_service_address') as mock_get_addr, \
             patch.object(self.client, '_get_channel') as mock_get_channel, \
             patch.object(self.client, '_create_stub') as mock_create_stub, \
             patch.object(self.client, '_prepare_request') as mock_prepare_req, \
             patch.object(self.client, '_prepare_metadata') as mock_prepare_meta, \
             patch.object(self.client, '_convert_response') as mock_convert_resp:
            
            # Setup mocks
            mock_get_addr.return_value = "localhost:8080"
            mock_channel = AsyncMock()
            mock_get_channel.return_value = mock_channel
            
            mock_stub = AsyncMock()
            mock_create_stub.return_value = mock_stub
            
            mock_prepare_req.return_value = {"input": "test"}
            mock_prepare_meta.return_value = []
            
            mock_grpc_response = AsyncMock()
            mock_grpc_response.code.return_value = grpc.StatusCode.OK
            mock_stub.unary_unary.return_value = mock_grpc_response
            
            expected_response = GrpcResponse(
                status_code=200,
                body={"result": "success"}
            )
            mock_convert_resp.return_value = expected_response
            
            # Execute call
            response = await self.client.call(Context(), request)
            
            # Verify response
            assert response == expected_response
            
            # Verify call chain
            mock_get_addr.assert_called_once_with(request.service)
            mock_get_channel.assert_called_once_with("localhost:8080")
            mock_create_stub.assert_called_once()
            mock_prepare_req.assert_called_once_with(request)
            mock_prepare_meta.assert_called_once_with(request)
    
    @pytest.mark.asyncio
    async def test_call_with_timeout(self):
        """Test gRPC call with timeout."""
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            body={"input": "test"},
            timeout=5.0
        )
        
        with patch.object(self.client, '_get_service_address') as mock_get_addr:
            mock_get_addr.side_effect = asyncio.TimeoutError()
            
            with pytest.raises(asyncio.TimeoutError):
                await self.client.call(Context(), request)
    
    @pytest.mark.asyncio
    async def test_stream(self):
        """Test gRPC streaming."""
        request = GrpcStreamRequest(
            service="test.Service",
            method="StreamMethod",
            body={"input": "test"}
        )
        
        # Mock streaming response
        mock_stream = AsyncMock()
        
        with patch.object(self.client, '_get_service_address') as mock_get_addr, \
             patch.object(self.client, '_get_channel') as mock_get_channel, \
             patch.object(self.client, '_create_stub') as mock_create_stub:
            
            mock_get_addr.return_value = "localhost:8080"
            mock_get_channel.return_value = AsyncMock()
            mock_create_stub.return_value = mock_stream
            
            stream = await self.client.stream(Context(), request)
            
            assert stream is not None
    
    @pytest.mark.asyncio
    async def test_close(self):
        """Test client cleanup."""
        # Add some channels to close
        mock_channel1 = AsyncMock()
        mock_channel2 = AsyncMock()
        
        self.client.channels["addr1"] = mock_channel1
        self.client.channels["addr2"] = mock_channel2
        
        await self.client.close()
        
        # Verify channels were closed
        mock_channel1.close.assert_called_once()
        mock_channel2.close.assert_called_once()
        
        # Verify cleanup
        assert len(self.client.channels) == 0
        assert len(self.client.stubs) == 0


class TestGrpcClient:
    """Test cases for GrpcClient."""
    
    def test_init(self):
        """Test GrpcClient initialization."""
        options = GrpcClientOptions(address="localhost:8080")
        registry = Mock(spec=Registry)
        
        client = GrpcClient(options=options, registry=registry)
        
        assert isinstance(client, BaseGrpcClient)
        assert client.options == options
        assert client.registry == registry
    
    def test_init_with_defaults(self):
        """Test GrpcClient initialization with defaults."""
        client = GrpcClient()
        
        assert isinstance(client, BaseGrpcClient)
        assert client.options is not None
        assert client.registry is None


class TestNewGrpcClient:
    """Test cases for new_grpc_client factory function."""
    
    def test_new_grpc_client_with_options(self):
        """Test factory function with options."""
        options = GrpcClientOptions(address="localhost:8080")
        registry = Mock(spec=Registry)
        
        client = new_grpc_client(options=options, registry=registry)
        
        assert isinstance(client, GrpcClient)
        assert client.options == options
        assert client.registry == registry
    
    def test_new_grpc_client_with_defaults(self):
        """Test factory function with defaults."""
        client = new_grpc_client()
        
        assert isinstance(client, GrpcClient)
        assert client.options is not None
        assert client.registry is None
    
    def test_new_grpc_client_with_kwargs(self):
        """Test factory function with keyword arguments."""
        client = new_grpc_client(
            address="localhost:9090",
            timeout=60.0,
            enable_pool=False
        )
        
        assert isinstance(client, GrpcClient)
        assert client.options.address == "localhost:9090"
        assert client.options.default_timeout == 60.0
        assert client.options.enable_pool is False


class TestGrpcClientIntegration:
    """Integration tests for gRPC client."""
    
    @pytest.mark.asyncio
    async def test_full_call_flow(self):
        """Test complete call flow integration."""
        # This would require a real gRPC server for full integration testing
        # For now, we'll test the flow with mocks
        
        options = GrpcClientOptions(
            address="localhost:8080",
            default_timeout=30.0
        )
        client = GrpcClient(options=options)
        
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            body={"message": "hello"}
        )
        
        # Mock the gRPC infrastructure
        with patch('grpc.aio.insecure_channel') as mock_channel_func:
            mock_channel = AsyncMock()
            mock_channel_func.return_value = mock_channel
            
            # Mock the stub and call
            with patch.object(client, '_create_stub') as mock_create_stub:
                mock_stub = AsyncMock()
                mock_response = AsyncMock()
                mock_response.code.return_value = grpc.StatusCode.OK
                mock_response.details.return_value = ""
                mock_response.initial_metadata.return_value = []
                mock_response.trailing_metadata.return_value = []
                
                mock_stub.unary_unary.return_value = mock_response
                mock_create_stub.return_value = mock_stub
                
                # Execute the call
                response = await client.call(Context(), request)
                
                # Verify the response
                assert response is not None
                assert isinstance(response, (GrpcResponse, GrpcErrorResponse))
        
        # Cleanup
        await client.close()


if __name__ == "__main__":
    pytest.main([__file__])