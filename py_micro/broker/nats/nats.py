"""NATS broker implementation for py-micro.

This module provides NATS broker support for distributed messaging,
allowing services to communicate through NATS messaging system.
"""

import asyncio
import json
from typing import Dict, List, Optional, Any
from datetime import datetime
import uuid

import nats
from nats.aio.client import Client as NATS
from nats.aio.subscription import Subscription

from .. import Broker, Subscriber, Message, Event, AsyncHandler
from .options import Options, DrainConnection


class NATSSubscriber(Subscriber):
    """NATS subscriber implementation."""
    
    def __init__(self, topic: str, subscription: 'Subscription', opts: Dict[str, Any]):
        self._topic = topic
        self._subscription = subscription
        self._opts = opts
    
    async def unsubscribe(self) -> None:
        """Unsubscribe from topic."""
        if self._subscription:
            await self._subscription.unsubscribe()
    
    def topic(self) -> str:
        """Get topic name."""
        return self._topic
    
    def options(self) -> Dict[str, Any]:
        """Get subscriber options."""
        return self._opts


class NATSPublication:
    """NATS publication implementation."""
    
    def __init__(self, topic: str, message: Message, error: Optional[Exception] = None):
        self._topic = topic
        self._message = message
        self._error = error
    
    def topic(self) -> str:
        """Get topic name."""
        return self._topic
    
    def message(self) -> Message:
        """Get message."""
        return self._message
    
    def ack(self) -> None:
        """Acknowledge message - NATS does not support acking."""
        pass
    
    def error(self) -> Optional[Exception]:
        """Get error if any."""
        return self._error


class NATSBroker(Broker):
    """NATS broker implementation."""
    
    def __init__(self):
        if nats is None:
            raise ImportError("nats-py is required for NATS broker. Install with: pip install nats-py")
        
        self._client: Optional[NATS] = None
        self._connected = False
        self._addrs = ["nats://localhost:4222"]
        self._opts = {}
        self._nats_opts = {}
        self._subscribers: Dict[str, List[NATSSubscriber]] = {}
        self._drain = False
        self._close_ch: Optional[asyncio.Queue] = None
        self._lock = asyncio.RLock()
    
    async def init(self, **kwargs) -> None:
        """Initialize NATS broker."""
        self._opts.update(kwargs)
        
        # Extract NATS specific options
        if 'nats_options' in kwargs:
            self._nats_opts.update(kwargs['nats_options'])
        
        # Extract addresses
        if 'addrs' in kwargs:
            self._addrs = self._set_addrs(kwargs['addrs'])
        
        # Extract drain option
        self._drain = kwargs.get('drain_connection', False)
        
        # Set default NATS options
        self._nats_opts.setdefault('name', 'py-micro-nats-client')
        self._nats_opts.setdefault('max_reconnect_attempts', 10)
        self._nats_opts.setdefault('reconnect_time_wait', 2)
        
        # Set up close channel
        self._close_ch = asyncio.Queue()
    
    def _set_addrs(self, addrs: List[str]) -> List[str]:
        """Set and normalize NATS addresses."""
        clean_addrs = []
        for addr in addrs:
            if not addr:
                continue
            if not addr.startswith("nats://"):
                addr = "nats://" + addr
            clean_addrs.append(addr)
        
        if not clean_addrs:
            clean_addrs = ["nats://localhost:4222"]
        
        return clean_addrs
    
    async def connect(self) -> None:
        """Connect to NATS server."""
        async with self._lock:
            if self._connected:
                return
            
            self._client = NATS()
            
            # Set up event handlers
            self._nats_opts['closed_cb'] = self._on_close
            self._nats_opts['error_cb'] = self._on_async_error
            self._nats_opts['disconnected_cb'] = self._on_disconnected_error
            
            try:
                await self._client.connect(
                    servers=self._addrs,
                    **self._nats_opts
                )
                self._connected = True
            except Exception as e:
                raise ConnectionError(f"Failed to connect to NATS: {e}")
    
    async def disconnect(self) -> None:
        """Disconnect from NATS server."""
        async with self._lock:
            if not self._connected or not self._client:
                return
            
            # Unsubscribe all subscribers
            for subscribers in self._subscribers.values():
                for subscriber in subscribers:
                    await subscriber.unsubscribe()
            self._subscribers.clear()
            
            # Drain or close connection
            if self._drain:
                await self._client.drain()
            else:
                await self._client.close()
            
            self._connected = False
            self._client = None
    
    async def publish(self, topic: str, message: Message, **kwargs) -> None:
        """Publish message to NATS topic."""
        if not self._connected or not self._client:
            raise RuntimeError("NATS broker not connected")
        
        # Prepare message data
        data = {
            'body': message.body.hex() if isinstance(message.body, bytes) else str(message.body),
            'headers': message.headers,
        }
        
        # Serialize and publish
        payload = json.dumps(data).encode('utf-8')
        
        # Get reply subject if specified
        reply = kwargs.get('reply')
        
        await self._client.publish(topic, payload, reply=reply)
    
    async def subscribe(self, topic: str, handler: AsyncHandler, **kwargs) -> Subscriber:
        """Subscribe to NATS topic."""
        if not self._connected or not self._client:
            raise RuntimeError("NATS broker not connected")
        
        async def message_handler(msg):
            """Handle incoming NATS message."""
            try:
                # Parse message data
                data = json.loads(msg.data.decode('utf-8'))
                
                # Create message object
                body = bytes.fromhex(data['body']) if isinstance(data['body'], str) else data['body']
                message = Message(
                    body=body,
                    headers=data.get('headers', {})
                )
                
                # Create publication
                publication = NATSPublication(topic, message)
                
                # Call handler
                if asyncio.iscoroutinefunction(handler):
                    await handler(publication)
                else:
                    await asyncio.to_thread(handler, publication)
                    
            except Exception as e:
                # Create error publication
                error_publication = NATSPublication(
                    topic=topic,
                    message=Message(body=b'', headers={}),
                    error=e
                )
                
                # Try to call handler with error
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(error_publication)
                    else:
                        await asyncio.to_thread(handler, error_publication)
                except Exception:
                    pass  # Ignore handler errors
        
        # Subscribe to NATS
        queue = kwargs.get('queue')  # Queue group for load balancing
        subscription = await self._client.subscribe(topic, cb=message_handler, queue=queue)
        
        # Create subscriber
        subscriber = NATSSubscriber(topic, subscription, kwargs)
        
        # Track subscriber
        if topic not in self._subscribers:
            self._subscribers[topic] = []
        self._subscribers[topic].append(subscriber)
        
        return subscriber
    
    def address(self) -> str:
        """Get NATS broker address."""
        if self._client and self._client.is_connected:
            return self._client.connected_url
        
        if self._addrs:
            return self._addrs[0]
        
        return "nats://localhost:4222"
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return "nats"
    
    def options(self) -> Dict[str, Any]:
        """Get broker options."""
        return self._opts.copy()
    
    async def _on_close(self, conn):
        """Handle connection close."""
        if self._close_ch:
            await self._close_ch.put(None)
    
    async def _on_async_error(self, conn, sub, err):
        """Handle async errors."""
        # Log error if logger is available
        pass
    
    async def _on_disconnected_error(self, conn, err):
        """Handle disconnection errors."""
        # Log error if logger is available
        pass


def new_nats_broker(**kwargs) -> NATSBroker:
    """Create a new NATS broker instance."""
    broker = NATSBroker()
    return broker