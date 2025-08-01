"""RabbitMQ connection tests.

This module provides tests for RabbitMQ connection functionality.
Corresponds to go-micro/broker/rabbitmq/connection_test.go
"""

import asyncio
import pytest
import unittest
from unittest.mock import Mock, AsyncMock, patch
from typing import List, Dict, Any

from .connection import (
    RabbitMQConn,
    Exchange,
    MQExchangeType,
    new_rabbit_mq_conn,
    DEFAULT_RABBIT_URL,
    DEFAULT_EXCHANGE
)
from .channel import RabbitMQChannel


class TestRabbitMQConnection(unittest.TestCase):
    """Test cases for RabbitMQ connection functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_urls = ["amqp://guest:guest@localhost:5672"]
        self.test_exchange = Exchange(
            name="test_exchange",
            type=MQExchangeType.TOPIC,
            durable=False
        )
    
    def test_new_rabbit_mq_conn(self):
        """Test creating a new RabbitMQ connection."""
        conn = new_rabbit_mq_conn(
            exchange=self.test_exchange,
            urls=self.test_urls,
            prefetch_count=10,
            prefetch_global=True,
            confirm_publish=True,
            without_exchange=False
        )
        
        self.assertIsInstance(conn, RabbitMQConn)
        self.assertEqual(conn.exchange, self.test_exchange)
        self.assertEqual(conn.url, self.test_urls[0])
        self.assertEqual(conn.prefetch_count, 10)
        self.assertTrue(conn.prefetch_global)
        self.assertTrue(conn.confirm_publish)
        self.assertFalse(conn.without_exchange)
    
    def test_default_url_when_empty_urls(self):
        """Test that default URL is used when no URLs provided."""
        conn = new_rabbit_mq_conn(
            exchange=self.test_exchange,
            urls=[]
        )
        
        self.assertEqual(conn.url, DEFAULT_RABBIT_URL)
    
    def test_default_url_when_invalid_urls(self):
        """Test that default URL is used when invalid URLs provided."""
        invalid_urls = ["invalid://url", "not-amqp://test"]
        conn = new_rabbit_mq_conn(
            exchange=self.test_exchange,
            urls=invalid_urls
        )
        
        self.assertEqual(conn.url, DEFAULT_RABBIT_URL)
    
    def test_secure_url_conversion(self):
        """Test URL conversion for secure connections."""
        conn = new_rabbit_mq_conn(
            exchange=self.test_exchange,
            urls=["amqp://guest:guest@localhost:5672"]
        )
        
        # Test internal URL conversion logic
        url = conn.url
        secure_url = url.replace("amqp://", "amqps://")
        self.assertEqual(secure_url, "amqps://guest:guest@localhost:5672")
    
    def test_connection_properties(self):
        """Test connection properties and state."""
        conn = new_rabbit_mq_conn(
            exchange=self.test_exchange,
            urls=self.test_urls
        )
        
        # Initially not connected
        self.assertFalse(conn.connected)
        
        # Connection should be None initially
        self.assertIsNone(conn.connection)
        self.assertIsNone(conn.channel)
        self.assertIsNone(conn.exchange_channel)


class TestRabbitMQConnectionAsync(unittest.IsolatedAsyncioTestCase):
    """Async test cases for RabbitMQ connection functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_urls = ["amqp://guest:guest@localhost:5672"]
        self.test_exchange = Exchange(
            name="test_exchange",
            type=MQExchangeType.TOPIC,
            durable=False
        )
    
    @patch('py_micro.broker.rabbitmq.connection.aio_pika')
    async def test_connect_success(self, mock_aio_pika):
        """Test successful connection."""
        # Mock aio_pika components
        mock_connection = AsyncMock()
        mock_connection.is_closed = False
        mock_aio_pika.connect_robust = AsyncMock(return_value=mock_connection)
        
        # Mock channel creation
        with patch('py_micro.broker.rabbitmq.connection.new_rabbit_channel') as mock_new_channel:
            mock_channel = AsyncMock()
            mock_new_channel.return_value = mock_channel
            
            conn = new_rabbit_mq_conn(
                exchange=self.test_exchange,
                urls=self.test_urls
            )
            
            await conn.connect()
            
            # Verify connection was established
            self.assertTrue(conn.connected)
            mock_aio_pika.connect_robust.assert_called_once()
    
    @patch('py_micro.broker.rabbitmq.connection.aio_pika')
    async def test_connect_failure(self, mock_aio_pika):
        """Test connection failure handling."""
        # Mock connection failure
        mock_aio_pika.connect_robust = AsyncMock(side_effect=Exception("Connection failed"))
        
        conn = new_rabbit_mq_conn(
            exchange=self.test_exchange,
            urls=self.test_urls
        )
        
        with self.assertRaises(Exception):
            await conn.connect()
        
        # Verify connection state
        self.assertFalse(conn.connected)
    
    @patch('py_micro.broker.rabbitmq.connection.aio_pika')
    async def test_close_connection(self, mock_aio_pika):
        """Test closing connection."""
        # Mock successful connection
        mock_connection = AsyncMock()
        mock_connection.is_closed = False
        mock_aio_pika.connect_robust = AsyncMock(return_value=mock_connection)
        
        with patch('py_micro.broker.rabbitmq.connection.new_rabbit_channel') as mock_new_channel:
            mock_channel = AsyncMock()
            mock_new_channel.return_value = mock_channel
            
            conn = new_rabbit_mq_conn(
                exchange=self.test_exchange,
                urls=self.test_urls
            )
            
            await conn.connect()
            self.assertTrue(conn.connected)
            
            await conn.close()
            
            # Verify connection was closed
            self.assertFalse(conn.connected)
            mock_connection.close.assert_called_once()
    
    @patch('py_micro.broker.rabbitmq.connection.aio_pika')
    async def test_consume_setup(self, mock_aio_pika):
        """Test consume setup."""
        # Mock successful connection
        mock_connection = AsyncMock()
        mock_connection.is_closed = False
        mock_aio_pika.connect_robust = AsyncMock(return_value=mock_connection)
        
        with patch('py_micro.broker.rabbitmq.connection.new_rabbit_channel') as mock_new_channel:
            mock_channel = AsyncMock()
            mock_channel.declare_queue = AsyncMock()
            mock_channel.consume_queue = AsyncMock(return_value="mock_deliveries")
            mock_channel.bind_queue = AsyncMock()
            mock_new_channel.return_value = mock_channel
            
            conn = new_rabbit_mq_conn(
                exchange=self.test_exchange,
                urls=self.test_urls
            )
            
            await conn.connect()
            
            # Test consume setup
            consumer_channel, deliveries = await conn.consume(
                queue="test_queue",
                routing_key="test.key",
                auto_ack=True,
                durable_queue=False
            )
            
            # Verify consume setup
            self.assertIsNotNone(consumer_channel)
            self.assertEqual(deliveries, "mock_deliveries")
            mock_channel.declare_queue.assert_called_once()
            mock_channel.consume_queue.assert_called_once()
            mock_channel.bind_queue.assert_called_once()
    
    @patch('py_micro.broker.rabbitmq.connection.aio_pika')
    async def test_publish_message(self, mock_aio_pika):
        """Test message publishing."""
        # Mock successful connection
        mock_connection = AsyncMock()
        mock_connection.is_closed = False
        mock_aio_pika.connect_robust = AsyncMock(return_value=mock_connection)
        
        with patch('py_micro.broker.rabbitmq.connection.new_rabbit_channel') as mock_new_channel:
            mock_channel = AsyncMock()
            mock_channel.publish = AsyncMock()
            mock_new_channel.return_value = mock_channel
            
            conn = new_rabbit_mq_conn(
                exchange=self.test_exchange,
                urls=self.test_urls
            )
            
            await conn.connect()
            
            # Test message publishing
            test_message = {
                "body": b"test message",
                "headers": {"test": "header"}
            }
            
            await conn.publish(
                exchange="test_exchange",
                routing_key="test.key",
                message=test_message
            )
            
            # Verify publish was called
            mock_channel.publish.assert_called_once()
    
    def test_exchange_types(self):
        """Test different exchange types."""
        # Test FANOUT exchange
        fanout_exchange = Exchange(
            name="fanout_test",
            type=MQExchangeType.FANOUT,
            durable=True
        )
        
        conn = new_rabbit_mq_conn(
            exchange=fanout_exchange,
            urls=self.test_urls
        )
        
        self.assertEqual(conn.exchange.type, MQExchangeType.FANOUT)
        self.assertTrue(conn.exchange.durable)
        
        # Test DIRECT exchange
        direct_exchange = Exchange(
            name="direct_test",
            type=MQExchangeType.DIRECT,
            durable=False
        )
        
        conn = new_rabbit_mq_conn(
            exchange=direct_exchange,
            urls=self.test_urls
        )
        
        self.assertEqual(conn.exchange.type, MQExchangeType.DIRECT)
        self.assertFalse(conn.exchange.durable)


if __name__ == '__main__':
    # Run tests
    unittest.main()