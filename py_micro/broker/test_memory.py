"""Tests for memory broker implementation.

This module provides tests for the memory broker that correspond
to the go-micro memory_test.go file.
"""

import pytest
import asyncio
from typing import Dict, Any

from ..broker import Message, Event
from .memory import new_memory_broker


class TestMemoryBroker:
    """Test cases for memory broker."""
    
    @pytest.mark.asyncio
    async def test_memory_broker(self):
        """Test basic memory broker functionality."""
        b = new_memory_broker()
        
        # Test connect
        await b.connect()
        
        topic = "test"
        count = 10
        received_messages = []
        
        async def handler(event: Event) -> None:
            """Message handler for testing."""
            received_messages.append(event.message())
        
        # Test subscribe
        sub = await b.subscribe(topic, handler)
        
        # Test publish
        for i in range(count):
            message = Message(
                header={
                    "foo": "bar",
                    "id": str(i),
                },
                body=b"hello world"
            )
            
            await b.publish(topic, message)
        
        # Give some time for message processing
        await asyncio.sleep(0.1)
        
        # Verify messages were received
        assert len(received_messages) == count
        
        for i, msg in enumerate(received_messages):
            assert msg.header["foo"] == "bar"
            assert msg.header["id"] == str(i)
            assert msg.body == b"hello world"
        
        # Test unsubscribe
        await sub.unsubscribe()
        
        # Test disconnect
        await b.disconnect()
    
    @pytest.mark.asyncio
    async def test_memory_broker_multiple_subscribers(self):
        """Test memory broker with multiple subscribers."""
        b = new_memory_broker()
        await b.connect()
        
        topic = "test_multi"
        received_count = [0, 0]  # Track messages for each subscriber
        
        async def handler1(event: Event) -> None:
            received_count[0] += 1
        
        async def handler2(event: Event) -> None:
            received_count[1] += 1
        
        # Subscribe with two handlers
        sub1 = await b.subscribe(topic, handler1)
        sub2 = await b.subscribe(topic, handler2)
        
        # Publish a message
        message = Message(
            header={"test": "multi"},
            body=b"test message"
        )
        await b.publish(topic, message)
        
        # Give some time for message processing
        await asyncio.sleep(0.1)
        
        # Both subscribers should receive the message
        assert received_count[0] == 1
        assert received_count[1] == 1
        
        # Cleanup
        await sub1.unsubscribe()
        await sub2.unsubscribe()
        await b.disconnect()
    
    @pytest.mark.asyncio
    async def test_memory_broker_different_topics(self):
        """Test memory broker with different topics."""
        b = new_memory_broker()
        await b.connect()
        
        topic1 = "topic1"
        topic2 = "topic2"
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
        await asyncio.sleep(0.1)
        
        # Should receive messages from both topics
        assert len(received_topics) == 2
        assert topic1 in received_topics
        assert topic2 in received_topics
        
        # Cleanup
        await sub1.unsubscribe()
        await sub2.unsubscribe()
        await b.disconnect()
    
    @pytest.mark.asyncio
    async def test_memory_broker_options(self):
        """Test memory broker with options."""
        # Test broker creation with options
        b = new_memory_broker()
        
        # Test basic properties
        assert b.string() == "memory"
        
        # Test address (should be empty for memory broker)
        assert b.address() == ""
        
        # Test options
        opts = b.options()
        assert opts is not None
    
    @pytest.mark.asyncio
    async def test_memory_broker_error_handling(self):
        """Test memory broker error handling."""
        b = new_memory_broker()
        
        # Test publishing without connecting (should work for memory broker)
        message = Message(header={}, body=b"test")
        await b.publish("test", message)
        
        # Test subscribing without connecting (should work for memory broker)
        async def handler(event: Event) -> None:
            pass
        
        sub = await b.subscribe("test", handler)
        await sub.unsubscribe()
    
    @pytest.mark.asyncio
    async def test_memory_broker_concurrent_access(self):
        """Test memory broker with concurrent access."""
        b = new_memory_broker()
        await b.connect()
        
        topic = "concurrent_test"
        message_count = 100
        received_count = [0]
        
        async def handler(event: Event) -> None:
            received_count[0] += 1
        
        sub = await b.subscribe(topic, handler)
        
        # Publish messages concurrently
        async def publish_messages():
            for i in range(message_count):
                message = Message(
                    header={"id": str(i)},
                    body=f"message {i}".encode()
                )
                await b.publish(topic, message)
        
        # Run multiple publishers concurrently
        await asyncio.gather(
            publish_messages(),
            publish_messages(),
        )
        
        # Give some time for message processing
        await asyncio.sleep(0.2)
        
        # Should receive all messages
        assert received_count[0] == message_count * 2
        
        # Cleanup
        await sub.unsubscribe()
        await b.disconnect()


if __name__ == "__main__":
    pytest.main([__file__])