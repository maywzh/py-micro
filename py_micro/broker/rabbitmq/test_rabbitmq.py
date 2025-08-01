"""Tests for RabbitMQ broker implementation.

This module provides tests for the RabbitMQ broker that correspond
to the go-micro rabbitmq_test.go file.
"""

import pytest
import asyncio
import json
import os
from datetime import datetime
from typing import Dict, Any, List
from unittest.mock import Mock, AsyncMock, patch

from ...broker import Message, Event, Options
from .rabbitmq import new_rabbitmq_broker
from .options import (
    exchange_type,
    exchange_name,
    durable_queue,
    delivery_mode,
    content_type,
    without_exchange,
    prefetch_count,
    publish_confirm,
    priority,
    correlation_id,
    expiration,
    message_id,
    timestamp,
    user_id,
    app_id,
    external_auth,
    ExchangeTypeFanout,
    ExchangeTypeDirect,
    ExchangeTypeTopic,
    ExchangeTypeHeaders,
)


class TestEvent:
    """Test event structure corresponding to go-micro's TestEvent."""
    
    def __init__(self, name: str = "", age: int = 0, time: datetime = None):
        self.name = name
        self.age = age
        self.time = time or datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "name": self.name,
            "age": self.age,
            "time": self.time.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TestEvent':
        """Create from dictionary."""
        time_str = data.get("time", "")
        time_obj = datetime.fromisoformat(time_str) if time_str else datetime.now()
        return cls(
            name=data.get("name", ""),
            age=data.get("age", 0),
            time=time_obj
        )


class Example:
    """Example handler class corresponding to go-micro's Example."""
    
    async def handler(self, event: Event) -> None:
        """Handler method corresponding to go-micro's Handler."""
        pass


class TestRabbitMQBroker:
    """Test cases for RabbitMQ broker functionality."""
    
    # Default RabbitMQ URL for testing
    DEFAULT_RABBIT_URL = "amqp://rabbitmq:rabbitmq@127.0.0.1:5672"
    
    def setup_method(self):
        """Setup method run before each test."""
        # Skip tests if TRAVIS environment variable is set
        if os.getenv("TRAVIS"):
            pytest.skip("Skipping RabbitMQ tests in Travis CI")
    
    @pytest.mark.asyncio
    async def test_durable(self):
        """Test durable queue functionality corresponding to go-micro's TestDurable."""
        # Create broker with durable queue options
        broker = new_rabbitmq_broker(
            durable_queue(),
        )
        
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connection = AsyncMock()
            mock_channel = AsyncMock()
            mock_queue = AsyncMock()
            mock_exchange = AsyncMock()
            
            mock_connect.return_value = mock_connection
            mock_connection.channel.return_value = mock_channel
            mock_channel.declare_queue.return_value = mock_queue
            mock_channel.declare_exchange.return_value = mock_exchange
            
            await broker.init()
            
            try:
                await broker.connect()
            except Exception as e:
                pytest.skip(f"Can't connect to broker, skip: {e}")
                return
            
            # Test subscription with durable queue
            topic = "topic"
            queue_name = "queue.default"
            
            received_events = []
            
            async def handler(event: Event) -> None:
                """Message handler for testing."""
                message = event.message()
                if message and message.body:
                    try:
                        data = json.loads(message.body.decode())
                        test_event = TestEvent.from_dict(data)
                        received_events.append(test_event)
                    except Exception:
                        pass
            
            # Subscribe to topic with queue
            sub = await broker.subscribe(
                topic,
                handler,
                queue=queue_name,
                disable_auto_ack=True
            )
            
            # Test publishing
            test_event = TestEvent(name="test", age=16)
            message = Message(
                header={"content-type": "application/json"},
                body=json.dumps(test_event.to_dict()).encode()
            )
            
            await broker.publish(topic, message)
            
            # Give some time for message processing
            await asyncio.sleep(0.1)
            
            # Cleanup
            await sub.unsubscribe()
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_without_exchange(self):
        """Test broker without exchange corresponding to go-micro's TestWithoutExchange."""
        broker = new_rabbitmq_broker(without_exchange())
        
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connection = AsyncMock()
            mock_channel = AsyncMock()
            mock_queue = AsyncMock()
            
            mock_connect.return_value = mock_connection
            mock_connection.channel.return_value = mock_channel
            mock_channel.declare_queue.return_value = mock_queue
            
            await broker.init()
            
            try:
                await broker.connect()
            except Exception as e:
                pytest.skip(f"Can't connect to broker, skip: {e}")
                return
            
            # Test direct queue publishing without exchange
            queue_name = "direct.queue"
            received_events = []
            
            async def handler(event: Event) -> None:
                """Message handler for testing."""
                message = event.message()
                if message and message.body:
                    try:
                        data = json.loads(message.body.decode())
                        test_event = TestEvent.from_dict(data)
                        received_events.append(test_event)
                        print(f"Received event: {test_event.to_dict()}")
                    except Exception:
                        pass
            
            # Subscribe to direct queue
            sub = await broker.subscribe(
                queue_name,
                handler,
                queue=queue_name,
                disable_auto_ack=True
            )
            
            # Simulate delayed publishing
            async def delayed_publish():
                await asyncio.sleep(0.1)  # Shorter delay for testing
                print("Publishing event")
                test_event = TestEvent(name="test", age=16)
                message = Message(
                    header={"content-type": "application/json"},
                    body=json.dumps(test_event.to_dict()).encode()
                )
                
                await broker.publish(
                    queue_name,
                    message,
                    delivery_mode=2,
                    content_type="application/json"
                )
            
            # Start delayed publishing
            publish_task = asyncio.create_task(delayed_publish())
            
            # Wait for publishing to complete
            await publish_task
            
            # Give some time for message processing
            await asyncio.sleep(0.1)
            
            # Cleanup
            await sub.unsubscribe()
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_fanout_exchange(self):
        """Test fanout exchange corresponding to go-micro's TestFanoutExchange."""
        broker = new_rabbitmq_broker(
            exchange_type(ExchangeTypeFanout),
            exchange_name("fanout.test")
        )
        
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connection = AsyncMock()
            mock_channel = AsyncMock()
            mock_queue = AsyncMock()
            mock_exchange = AsyncMock()
            
            mock_connect.return_value = mock_connection
            mock_connection.channel.return_value = mock_channel
            mock_channel.declare_queue.return_value = mock_queue
            mock_channel.declare_exchange.return_value = mock_exchange
            
            await broker.init()
            
            try:
                await broker.connect()
            except Exception as e:
                pytest.skip(f"Can't connect to broker, skip: {e}")
                return
            
            # Test fanout exchange
            topic = "fanout.queue"
            queue_name = "fanout.queue"
            received_events = []
            
            async def handler(event: Event) -> None:
                """Message handler for testing."""
                message = event.message()
                if message and message.body:
                    try:
                        data = json.loads(message.body.decode())
                        test_event = TestEvent.from_dict(data)
                        received_events.append(test_event)
                        print(f"Received event: {test_event.to_dict()}")
                    except Exception:
                        pass
            
            # Subscribe to fanout queue
            sub = await broker.subscribe(
                topic,
                handler,
                queue=queue_name,
                disable_auto_ack=True
            )
            
            # Simulate delayed publishing
            async def delayed_publish():
                await asyncio.sleep(0.1)
                print("Publishing event")
                test_event = TestEvent(name="test", age=16)
                message = Message(
                    header={"content-type": "application/json"},
                    body=json.dumps(test_event.to_dict()).encode()
                )
                
                await broker.publish(
                    topic,
                    message,
                    delivery_mode=2,
                    content_type="application/json"
                )
            
            # Start delayed publishing
            publish_task = asyncio.create_task(delayed_publish())
            await publish_task
            
            # Give some time for message processing
            await asyncio.sleep(0.1)
            
            # Cleanup
            await sub.unsubscribe()
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_direct_exchange(self):
        """Test direct exchange corresponding to go-micro's TestDirectExchange."""
        broker = new_rabbitmq_broker(
            exchange_type(ExchangeTypeDirect),
            exchange_name("direct.test")
        )
        
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connection = AsyncMock()
            mock_channel = AsyncMock()
            mock_queue = AsyncMock()
            mock_exchange = AsyncMock()
            
            mock_connect.return_value = mock_connection
            mock_connection.channel.return_value = mock_channel
            mock_channel.declare_queue.return_value = mock_queue
            mock_channel.declare_exchange.return_value = mock_exchange
            
            await broker.init()
            
            try:
                await broker.connect()
            except Exception as e:
                pytest.skip(f"Can't connect to broker, skip: {e}")
                return
            
            # Test direct exchange
            topic = "direct.exchange.queue"
            queue_name = "direct.exchange.queue"
            received_events = []
            
            async def handler(event: Event) -> None:
                """Message handler for testing."""
                message = event.message()
                if message and message.body:
                    try:
                        data = json.loads(message.body.decode())
                        test_event = TestEvent.from_dict(data)
                        received_events.append(test_event)
                        print(f"Received event: {test_event.to_dict()}")
                    except Exception:
                        pass
            
            # Subscribe to direct exchange queue
            sub = await broker.subscribe(
                topic,
                handler,
                queue=queue_name,
                disable_auto_ack=True
            )
            
            # Simulate delayed publishing
            async def delayed_publish():
                await asyncio.sleep(0.1)
                print("Publishing event")
                test_event = TestEvent(name="test", age=16)
                message = Message(
                    header={"content-type": "application/json"},
                    body=json.dumps(test_event.to_dict()).encode()
                )
                
                await broker.publish(
                    topic,
                    message,
                    delivery_mode=2,
                    content_type="application/json"
                )
            
            # Start delayed publishing
            publish_task = asyncio.create_task(delayed_publish())
            await publish_task
            
            # Give some time for message processing
            await asyncio.sleep(0.1)
            
            # Cleanup
            await sub.unsubscribe()
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_topic_exchange(self):
        """Test topic exchange corresponding to go-micro's TestTopicExchange."""
        broker = new_rabbitmq_broker()  # Default uses topic exchange
        
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connection = AsyncMock()
            mock_channel = AsyncMock()
            mock_queue = AsyncMock()
            mock_exchange = AsyncMock()
            
            mock_connect.return_value = mock_connection
            mock_connection.channel.return_value = mock_channel
            mock_channel.declare_queue.return_value = mock_queue
            mock_channel.declare_exchange.return_value = mock_exchange
            
            await broker.init()
            
            try:
                await broker.connect()
            except Exception as e:
                pytest.skip(f"Can't connect to broker, skip: {e}")
                return
            
            # Test topic exchange
            topic = "my-test-topic"
            queue_name = "topic.exchange.queue"
            received_events = []
            
            async def handler(event: Event) -> None:
                """Message handler for testing."""
                message = event.message()
                if message and message.body:
                    try:
                        data = json.loads(message.body.decode())
                        test_event = TestEvent.from_dict(data)
                        received_events.append(test_event)
                        print(f"Received event: {test_event.to_dict()}")
                    except Exception:
                        pass
            
            # Subscribe to topic
            sub = await broker.subscribe(
                topic,
                handler,
                queue=queue_name,
                disable_auto_ack=True
            )
            
            # Simulate delayed publishing
            async def delayed_publish():
                await asyncio.sleep(0.1)
                print("Publishing event")
                test_event = TestEvent(name="test", age=16)
                message = Message(
                    header={"content-type": "application/json"},
                    body=json.dumps(test_event.to_dict()).encode()
                )
                
                await broker.publish(
                    topic,
                    message,
                    delivery_mode=2,
                    content_type="application/json"
                )
            
            # Start delayed publishing
            publish_task = asyncio.create_task(delayed_publish())
            await publish_task
            
            # Give some time for message processing
            await asyncio.sleep(0.1)
            
            # Cleanup
            await sub.unsubscribe()
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_rabbitmq_broker_options(self):
        """Test RabbitMQ broker with various options."""
        broker = new_rabbitmq_broker(
            exchange_type(ExchangeTypeTopic),
            exchange_name("test.exchange"),
            durable_queue(),
            prefetch_count(10),
            publish_confirm(),
        )
        
        await broker.init()
        
        # Test basic properties
        assert broker.string() == "rabbitmq"
        
        # Test options
        opts = broker.options()
        assert opts is not None
    
    @pytest.mark.asyncio
    async def test_rabbitmq_broker_message_options(self):
        """Test RabbitMQ broker with message-specific options."""
        broker = new_rabbitmq_broker()
        
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connection = AsyncMock()
            mock_channel = AsyncMock()
            mock_exchange = AsyncMock()
            
            mock_connect.return_value = mock_connection
            mock_connection.channel.return_value = mock_channel
            mock_channel.declare_exchange.return_value = mock_exchange
            
            await broker.init()
            await broker.connect()
            
            # Test publishing with various message options
            topic = "test.topic"
            message = Message(
                header={
                    "content-type": "application/json",
                    "correlation-id": "test-correlation",
                    "message-id": "test-message-id",
                },
                body=b"test message"
            )
            
            await broker.publish(
                topic,
                message,
                delivery_mode=2,
                priority=5,
                correlation_id="test-correlation",
                expiration="60000",
                message_id="test-message-id",
                timestamp=datetime.now(),
                user_id="test-user",
                app_id="test-app"
            )
            
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_rabbitmq_broker_error_handling(self):
        """Test RabbitMQ broker error handling."""
        broker = new_rabbitmq_broker()
        
        # Test connection failure handling
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connect.side_effect = Exception("Connection failed")
            
            await broker.init()
            
            # Should handle connection errors gracefully
            try:
                await broker.connect()
            except Exception as e:
                assert "Connection failed" in str(e)
    
    @pytest.mark.asyncio
    async def test_rabbitmq_broker_authentication(self):
        """Test RabbitMQ broker with authentication."""
        broker = new_rabbitmq_broker(
            external_auth()
        )
        
        await broker.init()
        
        # Test that authentication options are properly set
        opts = broker.options()
        assert opts is not None
    
    @pytest.mark.asyncio
    async def test_rabbitmq_broker_headers_exchange(self):
        """Test RabbitMQ broker with headers exchange."""
        broker = new_rabbitmq_broker(
            exchange_type(ExchangeTypeHeaders),
            exchange_name("headers.test")
        )
        
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connection = AsyncMock()
            mock_channel = AsyncMock()
            mock_queue = AsyncMock()
            mock_exchange = AsyncMock()
            
            mock_connect.return_value = mock_connection
            mock_connection.channel.return_value = mock_channel
            mock_channel.declare_queue.return_value = mock_queue
            mock_channel.declare_exchange.return_value = mock_exchange
            
            await broker.init()
            await broker.connect()
            
            # Test headers-based routing
            topic = "headers.topic"
            message = Message(
                header={
                    "x-match": "all",
                    "type": "order",
                    "status": "pending"
                },
                body=b"headers message"
            )
            
            await broker.publish(topic, message)
            
            await broker.disconnect()


if __name__ == "__main__":
    pytest.main([__file__])