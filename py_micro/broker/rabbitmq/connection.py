"""RabbitMQ connection management module.

This module provides connection management functionality for RabbitMQ.
Corresponds to go-micro/broker/rabbitmq/connection.go
"""

import asyncio
import re
import ssl
import time
from enum import Enum
from typing import List, Optional, Dict, Any, Tuple
from threading import Lock
from dataclasses import dataclass

import aio_pika
from aio_pika import Connection, Channel, Message, DeliveryMode
from aio_pika.abc import AbstractConnection, AbstractChannel

from .channel import RabbitMQChannel, new_rabbit_channel

# Logger placeholder - will be replaced with actual logger implementation
class Logger:
    def log(self, level: str, message: str):
        print(f"[{level}] {message}")


class MQExchangeType(Enum):
    """RabbitMQ exchange types."""
    FANOUT = "fanout"
    TOPIC = "topic"
    DIRECT = "direct"


@dataclass
class Exchange:
    """RabbitMQ exchange configuration.
    
    Corresponds to Exchange struct in go-micro.
    """
    name: str
    type: MQExchangeType
    durable: bool = False


# Default configuration constants
DEFAULT_EXCHANGE = Exchange(
    name="micro",
    type=MQExchangeType.TOPIC
)
DEFAULT_RABBIT_URL = "amqp://guest:guest@127.0.0.1:5672"
DEFAULT_PREFETCH_COUNT = 0
DEFAULT_PREFETCH_GLOBAL = False
DEFAULT_REQUEUE_ON_ERROR = False
DEFAULT_CONFIRM_PUBLISH = False
DEFAULT_WITHOUT_EXCHANGE = False

# Connection configuration
DEFAULT_HEARTBEAT = 10  # seconds
DEFAULT_LOCALE = "en_US"


class RabbitMQConn:
    """RabbitMQ connection wrapper.
    
    Corresponds to rabbitMQConn struct in go-micro.
    All credit to Mondo (as noted in original Go code).
    """
    
    def __init__(self, exchange: Exchange, urls: List[str], prefetch_count: int = 0,
                 prefetch_global: bool = False, confirm_publish: bool = False,
                 without_exchange: bool = False, logger: Optional[Logger] = None):
        """Initialize RabbitMQ connection.
        
        Args:
            exchange: Exchange configuration
            urls: List of RabbitMQ URLs
            prefetch_count: Number of messages to prefetch
            prefetch_global: Whether prefetch is global
            confirm_publish: Whether to enable publish confirmation
            without_exchange: Whether to operate without exchange
            logger: Logger instance
        """
        # Determine URL
        if urls and re.match(r'^amqp(s)?://.*', urls[0]):
            self.url = urls[0]
        else:
            self.url = DEFAULT_RABBIT_URL
        
        self.connection: Optional[AbstractConnection] = None
        self.channel: Optional[RabbitMQChannel] = None
        self.exchange_channel: Optional[RabbitMQChannel] = None
        self.exchange = exchange
        self.without_exchange = without_exchange
        self.prefetch_count = prefetch_count
        self.prefetch_global = prefetch_global
        self.confirm_publish = confirm_publish
        
        self._mtx = Lock()
        self._connected = False
        self._close_event = asyncio.Event()
        self._wait_connection = asyncio.Event()
        self._wait_connection.set()  # Initially set (not waiting)
        
        self.logger = logger or Logger()
    
    @property
    def connected(self) -> bool:
        """Check if connection is established."""
        with self._mtx:
            return self._connected
    
    async def connect(self, secure: bool = False, config: Optional[Dict[str, Any]] = None) -> None:
        """Connect to RabbitMQ.
        
        Args:
            secure: Whether to use secure connection
            config: Connection configuration
        """
        with self._mtx:
            # Already connected
            if self._connected:
                return
            
            # Check if it was closed
            if self._close_event.is_set():
                self._close_event.clear()
        
        await self._connect(secure, config)
    
    async def _connect(self, secure: bool = False, config: Optional[Dict[str, Any]] = None) -> None:
        """Internal connect method.
        
        Args:
            secure: Whether to use secure connection
            config: Connection configuration
        """
        # Try connect
        await self._try_connect(secure, config)
        
        # Mark as connected
        with self._mtx:
            self._connected = True
        
        # Start reconnect loop
        asyncio.create_task(self._reconnect(secure, config))
    
    async def _reconnect(self, secure: bool = False, config: Optional[Dict[str, Any]] = None) -> None:
        """Reconnection loop.
        
        Args:
            secure: Whether to use secure connection
            config: Connection configuration
        """
        connect = False
        
        while not self._close_event.is_set():
            if connect:
                # Try reconnect
                try:
                    await self._try_connect(secure, config)
                    
                    # Mark as connected
                    with self._mtx:
                        self._connected = True
                    
                    # Unblock resubscribe cycle
                    self._wait_connection.set()
                except Exception as e:
                    self.logger.log("ERROR", f"Reconnection failed: {e}")
                    await asyncio.sleep(1)
                    continue
            
            connect = True
            
            try:
                # Wait for connection to close
                if self.connection:
                    # Monitor connection state
                    while not self.connection.is_closed and not self._close_event.is_set():
                        await asyncio.sleep(0.1)
                    
                    if not self._close_event.is_set():
                        self.logger.log("ERROR", "Connection lost")
                        
                        # Mark as disconnected
                        with self._mtx:
                            self._connected = False
                            self._wait_connection.clear()
                
            except Exception as e:
                self.logger.log("ERROR", f"Connection monitoring error: {e}")
                
                # Mark as disconnected
                with self._mtx:
                    self._connected = False
                    self._wait_connection.clear()
    
    async def close(self) -> None:
        """Close the connection."""
        with self._mtx:
            if self._close_event.is_set():
                return
            
            self._close_event.set()
            self._connected = False
        
        if self.connection and not self.connection.is_closed:
            await self.connection.close()
    
    async def _try_connect(self, secure: bool = False, config: Optional[Dict[str, Any]] = None) -> None:
        """Try to establish connection.
        
        Args:
            secure: Whether to use secure connection
            config: Connection configuration
            
        Raises:
            Exception: If connection fails
        """
        url = self.url
        
        # Handle secure connections
        if secure or url.startswith("amqps://"):
            url = url.replace("amqp://", "amqps://")
            # SSL context will be handled by aio_pika
        
        # Connect to RabbitMQ
        self.connection = await aio_pika.connect_robust(
            url,
            heartbeat=config.get('heartbeat', DEFAULT_HEARTBEAT) if config else DEFAULT_HEARTBEAT
        )
        
        # Create main channel
        self.channel = await new_rabbit_channel(
            self.connection, 
            self.prefetch_count, 
            self.prefetch_global, 
            self.confirm_publish
        )
        
        # Create exchange channel if needed
        if not self.without_exchange:
            if self.exchange.durable:
                await self.channel.declare_durable_exchange(self.exchange)
            else:
                await self.channel.declare_exchange(self.exchange)
            
            self.exchange_channel = await new_rabbit_channel(
                self.connection,
                self.prefetch_count,
                self.prefetch_global,
                self.confirm_publish
            )
    
    async def consume(self, queue: str, routing_key: str, headers: Optional[Dict[str, Any]] = None,
                     queue_args: Optional[Dict[str, Any]] = None, auto_ack: bool = False,
                     durable_queue: bool = False) -> Tuple[RabbitMQChannel, Any]:
        """Start consuming from a queue.
        
        Args:
            queue: Queue name
            routing_key: Routing key
            headers: Message headers
            queue_args: Queue arguments
            auto_ack: Whether to auto-acknowledge messages
            durable_queue: Whether queue is durable
            
        Returns:
            Tuple of consumer channel and delivery iterator
            
        Raises:
            Exception: If consume setup fails
        """
        consumer_channel = await new_rabbit_channel(
            self.connection,
            self.prefetch_count,
            self.prefetch_global,
            self.confirm_publish
        )
        
        # Declare queue
        if durable_queue:
            await consumer_channel.declare_durable_queue(queue, queue_args)
        else:
            await consumer_channel.declare_queue(queue, queue_args)
        
        # Start consuming
        deliveries = await consumer_channel.consume_queue(queue, auto_ack)
        
        # Bind queue to exchange if needed
        if not self.without_exchange:
            await consumer_channel.bind_queue(queue, routing_key, self.exchange.name, headers)
        
        return consumer_channel, deliveries
    
    async def publish(self, exchange: str, routing_key: str, message: Dict[str, Any]) -> None:
        """Publish a message.
        
        Args:
            exchange: Exchange name
            routing_key: Routing key
            message: Message data
            
        Raises:
            Exception: If publish fails
        """
        if self.without_exchange:
            await self.channel.publish("", routing_key, message)
        else:
            await self.exchange_channel.publish(exchange, routing_key, message)


def new_rabbit_mq_conn(exchange: Exchange, urls: List[str], prefetch_count: int = 0,
                      prefetch_global: bool = False, confirm_publish: bool = False,
                      without_exchange: bool = False, logger: Optional[Logger] = None) -> RabbitMQConn:
    """Create a new RabbitMQ connection.
    
    Args:
        exchange: Exchange configuration
        urls: List of RabbitMQ URLs
        prefetch_count: Number of messages to prefetch
        prefetch_global: Whether prefetch is global
        confirm_publish: Whether to enable publish confirmation
        without_exchange: Whether to operate without exchange
        logger: Logger instance
        
    Returns:
        RabbitMQConn: New connection instance
    """
    return RabbitMQConn(
        exchange=exchange,
        urls=urls,
        prefetch_count=prefetch_count,
        prefetch_global=prefetch_global,
        confirm_publish=confirm_publish,
        without_exchange=without_exchange,
        logger=logger
    )