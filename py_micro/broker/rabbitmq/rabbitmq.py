"""RabbitMQ broker implementation for py-micro.

This module provides RabbitMQ broker support for distributed messaging,
allowing services to communicate through RabbitMQ messaging system.
"""

import asyncio
import json
import uuid
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime
from urllib.parse import urlparse
import weakref

import aio_pika
from aio_pika import connect_robust, Message as AMQPMessage, ExchangeType
from aio_pika.abc import AbstractConnection, AbstractChannel, AbstractExchange, AbstractQueue

from .. import Broker, Subscriber, Message, Event, AsyncHandler
from .connection import RabbitMQConn
from .channel import RabbitMQChannel
from .options import Exchange, MQExchangeType


class RabbitMQSubscriber(Subscriber):
    """RabbitMQ subscriber implementation."""
    
    def __init__(self, topic: str, handler: AsyncHandler, broker: 'RabbitMQBroker', opts: Dict[str, Any]):
        self._topic = topic
        self._handler = handler
        self._broker = broker
        self._opts = opts
        self._unsub_ch = asyncio.Queue()
        self._channel: Optional[RabbitMQChannel] = None
        self._durable_queue = opts.get('durable_queue', False)
        self._queue_args = opts.get('queue_args', {})
        self._headers = opts.get('headers', {})
        self._unsubscribed = False
        self._task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
    
    async def unsubscribe(self) -> None:
        """Unsubscribe from topic."""
        if self._unsubscribed:
            return
        
        self._unsubscribed = True
        await self._unsub_ch.put(True)
        
        # Wait for task to complete if auto_ack is disabled
        if not self._opts.get('auto_ack', True) and self._task:
            await self._task
        
        async with self._lock:
            if self._channel:
                await self._channel.close()
                self._channel = None
    
    def topic(self) -> str:
        """Get topic name."""
        return self._topic
    
    def options(self) -> Dict[str, Any]:
        """Get subscriber options."""
        return self._opts
    
    async def _resubscribe(self) -> None:
        """Handle resubscription with exponential backoff."""
        min_delay = 0.1  # 100ms
        max_delay = 30.0  # 30s
        delay = min_delay
        
        while not self._unsubscribed:
            try:
                # Check if we should unsubscribe
                try:
                    await asyncio.wait_for(self._unsub_ch.get(), timeout=delay)
                    break  # Unsubscribe requested
                except asyncio.TimeoutError:
                    pass
                
                # Try to reestablish subscription
                await self._establish_subscription()
                delay = min_delay  # Reset delay on success
                
            except Exception as e:
                # Exponential backoff
                delay = min(delay * 2, max_delay)
                await asyncio.sleep(delay)
    
    async def _establish_subscription(self) -> None:
        """Establish RabbitMQ subscription."""
        # Implementation will be added when connection/channel classes are ready
        pass


class RabbitMQPublication:
    """RabbitMQ publication implementation."""
    
    def __init__(self, delivery, message: Message, topic: str, error: Optional[Exception] = None):
        self._delivery = delivery
        self._message = message
        self._topic = topic
        self._error = error
    
    def ack(self) -> None:
        """Acknowledge the message."""
        if self._delivery and hasattr(self._delivery, 'ack'):
            asyncio.create_task(self._delivery.ack())
    
    def nack(self, requeue: bool = True) -> None:
        """Negative acknowledge the message."""
        if self._delivery and hasattr(self._delivery, 'nack'):
            asyncio.create_task(self._delivery.nack(requeue=requeue))
    
    def reject(self, requeue: bool = False) -> None:
        """Reject the message."""
        if self._delivery and hasattr(self._delivery, 'reject'):
            asyncio.create_task(self._delivery.reject(requeue=requeue))
    
    def error(self) -> Optional[Exception]:
        """Get error if any."""
        return self._error
    
    def topic(self) -> str:
        """Get topic name."""
        return self._topic
    
    def message(self) -> Message:
        """Get message."""
        return self._message


class RabbitMQBroker(Broker):
    """RabbitMQ broker implementation."""
    
    def __init__(self):
        if aio_pika is None:
            raise ImportError("aio-pika is required for RabbitMQ broker. Install with: pip install aio-pika")
        
        self._connection: Optional[RabbitMQConnection] = None
        self._addrs = ["amqp://guest:guest@localhost:5672/"]
        self._opts = {}
        self._prefetch_count = 0
        self._prefetch_global = False
        self._lock = asyncio.Lock()
        self._connected = False
        
        # Exchange configuration
        self._exchange_name = "micro"
        self._exchange_type = MQExchangeType.TOPIC
        self._durable_exchange = False
        self._without_exchange = False
        
        # Publishing options
        self._confirm_publish = False
        
        # Subscribers
        self._subscribers: Dict[str, List[RabbitMQSubscriber]] = {}
    
    async def init(self, **kwargs) -> None:
        """Initialize RabbitMQ broker."""
        self._opts.update(kwargs)
        
        # Extract addresses
        if 'addrs' in kwargs:
            self._addrs = kwargs['addrs']
        
        # Extract exchange options
        self._exchange_name = kwargs.get('exchange_name', self._exchange_name)
        self._exchange_type = kwargs.get('exchange_type', self._exchange_type)
        self._durable_exchange = kwargs.get('durable_exchange', self._durable_exchange)
        self._without_exchange = kwargs.get('without_exchange', self._without_exchange)
        
        # Extract prefetch options
        self._prefetch_count = kwargs.get('prefetch_count', self._prefetch_count)
        self._prefetch_global = kwargs.get('prefetch_global', self._prefetch_global)
        
        # Extract publish options
        self._confirm_publish = kwargs.get('confirm_publish', self._confirm_publish)
    
    async def connect(self) -> None:
        """Connect to RabbitMQ server."""
        async with self._lock:
            if self._connected:
                return
            
            try:
                self._connection = RabbitMQConnection(self._addrs[0])
                await self._connection.connect()
                self._connected = True
                
            except Exception as e:
                raise ConnectionError(f"Failed to connect to RabbitMQ: {e}")
    
    async def disconnect(self) -> None:
        """Disconnect from RabbitMQ server."""
        async with self._lock:
            if not self._connected:
                return
            
            # Unsubscribe all subscribers
            for subscribers in self._subscribers.values():
                for subscriber in subscribers:
                    await subscriber.unsubscribe()
            self._subscribers.clear()
            
            # Close connection
            if self._connection:
                await self._connection.close()
                self._connection = None
            
            self._connected = False
    
    async def publish(self, topic: str, message: Message, **kwargs) -> None:
        """Publish message to RabbitMQ topic."""
        if not self._connected or not self._connection:
            raise RuntimeError("RabbitMQ broker not connected")
        
        # Get or create channel
        channel = await self._connection.get_channel()
        
        try:
            # Prepare message properties
            properties = {
                'message_id': str(uuid.uuid4()),
                'timestamp': datetime.utcnow(),
                'headers': message.headers,
            }
            
            # Add optional properties from kwargs
            if 'delivery_mode' in kwargs:
                properties['delivery_mode'] = kwargs['delivery_mode']
            if 'priority' in kwargs:
                properties['priority'] = kwargs['priority']
            if 'content_type' in kwargs:
                properties['content_type'] = kwargs['content_type']
            if 'content_encoding' in kwargs:
                properties['content_encoding'] = kwargs['content_encoding']
            if 'correlation_id' in kwargs:
                properties['correlation_id'] = kwargs['correlation_id']
            if 'reply_to' in kwargs:
                properties['reply_to'] = kwargs['reply_to']
            if 'expiration' in kwargs:
                properties['expiration'] = kwargs['expiration']
            if 'type' in kwargs:
                properties['type'] = kwargs['type']
            if 'user_id' in kwargs:
                properties['user_id'] = kwargs['user_id']
            if 'app_id' in kwargs:
                properties['app_id'] = kwargs['app_id']
            
            # Create AMQP message
            amqp_message = AMQPMessage(
                body=message.body,
                **properties
            )
            
            # Publish message
            if self._without_exchange:
                # Publish directly to queue
                await channel.default_exchange.publish(
                    amqp_message,
                    routing_key=topic
                )
            else:
                # Get or declare exchange
                exchange = await self._get_exchange(channel)
                await exchange.publish(
                    amqp_message,
                    routing_key=topic
                )
                
        finally:
            await self._connection.return_channel(channel)
    
    async def subscribe(self, topic: str, handler: AsyncHandler, **kwargs) -> Subscriber:
        """Subscribe to RabbitMQ topic."""
        if not self._connected or not self._connection:
            raise RuntimeError("RabbitMQ broker not connected")
        
        subscriber = RabbitMQSubscriber(topic, handler, self, kwargs)
        
        # Track subscriber
        if topic not in self._subscribers:
            self._subscribers[topic] = []
        self._subscribers[topic].append(subscriber)
        
        # Start resubscribe task
        subscriber._task = asyncio.create_task(subscriber._resubscribe())
        
        return subscriber
    
    def address(self) -> str:
        """Get RabbitMQ broker address."""
        if self._addrs:
            return self._addrs[0]
        return "amqp://guest:guest@localhost:5672/"
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return "rabbitmq"
    
    def options(self) -> Dict[str, Any]:
        """Get broker options."""
        return self._opts.copy()
    
    async def _get_exchange(self, channel: RabbitMQChannel) -> AbstractExchange:
        """Get or declare exchange."""
        exchange_type_map = {
            MQExchangeType.DIRECT: ExchangeType.DIRECT,
            MQExchangeType.FANOUT: ExchangeType.FANOUT,
            MQExchangeType.TOPIC: ExchangeType.TOPIC,
            MQExchangeType.HEADERS: ExchangeType.HEADERS,
        }
        
        return await channel.declare_exchange(
            name=self._exchange_name,
            type=exchange_type_map.get(self._exchange_type, ExchangeType.TOPIC),
            durable=self._durable_exchange
        )
    
    def get_exchange(self) -> Exchange:
        """Get exchange configuration."""
        return Exchange(
            name=self._exchange_name,
            type=self._exchange_type,
            durable=self._durable_exchange
        )
    
    def get_prefetch_count(self) -> int:
        """Get prefetch count."""
        return self._prefetch_count
    
    def get_prefetch_global(self) -> bool:
        """Get prefetch global setting."""
        return self._prefetch_global
    
    def get_confirm_publish(self) -> bool:
        """Get confirm publish setting."""
        return self._confirm_publish
    
    def get_without_exchange(self) -> bool:
        """Get without exchange setting."""
        return self._without_exchange


def new_broker(**kwargs) -> RabbitMQBroker:
    """Create a new RabbitMQ broker instance."""
    broker = RabbitMQBroker()
    return broker