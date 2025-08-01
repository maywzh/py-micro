"""RabbitMQ channel management module.

This module provides channel management functionality for RabbitMQ connections.
Corresponds to go-micro/broker/rabbitmq/channel.go
"""

import asyncio
import uuid
from typing import Optional, Dict, Any, Tuple
from threading import Lock

import aio_pika
from aio_pika import Connection, Channel, Message, DeliveryMode
from aio_pika.abc import AbstractChannel, AbstractConnection

from .options import Exchange, MQExchangeType


class RabbitMQChannel:
    """RabbitMQ channel wrapper.
    
    Corresponds to rabbitMQChannel struct in go-micro.
    All credit to Mondo (as noted in original Go code).
    """
    
    def __init__(self, connection: Optional[AbstractConnection] = None):
        """Initialize RabbitMQ channel.
        
        Args:
            connection: The AMQP connection instance
        """
        self.uuid = str(uuid.uuid4())
        self.connection = connection
        self.channel: Optional[AbstractChannel] = None
        self.confirm_publish = False
        self._mtx = Lock()
    
    async def connect(self, prefetch_count: int = 0, prefetch_global: bool = False, 
                     confirm_publish: bool = False) -> None:
        """Connect and configure the channel.
        
        Args:
            prefetch_count: Number of messages to prefetch
            prefetch_global: Whether prefetch is global
            confirm_publish: Whether to enable publish confirmation
            
        Raises:
            Exception: If connection fails
        """
        if not self.connection:
            raise Exception("Connection is None")
        
        self.channel = await self.connection.channel()
        
        # Set QoS
        await self.channel.set_qos(prefetch_count=prefetch_count, global_=prefetch_global)
        
        # Enable publisher confirms if requested
        if confirm_publish:
            self.confirm_publish = True
            # aio_pika handles confirmations automatically
    
    async def close(self) -> None:
        """Close the channel.
        
        Raises:
            Exception: If channel is None
        """
        if self.channel is None:
            raise Exception("Channel is None")
        await self.channel.close()
    
    async def publish(self, exchange: str, routing_key: str, message: Dict[str, Any]) -> None:
        """Publish a message to the exchange.
        
        Args:
            exchange: Exchange name
            routing_key: Routing key
            message: Message data
            
        Raises:
            Exception: If channel is None or publish fails
        """
        if self.channel is None:
            raise Exception("Channel is None")
        
        # Convert message dict to aio_pika Message
        body = message.get('body', b'')
        if isinstance(body, str):
            body = body.encode('utf-8')
        
        headers = message.get('headers', {})
        content_type = message.get('content_type', 'application/octet-stream')
        delivery_mode = message.get('delivery_mode', DeliveryMode.NOT_PERSISTENT)
        
        msg = Message(
            body=body,
            headers=headers,
            content_type=content_type,
            delivery_mode=delivery_mode
        )
        
        if self.confirm_publish:
            with self._mtx:
                # Publish with confirmation
                await self.channel.default_exchange.publish(
                    msg, routing_key=routing_key
                )
        else:
            # Publish without confirmation
            await self.channel.default_exchange.publish(
                msg, routing_key=routing_key
            )
    
    async def declare_exchange(self, ex: Exchange) -> None:
        """Declare an exchange.
        
        Args:
            ex: Exchange configuration
        """
        if self.channel is None:
            raise Exception("Channel is None")
        
        exchange_type = aio_pika.ExchangeType.TOPIC
        if ex.type == MQExchangeType.FANOUT:
            exchange_type = aio_pika.ExchangeType.FANOUT
        elif ex.type == MQExchangeType.DIRECT:
            exchange_type = aio_pika.ExchangeType.DIRECT
        
        await self.channel.declare_exchange(
            name=ex.name,
            type=exchange_type,
            durable=ex.durable,
            auto_delete=False,
            internal=False
        )
    
    async def declare_durable_exchange(self, ex: Exchange) -> None:
        """Declare a durable exchange.
        
        Args:
            ex: Exchange configuration
        """
        if self.channel is None:
            raise Exception("Channel is None")
        
        exchange_type = aio_pika.ExchangeType.TOPIC
        if ex.type == MQExchangeType.FANOUT:
            exchange_type = aio_pika.ExchangeType.FANOUT
        elif ex.type == MQExchangeType.DIRECT:
            exchange_type = aio_pika.ExchangeType.DIRECT
        
        await self.channel.declare_exchange(
            name=ex.name,
            type=exchange_type,
            durable=True,
            auto_delete=False,
            internal=False
        )
    
    async def declare_queue(self, queue: str, args: Optional[Dict[str, Any]] = None) -> None:
        """Declare a queue.
        
        Args:
            queue: Queue name
            args: Queue arguments
        """
        if self.channel is None:
            raise Exception("Channel is None")
        
        await self.channel.declare_queue(
            name=queue,
            durable=False,
            auto_delete=True,
            exclusive=False,
            arguments=args or {}
        )
    
    async def declare_durable_queue(self, queue: str, args: Optional[Dict[str, Any]] = None) -> None:
        """Declare a durable queue.
        
        Args:
            queue: Queue name
            args: Queue arguments
        """
        if self.channel is None:
            raise Exception("Channel is None")
        
        await self.channel.declare_queue(
            name=queue,
            durable=True,
            auto_delete=False,
            exclusive=False,
            arguments=args or {}
        )
    
    async def declare_reply_queue(self, queue: str) -> None:
        """Declare a reply queue.
        
        Args:
            queue: Queue name
        """
        if self.channel is None:
            raise Exception("Channel is None")
        
        await self.channel.declare_queue(
            name=queue,
            durable=False,
            auto_delete=True,
            exclusive=True
        )
    
    async def consume_queue(self, queue: str, auto_ack: bool = False):
        """Start consuming from a queue.
        
        Args:
            queue: Queue name
            auto_ack: Whether to auto-acknowledge messages
            
        Returns:
            Async iterator for message delivery
        """
        if self.channel is None:
            raise Exception("Channel is None")
        
        queue_obj = await self.channel.get_queue(queue)
        return await queue_obj.consume(
            consumer_tag=self.uuid,
            no_ack=auto_ack,
            exclusive=False,
            no_local=False,
            no_wait=False
        )
    
    async def bind_queue(self, queue: str, routing_key: str, exchange: str, 
                        args: Optional[Dict[str, Any]] = None) -> None:
        """Bind a queue to an exchange.
        
        Args:
            queue: Queue name
            routing_key: Routing key
            exchange: Exchange name
            args: Binding arguments
        """
        if self.channel is None:
            raise Exception("Channel is None")
        
        queue_obj = await self.channel.get_queue(queue)
        exchange_obj = await self.channel.get_exchange(exchange)
        
        await queue_obj.bind(
            exchange=exchange_obj,
            routing_key=routing_key,
            arguments=args or {}
        )


async def new_rabbit_channel(connection: AbstractConnection, prefetch_count: int = 0, 
                           prefetch_global: bool = False, confirm_publish: bool = False) -> RabbitMQChannel:
    """Create a new RabbitMQ channel.
    
    Args:
        connection: AMQP connection
        prefetch_count: Number of messages to prefetch
        prefetch_global: Whether prefetch is global
        confirm_publish: Whether to enable publish confirmation
        
    Returns:
        RabbitMQChannel: New channel instance
        
    Raises:
        Exception: If channel creation fails
    """
    rabbit_ch = RabbitMQChannel(connection)
    await rabbit_ch.connect(prefetch_count, prefetch_global, confirm_publish)
    return rabbit_ch