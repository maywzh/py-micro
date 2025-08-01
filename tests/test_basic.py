#!/usr/bin/env python3
"""Basic tests for py-micro functionality."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock

from py_micro.service import Service
from py_micro.client import Client, get_client
from py_micro.server import Server
from py_micro.registry import MemoryRegistry, get_registry
from py_micro.broker import MemoryBroker, get_broker
from py_micro.transport import TCPTransport, get_transport
from py_micro.selector import RandomSelector, get_selector
from py_micro.codec import JSONCodec


class TestService:
    """Test service functionality."""
    
    @pytest.mark.asyncio
    async def test_service_creation(self):
        """Test service creation."""
        service = Service(
            name="test-service",
            version="1.0.0",
            address="localhost:8001"
        )
        
        assert service.name == "test-service"
        assert service.version == "1.0.0"
        assert service.address == "localhost:8001"
    
    @pytest.mark.asyncio
    async def test_service_handler_registration(self):
        """Test handler registration."""
        service = Service(
            name="test-service",
            version="1.0.0",
            address="localhost:8001"
        )
        
        async def test_handler(request):
            return {"result": "success"}
        
        service.server.handle("Test.Method", test_handler)
        
        # Verify handler is registered
        assert "Test.Method" in service.server._handlers


class TestClient:
    """Test client functionality."""
    
    @pytest.mark.asyncio
    async def test_client_creation(self):
        """Test client creation."""
        client = Client()
        await client.init()
        
        assert client is not None
        await client.close()
    
    @pytest.mark.asyncio
    async def test_get_client(self):
        """Test get_client function."""
        client = get_client()
        assert client is not None


class TestRegistry:
    """Test registry functionality."""
    
    @pytest.mark.asyncio
    async def test_memory_registry(self):
        """Test memory registry."""
        registry = MemoryRegistry()
        await registry.init()
        
        # Test service registration
        from py_micro.registry import Service, Node, Endpoint
        
        service = Service(
            name="test-service",
            version="1.0.0",
            nodes=[
                Node(
                    id="node-1",
                    address="localhost:8001",
                    metadata={}
                )
            ],
            endpoints=[
                Endpoint(
                    name="Test.Method",
                    request={"type": "object"},
                    response={"type": "object"},
                    metadata={}
                )
            ],
            metadata={}
        )
        
        await registry.register(service)
        
        # Test service retrieval
        services = await registry.get_service("test-service")
        assert len(services) == 1
        assert services[0].name == "test-service"
        
        # Test service deregistration
        await registry.deregister(service)
        services = await registry.get_service("test-service")
        assert len(services) == 0
    
    @pytest.mark.asyncio
    async def test_get_registry(self):
        """Test get_registry function."""
        registry = get_registry()
        assert registry is not None


class TestBroker:
    """Test broker functionality."""
    
    @pytest.mark.asyncio
    async def test_memory_broker(self):
        """Test memory broker."""
        broker = MemoryBroker()
        await broker.init()
        await broker.connect()
        
        # Test subscription and publishing
        received_messages = []
        
        async def handler(message):
            received_messages.append(message.body)
        
        await broker.subscribe("test.topic", handler)
        await broker.publish("test.topic", {"data": "test"})
        
        # Wait a bit for message processing
        await asyncio.sleep(0.1)
        
        assert len(received_messages) == 1
        assert received_messages[0] == {"data": "test"}
        
        await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_get_broker(self):
        """Test get_broker function."""
        broker = get_broker()
        assert broker is not None


class TestTransport:
    """Test transport functionality."""
    
    @pytest.mark.asyncio
    async def test_tcp_transport(self):
        """Test TCP transport."""
        transport = TCPTransport()
        await transport.init()
        
        assert transport.string() == "tcp"
    
    @pytest.mark.asyncio
    async def test_get_transport(self):
        """Test get_transport function."""
        transport = get_transport()
        assert transport is not None


class TestSelector:
    """Test selector functionality."""
    
    @pytest.mark.asyncio
    async def test_random_selector(self):
        """Test random selector."""
        from py_micro.registry import Node
        
        selector = RandomSelector()
        
        nodes = [
            Node(id="1", address="localhost:8001", metadata={}),
            Node(id="2", address="localhost:8002", metadata={}),
            Node(id="3", address="localhost:8003", metadata={}),
        ]
        
        selected = await selector.select(nodes)
        assert len(selected) >= 1
        assert all(node in nodes for node in selected)
    
    @pytest.mark.asyncio
    async def test_get_selector(self):
        """Test get_selector function."""
        selector = get_selector()
        assert selector is not None


class TestCodec:
    """Test codec functionality."""
    
    def test_json_codec(self):
        """Test JSON codec."""
        codec = JSONCodec()
        
        data = {"key": "value", "number": 42}
        
        # Test encoding
        encoded = codec.encode(data)
        assert isinstance(encoded, bytes)
        
        # Test decoding
        decoded = codec.decode(encoded)
        assert decoded == data
    
    def test_codec_string(self):
        """Test codec string representation."""
        codec = JSONCodec()
        assert codec.string() == "json"


if __name__ == "__main__":
    pytest.main([__file__])