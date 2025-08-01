"""HTTP broker implementation for py-micro.

This module provides HTTP broker support for distributed messaging,
allowing services to communicate through HTTP endpoints.
"""

import asyncio
import json
import random
import ssl
import time
import uuid
from typing import Dict, List, Optional, Any, Callable, Union
from urllib.parse import urlparse, urljoin, parse_qs
import aiohttp
from aiohttp import web

from .broker import Broker, Event, Subscriber, Message, Handler, Options, SubscribeOptions, PublishOptions
from ..registry import Registry
from ..codec import Codec
from ..logger import Logger

# Define Option type for broker configuration
Option = Callable[[Options], None]
# Import utility functions
from ..util.addr.addr import extract
from ..util.net.net import listen
from ..util.tls.tls import certificate


def host_port(addr: str) -> tuple:
    """Extract host and port from address string."""
    if ':' in addr:
        parts = addr.rsplit(':', 1)
        return parts[0], parts[1]
    return addr, '0'

# Constants matching go-micro
DEFAULT_PATH = "/"
DEFAULT_ADDRESS = "127.0.0.1:0"
SERVICE_NAME = "micro.http.broker"
BROADCAST_VERSION = "ff.http.broadcast"
REGISTER_TTL = 60  # seconds
REGISTER_INTERVAL = 30  # seconds


class HttpSubscriber(Subscriber):
    """HTTP subscriber implementation matching go-micro httpSubscriber."""
    
    def __init__(self, opts: SubscribeOptions, topic: str, handler: Handler, 
                 broker: 'HttpBroker', id: str):
        self._opts = opts
        self._topic = topic
        self._handler = handler
        self._broker = broker
        self._id = id
    
    def options(self) -> SubscribeOptions:
        """Return subscription options."""
        return self._opts
    
    def topic(self) -> str:
        """Return the topic."""
        return self._topic
    
    def unsubscribe(self) -> None:
        """Unsubscribe from the topic."""
        if self._broker:
            self._broker._unsubscribe(self)


class HttpEvent(Event):
    """HTTP event implementation matching go-micro httpEvent."""
    
    def __init__(self, message: Message, topic: str, err: Optional[Exception] = None):
        self._message = message
        self._topic = topic
        self._err = err
    
    def ack(self) -> None:
        """Acknowledge the event - no-op for HTTP events."""
        pass
    
    def error(self) -> Optional[Exception]:
        """Return any error associated with the event."""
        return self._err
    
    def message(self) -> Message:
        """Return the message."""
        return self._message
    
    def topic(self) -> str:
        """Return the topic."""
        return self._topic


class HttpBroker(Broker):
    """HTTP broker implementation matching go-micro httpBroker."""
    
    def __init__(self, opts: Options):
        self._opts = opts
        self._r = opts.registry if opts.registry else None
        self._mux = web.Application()  # ServeMux equivalent
        self._c = None  # HTTP Client (aiohttp.ClientSession)
        
        # Subscriber management - map[string][]*httpSubscriber
        self._subscribers: Dict[str, List[HttpSubscriber]] = {}
        self._exit = None  # Exit channel equivalent (asyncio.Event)
        
        # Message inbox - map[string][][]byte
        self._inbox: Dict[str, List[bytes]] = {}
        
        # Broker identification
        self._id = str(uuid.uuid4())
        self._address = ""
        
        # Synchronization
        self._lock = asyncio.Lock()  # RWMutex equivalent
        
        # Running state
        self._running = False
        
        # HTTP server components
        self._runner = None
        self._site = None
        
        # Setup routes
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup HTTP routes for the broker."""
        self._mux.router.add_post(DEFAULT_PATH, self._serve_http)
        self._mux.router.add_get(DEFAULT_PATH, self._serve_http)
    
    def init(self, *opts: Option) -> Broker:
        """Initialize broker with options."""
        for opt in opts:
            opt(self._opts)
        return self
    
    async def connect(self) -> None:
        """Connect the HTTP broker."""
        async with self._lock:
            if self._running:
                return
            
            # Get address from options
            addr = self._opts.addrs[0] if self._opts.addrs else DEFAULT_ADDRESS
            
            # Handle TLS if secure
            ssl_context = None
            if self._opts.secure or self._opts.tls_config:
                ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
                if self._opts.tls_config:
                    # Apply TLS configuration
                    pass
            
            # Create HTTP client
            self._c = aiohttp.ClientSession()
            
            # Setup and start HTTP server
            self._runner = web.AppRunner(self._mux)
            await self._runner.setup()
            
            host, port = host_port(addr)
            self._site = web.TCPSite(self._runner, host, int(port), ssl_context=ssl_context)
            await self._site.start()
            
            # Update address with actual port
            if port == 0 or port == '0':
                actual_port = self._site._server.sockets[0].getsockname()[1]
                self._address = f"{host}:{actual_port}"
            else:
                self._address = addr
            
            # Create exit event
            self._exit = asyncio.Event()
            
            # Start registry if available
            if self._r:
                # Start registry caching
                pass
            
            self._running = True
    
    async def disconnect(self) -> None:
        """Disconnect the HTTP broker."""
        async with self._lock:
            if not self._running:
                return
            
            # Signal exit
            if self._exit:
                self._exit.set()
            
            # Stop HTTP server
            if self._site:
                await self._site.stop()
                self._site = None
            
            if self._runner:
                await self._runner.cleanup()
                self._runner = None
            
            # Close HTTP client
            if self._c:
                await self._c.close()
                self._c = None
            
            # Stop registry if available
            if self._r:
                # Stop registry caching
                pass
            
            self._running = False
    
    async def publish(self, topic: str, message: Message, opts: Optional[PublishOptions] = None) -> None:
        """Publish message to HTTP topic."""
        # Encode message using codec
        codec = self._opts.codec
        if not codec:
            from ..codec.json import JsonCodec
            codec = JsonCodec()
        
        msg_data = await codec.marshal(message)
        
        # Save message to inbox
        await self._save_message(topic, msg_data)
        
        # Get subscribers for local delivery
        async with self._lock:
            subs = self._subscribers.get(topic, [])
        
        # Deliver to local subscribers
        for sub in subs:
            try:
                event = HttpEvent(message, topic)
                if asyncio.iscoroutinefunction(sub._handler):
                    await sub._handler(event)
                else:
                    sub._handler(event)
            except Exception as e:
                # Log error but continue
                pass
        
        # Publish to registry nodes if registry is available
        if self._r:
            await self._publish_to_registry(topic, msg_data, opts)
    
    async def subscribe(self, topic: str, handler: Handler, opts: Optional[SubscribeOptions] = None) -> Subscriber:
        """Subscribe to HTTP topic."""
        if opts is None:
            opts = SubscribeOptions()
        
        # Parse address from options or use default
        addr = DEFAULT_ADDRESS
        if opts.context and 'local' in opts.context:
            addr = opts.context['local']
        
        # Handle secure connection
        scheme = "https" if self._opts.secure else "http"
        
        # Extract host and port
        host, port = host_port(addr)
        
        # Create service for registry
        service = {
            'name': SERVICE_NAME,
            'version': BROADCAST_VERSION,
            'id': f"{SERVICE_NAME}-{self._id}",
            'address': host,
            'port': int(port),
            'metadata': {
                'topic': topic,
                'broker': 'http'
            }
        }
        
        # Create subscriber
        sub_id = str(uuid.uuid4())
        subscriber = HttpSubscriber(opts, topic, handler, self, sub_id)
        
        # Add to subscribers
        async with self._lock:
            if topic not in self._subscribers:
                self._subscribers[topic] = []
            self._subscribers[topic].append(subscriber)
        
        # Register with registry if available
        if self._r:
            await self._r.register(service)
        
        return subscriber
    
    def address(self) -> str:
        """Return the broker address."""
        return self._address
    
    def string(self) -> str:
        """Return string representation of the broker."""
        return "http"
    
    def options(self) -> Options:
        """Return broker options."""
        return self._opts
    
    async def _save_message(self, topic: str, data: bytes) -> None:
        """Save message to inbox."""
        async with self._lock:
            if topic not in self._inbox:
                self._inbox[topic] = []
            
            self._inbox[topic].append(data)
            
            # Keep only last 100 messages per topic (matching go-micro)
            if len(self._inbox[topic]) > 100:
                self._inbox[topic] = self._inbox[topic][-100:]
    
    async def _get_message(self, topic: str, index: int = -1) -> Optional[bytes]:
        """Get message from inbox."""
        async with self._lock:
            messages = self._inbox.get(topic, [])
            if not messages:
                return None
            
            if index == -1:  # Get latest
                return messages[-1]
            elif 0 <= index < len(messages):
                return messages[index]
            
            return None
    
    async def _serve_http(self, request: web.Request) -> web.Response:
        """Handle HTTP requests."""
        if request.method == 'POST':
            return await self._handle_publish(request)
        elif request.method == 'GET':
            return await self._handle_subscribe(request)
        else:
            return web.Response(status=405, text="Method not allowed")
    
    async def _handle_publish(self, request: web.Request) -> web.Response:
        """Handle publish requests."""
        try:
            # Get topic from query params
            topic = request.query.get('topic', '')
            if not topic:
                return web.Response(status=400, text="Missing topic")
            
            # Read message data
            data = await request.read()
            
            # Save to inbox
            await self._save_message(topic, data)
            
            # Notify local subscribers
            async with self._lock:
                subs = self._subscribers.get(topic, [])
            
            # Decode message for local delivery
            codec = self._opts.codec
            if not codec:
                from ..codec.json import JsonCodec
                codec = JsonCodec()
            
            try:
                message = await codec.unmarshal(data)
                for sub in subs:
                    try:
                        event = HttpEvent(message, topic)
                        if asyncio.iscoroutinefunction(sub._handler):
                            await sub._handler(event)
                        else:
                            sub._handler(event)
                    except Exception:
                        # Ignore handler errors
                        pass
            except Exception:
                # Ignore decode errors
                pass
            
            return web.Response(status=200, text="OK")
        
        except Exception as e:
            return web.Response(status=500, text=str(e))
    
    async def _handle_subscribe(self, request: web.Request) -> web.Response:
        """Handle subscribe requests (get messages)."""
        try:
            # Get topic and index from query params
            topic = request.query.get('topic', '')
            if not topic:
                return web.Response(status=400, text="Missing topic")
            
            index = int(request.query.get('index', '-1'))
            
            # Get message from inbox
            message = await self._get_message(topic, index)
            if message is None:
                return web.Response(status=404, text="No messages")
            
            return web.Response(body=message, content_type='application/octet-stream')
        
        except Exception as e:
            return web.Response(status=500, text=str(e))
    
    def _unsubscribe(self, subscriber: HttpSubscriber) -> None:
        """Remove subscriber from topic."""
        async def _do_unsubscribe():
            async with self._lock:
                topic = subscriber.topic()
                if topic in self._subscribers:
                    try:
                        self._subscribers[topic].remove(subscriber)
                        if not self._subscribers[topic]:
                            del self._subscribers[topic]
                    except ValueError:
                        pass  # Subscriber not in list
        
        # Schedule the unsubscribe operation
        asyncio.create_task(_do_unsubscribe())
    
    async def _publish_to_registry(self, topic: str, data: bytes, opts: Optional[PublishOptions] = None) -> None:
        """Publish message to registry nodes."""
        if not self._r:
            return
        
        try:
            # Get services for the topic
            services = await self._r.get_service(SERVICE_NAME)
            
            # Filter services by topic
            target_services = []
            for service in services:
                if service.metadata and service.metadata.get('topic') == topic:
                    target_services.append(service)
            
            # If no specific topic services, broadcast to all
            if not target_services:
                target_services = services
            
            # Publish to each service
            for service in target_services:
                # Skip self
                if service.id == f"{SERVICE_NAME}-{self._id}":
                    continue
                
                try:
                    scheme = "https" if self._opts.secure else "http"
                    url = f"{scheme}://{service.address}:{service.port}{DEFAULT_PATH}?topic={topic}"
                    
                    if self._c:
                        async with self._c.post(url, data=data) as resp:
                            pass  # Ignore response
                
                except Exception:
                    # Ignore individual service errors
                    pass
        
        except Exception:
            # Ignore registry errors
            pass
    
# Helper functions matching go-micro
def new_transport(opts: Options) -> aiohttp.ClientSession:
    """Create new HTTP transport."""
    return aiohttp.ClientSession()


# Factory function
def new_http_broker(*opts: Option) -> HttpBroker:
    """Create a new HTTP broker instance."""
    options = Options()
    for opt in opts:
        opt(options)
    return HttpBroker(options)


# Alias for compatibility
NewHttpBroker = new_http_broker