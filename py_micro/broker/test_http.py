"""Tests for HTTP broker implementation.

This module provides tests for the HTTP broker that correspond
to the go-micro http_test.go file.
"""

import pytest
import asyncio
import uuid
from typing import Dict, Any, List
from unittest.mock import Mock, AsyncMock

from ..broker import Message, Event
from .http import new_http_broker


class MockRegistry:
    """Mock registry for testing HTTP broker."""
    
    def __init__(self):
        self.services = {
            "foo": [
                {
                    "name": "foo",
                    "version": "1.0.0",
                    "nodes": [
                        {
                            "id": "foo-1.0.0-123",
                            "address": "localhost:9999",
                        },
                        {
                            "id": "foo-1.0.0-321",
                            "address": "localhost:9999",
                        },
                    ],
                },
                {
                    "name": "foo",
                    "version": "1.0.1",
                    "nodes": [
                        {
                            "id": "foo-1.0.1-321",
                            "address": "localhost:6666",
                        },
                    ],
                },
                {
                    "name": "foo",
                    "version": "1.0.3",
                    "nodes": [
                        {
                            "id": "foo-1.0.3-345",
                            "address": "localhost:8888",
                        },
                    ],
                },
            ],
        }
    
    async def get_service(self, name: str) -> List[Dict[str, Any]]:
        """Get service by name."""
        return self.services.get(name, [])
    
    async def list_services(self) -> List[str]:
        """List all service names."""
        return list(self.services.keys())


class TestHTTPBroker:
    """Test cases for HTTP broker."""
    
    def new_test_registry(self) -> MockRegistry:
        """Create a new test registry."""
        return MockRegistry()
    
    @pytest.mark.asyncio
    async def test_http_broker_basic(self):
        """Test basic HTTP broker functionality."""
        registry = self.new_test_registry()
        b = new_http_broker(registry=registry)
        
        # Test init and connect
        await b.init()
        await b.connect()
        
        topic = str(uuid.uuid4())
        received_messages = []
        
        async def handler(event: Event) -> None:
            """Message handler for testing."""
            received_messages.append(event.message())
        
        # Test subscribe
        sub = await b.subscribe(topic, handler)
        
        # Test publish
        message = Message(
            header={
                "Content-Type": "application/json",
            },
            body=b'{"message": "Hello World"}'
        )
        
        await b.publish(topic, message)
        
        # Give some time for message processing
        await asyncio.sleep(0.1)
        
        # Verify message was received
        assert len(received_messages) == 1
        assert received_messages[0].header["Content-Type"] == "application/json"
        assert received_messages[0].body == b'{"message": "Hello World"}'
        
        # Test unsubscribe
        await sub.unsubscribe()
        
        # Test disconnect
        await b.disconnect()
    
    @pytest.mark.asyncio
    async def test_http_broker_multiple_messages(self):
        """Test HTTP broker with multiple messages."""
        registry = self.new_test_registry()
        b = new_http_broker(registry=registry)
        
        await b.init()
        await b.connect()
        
        topic = str(uuid.uuid4())
        count = 10
        received_messages = []
        
        async def handler(event: Event) -> None:
            received_messages.append(event.message())
        
        sub = await b.subscribe(topic, handler)
        
        # Publish multiple messages
        for i in range(count):
            message = Message(
                header={
                    "Content-Type": "application/json",
                    "id": str(i),
                },
                body=f'{{"message": "Hello World {i}"}}'.encode()
            )
            await b.publish(topic, message)
        
        # Give some time for message processing
        await asyncio.sleep(0.2)
        
        # Verify all messages were received
        assert len(received_messages) == count
        
        for i, msg in enumerate(received_messages):
            assert msg.header["Content-Type"] == "application/json"
            assert msg.header["id"] == str(i)
            assert f"Hello World {i}".encode() in msg.body
        
        await sub.unsubscribe()
        await b.disconnect()
    
    @pytest.mark.asyncio
    async def test_http_broker_concurrent_subscribers(self):
        """Test HTTP broker with concurrent subscribers."""
        registry = self.new_test_registry()
        b = new_http_broker(registry=registry)
        
        await b.init()
        await b.connect()
        
        topic = str(uuid.uuid4())
        subscriber_count = 5
        message_count = 10
        received_counts = [0] * subscriber_count
        
        async def create_handler(index: int):
            async def handler(event: Event) -> None:
                received_counts[index] += 1
            return handler
        
        # Create multiple subscribers
        subscribers = []
        for i in range(subscriber_count):
            handler = await create_handler(i)
            sub = await b.subscribe(topic, handler)
            subscribers.append(sub)
        
        # Publish messages
        for i in range(message_count):
            message = Message(
                header={"id": str(i)},
                body=f"message {i}".encode()
            )
            await b.publish(topic, message)
        
        # Give some time for message processing
        await asyncio.sleep(0.3)
        
        # Each subscriber should receive all messages
        for count in received_counts:
            assert count == message_count
        
        # Cleanup
        for sub in subscribers:
            await sub.unsubscribe()
        await b.disconnect()
    
    @pytest.mark.asyncio
    async def test_http_broker_concurrent_publishers(self):
        """Test HTTP broker with concurrent publishers."""
        registry = self.new_test_registry()
        b = new_http_broker(registry=registry)
        
        await b.init()
        await b.connect()
        
        topic = str(uuid.uuid4())
        publisher_count = 5
        messages_per_publisher = 10
        received_messages = []
        
        async def handler(event: Event) -> None:
            received_messages.append(event.message())
        
        sub = await b.subscribe(topic, handler)
        
        async def publisher_task(publisher_id: int):
            """Task for concurrent publishing."""
            for i in range(messages_per_publisher):
                message = Message(
                    header={
                        "publisher_id": str(publisher_id),
                        "message_id": str(i),
                    },
                    body=f"message from publisher {publisher_id}, msg {i}".encode()
                )
                await b.publish(topic, message)
        
        # Run publishers concurrently
        tasks = [publisher_task(i) for i in range(publisher_count)]
        await asyncio.gather(*tasks)
        
        # Give some time for message processing
        await asyncio.sleep(0.3)
        
        # Should receive all messages
        expected_total = publisher_count * messages_per_publisher
        assert len(received_messages) == expected_total
        
        # Verify messages from all publishers
        publisher_ids = set()
        for msg in received_messages:
            publisher_ids.add(msg.header["publisher_id"])
        
        assert len(publisher_ids) == publisher_count
        
        await sub.unsubscribe()
        await b.disconnect()
    
    @pytest.mark.asyncio
    async def test_http_broker_options(self):
        """Test HTTP broker options."""
        registry = self.new_test_registry()
        b = new_http_broker(
            registry=registry,
            addrs=["localhost:8080"],
        )
        
        # Test basic properties
        assert b.string() == "http"
        
        # Test options
        opts = b.options()
        assert opts is not None
        assert opts.addrs == ["localhost:8080"]
        assert opts.registry == registry
    
    @pytest.mark.asyncio
    async def test_http_broker_address(self):
        """Test HTTP broker address functionality."""
        registry = self.new_test_registry()
        b = new_http_broker(
            registry=registry,
            addrs=["localhost:8080"],
        )
        
        await b.init()
        await b.connect()
        
        # Test address
        address = b.address()
        assert address != ""
        assert "localhost" in address or "127.0.0.1" in address
        
        await b.disconnect()
    
    @pytest.mark.asyncio
    async def test_http_broker_error_handling(self):
        """Test HTTP broker error handling."""
        registry = self.new_test_registry()
        b = new_http_broker(registry=registry)
        
        # Test publishing without connecting
        message = Message(header={}, body=b"test")
        
        # Should handle gracefully (may succeed or fail depending on implementation)
        try:
            await b.publish("test", message)
        except Exception:
            pass  # Expected for some implementations
        
        # Test subscribing without connecting
        async def handler(event: Event) -> None:
            pass
        
        try:
            sub = await b.subscribe("test", handler)
            await sub.unsubscribe()
        except Exception:
            pass  # Expected for some implementations
    
    @pytest.mark.asyncio
    async def test_http_broker_different_topics(self):
        """Test HTTP broker with different topics."""
        registry = self.new_test_registry()
        b = new_http_broker(registry=registry)
        
        await b.init()
        await b.connect()
        
        topic1 = str(uuid.uuid4())
        topic2 = str(uuid.uuid4())
        received_topics = []
        
        async def handler(event: Event) -> None:
            received_topics.append(event.topic())
        
        # Subscribe to both topics
        sub1 = await b.subscribe(topic1, handler)
        sub2 = await b.subscribe(topic2, handler)
        
        # Publish to different topics
        message1 = Message(header={}, body=b"message1")
        message2 = Message(header={}, body=b"message2")
        
        await b.publish(topic1, message1)
        await b.publish(topic2, message2)
        
        # Give some time for message processing
        await asyncio.sleep(0.2)
        
        # Should receive messages from both topics
        assert len(received_topics) == 2
        assert topic1 in received_topics
        assert topic2 in received_topics
        
        # Cleanup
        await sub1.unsubscribe()
        await sub2.unsubscribe()
        await b.disconnect()


if __name__ == "__main__":
    pytest.main([__file__])