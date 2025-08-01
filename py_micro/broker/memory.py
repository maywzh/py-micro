"""In-memory broker implementation for py-micro."""

from typing import Any, Dict, List, Optional, Union
import asyncio
import random
import time
import uuid
from .broker import Broker, Subscriber, Message, Event, AsyncHandler, Handler, Option
from .broker import Options, SubscribeOptions, PublishOptions, new_options


class MemorySubscriber(Subscriber):
    """In-memory subscriber implementation (corresponding to go-micro's memorySubscriber)."""
    
    def __init__(self, opts: SubscribeOptions, exit_chan: asyncio.Event, handler: Union[Handler, AsyncHandler], 
                 id: str, topic: str) -> None:
        """Initialize memory subscriber."""
        self._opts = opts
        self._exit = exit_chan
        self._handler = handler
        self._id = id
        self._topic = topic
    
    async def unsubscribe(self) -> None:
        """Unsubscribe from topic."""
        self._exit.set()
    
    def topic(self) -> str:
        """Get topic name."""
        return self._topic
    
    def options(self) -> SubscribeOptions:
        """Get subscription options."""
        return self._opts


class MemoryEvent(Event):
    """In-memory event implementation (corresponding to go-micro's memoryEvent)."""
    
    def __init__(self, topic: str, message: Any, opts: Options, error: Optional[Exception] = None) -> None:
        """Initialize memory event."""
        self._topic = topic
        self._message = message
        self._opts = opts
        self._error = error
    
    def topic(self) -> str:
        """Get topic name."""
        return self._topic
    
    def message(self) -> Message:
        """Get message."""
        if isinstance(self._message, Message):
            return self._message
        elif isinstance(self._message, bytes):
            # Unmarshal using codec if available
            if self._opts.codec is not None:
                try:
                    msg = Message()
                    self._opts.codec.unmarshal(self._message, msg)
                    return msg
                except Exception as e:
                    if self._opts.logger:
                        self._opts.logger.error(f"[memory]: failed to unmarshal: {e}")
                    return None
            else:
                # Create message from bytes
                return Message(body=self._message)
        return None
    
    def ack(self) -> None:
        """Acknowledge the message (no-op for memory broker)."""
        pass
    
    def error(self) -> Optional[Exception]:
        """Get error if any."""
        return self._error


class MemoryBroker(Broker):
    """In-memory broker implementation (corresponding to go-micro's memoryBroker)."""
    
    def __init__(self, opts: Options) -> None:
        """Initialize memory broker."""
        self._opts = opts
        self._subscribers: Dict[str, List[MemorySubscriber]] = {}
        self._addr = ""
        self._connected = False
        self._lock = asyncio.Lock()
        
        # Initialize random seed
        random.seed(int(time.time() * 1000000) % 2**32)
    
    def options(self) -> Options:
        """Get broker options."""
        return self._opts
    
    def address(self) -> str:
        """Get broker address."""
        return self._addr
    
    async def init(self, *opts: Option) -> None:
        """Initialize the broker with options."""
        for opt in opts:
            opt(self._opts)
    
    async def connect(self) -> None:
        """Connect to the broker."""
        async with self._lock:
            if self._connected:
                return
            
            # Generate address similar to go-micro: use 127.0.0.1 to avoid scan of all network interfaces
            addr = "127.0.0.1"
            i = random.randint(0, 19999)
            # Set addr with port
            port = 10000 + i
            self._addr = f"{addr}:{port}"
            self._connected = True
    
    async def disconnect(self) -> None:
        """Disconnect from the broker."""
        async with self._lock:
            if not self._connected:
                return
            
            self._connected = False
    
    async def publish(self, topic: str, msg: Message, *opts) -> None:
        """Publish a message to a topic."""
        async with self._lock:
            if not self._connected:
                raise RuntimeError("not connected")
            
            subs = self._subscribers.get(topic, [])
        
        if not subs:
            return
        
        # Prepare message for publishing
        v = None
        if self._opts.codec is not None:
            try:
                buf = self._opts.codec.marshal(msg)
                v = buf
            except Exception as e:
                raise e
        else:
            v = msg
        
        # Create event
        p = MemoryEvent(
            topic=topic,
            message=v,
            opts=self._opts
        )
        
        # Send to all subscribers
        for sub in subs:
            try:
                if asyncio.iscoroutinefunction(sub._handler):
                    await sub._handler(p)
                else:
                    # Handle sync handler
                    await asyncio.to_thread(sub._handler, p)
            except Exception as e:
                p._error = e
                if self._opts.error_handler:
                    try:
                        if asyncio.iscoroutinefunction(self._opts.error_handler):
                            await self._opts.error_handler(p)
                        else:
                            await asyncio.to_thread(self._opts.error_handler, p)
                        continue
                    except Exception:
                        pass
                raise e
    
    async def subscribe(self, topic: str, handler: Union[Handler, AsyncHandler], *opts) -> Subscriber:
        """Subscribe to a topic with handler."""
        async with self._lock:
            if not self._connected:
                raise RuntimeError("not connected")
        
        # Parse subscribe options
        options = SubscribeOptions()
        for opt in opts:
            if callable(opt):
                opt(options)
        
        # Create subscriber
        exit_chan = asyncio.Event()
        sub_id = str(uuid.uuid4())
        
        sub = MemorySubscriber(
            opts=options,
            exit_chan=exit_chan,
            handler=handler,
            id=sub_id,
            topic=topic
        )
        
        async with self._lock:
            if topic not in self._subscribers:
                self._subscribers[topic] = []
            self._subscribers[topic].append(sub)
        
        # Start cleanup task
        async def cleanup_task():
            await exit_chan.wait()
            async with self._lock:
                if topic in self._subscribers:
                    new_subscribers = []
                    for sb in self._subscribers[topic]:
                        if sb._id == sub_id:
                            continue
                        new_subscribers.append(sb)
                    self._subscribers[topic] = new_subscribers
        
        asyncio.create_task(cleanup_task())
        return sub
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return "memory"


def new_memory_broker(*opts: Option) -> MemoryBroker:
    """Create a new memory broker (corresponding to go-micro's NewMemoryBroker)."""
    options = new_options(*opts)
    
    # Initialize random seed
    random.seed(int(time.time() * 1000000000) % 2**32)
    
    return MemoryBroker(options)