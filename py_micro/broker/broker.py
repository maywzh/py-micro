"""Core broker interfaces and types for py-micro."""

from typing import Any, Dict, List, Optional, Callable, AsyncGenerator
from abc import ABC, abstractmethod
from pydantic import BaseModel, Field
import asyncio
from dataclasses import dataclass, field
from ssl import SSLContext


class Message(BaseModel):
    """Message represents a message in the broker."""
    body: bytes
    headers: Dict[str, str] = Field(default_factory=dict, alias="Header")
    
    class Config:
        arbitrary_types_allowed = True


class Event(BaseModel):
    """Event for broker subscription."""
    topic: str
    message: Message
    error: Optional[Exception] = None
    
    class Config:
        arbitrary_types_allowed = True
    
    def ack(self) -> None:
        """Acknowledge the message."""
        # Default implementation - can be overridden by specific brokers
        pass
    
    def get_error(self) -> Optional[Exception]:
        """Get the error if any."""
        return self.error


# Type aliases for handlers
Handler = Callable[[Event], None]
AsyncHandler = Callable[[Event], Any]


class Subscriber(ABC):
    """Abstract subscriber interface."""
    
    @abstractmethod
    async def unsubscribe(self) -> None:
        """Unsubscribe from topic."""
        pass
    
    @abstractmethod
    def topic(self) -> str:
        """Get topic name."""
        pass
    
    @abstractmethod
    def options(self) -> Dict[str, Any]:
        """Get subscription options."""
        pass


class Publication(ABC):
    """Abstract publication interface."""
    
    @abstractmethod
    def topic(self) -> str:
        """Get topic name."""
        pass
    
    @abstractmethod
    def message(self) -> Message:
        """Get message."""
        pass
    
    @abstractmethod
    def ack(self) -> None:
        """Acknowledge the message."""
        pass
    
    @abstractmethod
    def error(self) -> Optional[Exception]:
        """Get any error associated with the publication."""
        pass


class Broker(ABC):
    """Abstract broker interface for message publishing and subscription."""
    
    @abstractmethod
    async def init(self, **kwargs) -> None:
        """Initialize the broker."""
        pass
    
    @abstractmethod
    async def connect(self) -> None:
        """Connect to the broker."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Disconnect from the broker."""
        pass
    
    @abstractmethod
    async def publish(self, topic: str, message: Message, **kwargs) -> None:
        """Publish a message to a topic."""
        pass
    
    @abstractmethod
    async def subscribe(self, topic: str, handler: AsyncHandler, **kwargs) -> Subscriber:
        """Subscribe to a topic with handler."""
        pass
    
    @abstractmethod
    def address(self) -> str:
        """Get broker address."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return the name of the implementation."""
        pass
    
    @abstractmethod
    def options(self) -> 'Options':
        """Get broker options."""
        pass


@dataclass
class Options:
    """Broker options corresponding to go-micro's Options struct."""
    codec: Optional[Any] = None  # Marshaler interface
    logger: Optional[Any] = None  # Logger interface
    registry: Optional[Any] = None  # Registry interface
    context: Optional[Dict[str, Any]] = field(default_factory=dict)
    error_handler: Optional[AsyncHandler] = None
    tls_config: Optional[SSLContext] = None
    addrs: List[str] = field(default_factory=list)
    secure: bool = False


@dataclass
class PublishOptions:
    """Publish options corresponding to go-micro's PublishOptions struct."""
    context: Optional[Dict[str, Any]] = field(default_factory=dict)


@dataclass
class SubscribeOptions:
    """Subscribe options corresponding to go-micro's SubscribeOptions struct."""
    context: Optional[Dict[str, Any]] = field(default_factory=dict)
    queue: str = ""
    auto_ack: bool = True


# Option function types
Option = Callable[[Options], None]
PublishOption = Callable[[PublishOptions], None]
SubscribeOption = Callable[[SubscribeOptions], None]


def new_options(*opts: Option) -> Options:
    """Create new options with defaults."""
    options = Options()
    for opt in opts:
        opt(options)
    return options


def new_subscribe_options(*opts: SubscribeOption) -> SubscribeOptions:
    """Create new subscribe options with defaults."""
    options = SubscribeOptions(auto_ack=True)
    for opt in opts:
        opt(options)
    return options


def new_publish_options(*opts: PublishOption) -> PublishOptions:
    """Create new publish options with defaults."""
    options = PublishOptions()
    for opt in opts:
        opt(options)
    return options


# Option functions corresponding to go-micro's option functions
def addrs(*addresses: str) -> Option:
    """Set broker addresses."""
    def _option(o: Options) -> None:
        o.addrs = list(addresses)
    return _option


def codec(c: Any) -> Option:
    """Set codec for encoding/decoding."""
    def _option(o: Options) -> None:
        o.codec = c
    return _option


def disable_auto_ack() -> SubscribeOption:
    """Disable auto acknowledgment."""
    def _option(o: SubscribeOptions) -> None:
        o.auto_ack = False
    return _option


def error_handler(h: AsyncHandler) -> Option:
    """Set error handler."""
    def _option(o: Options) -> None:
        o.error_handler = h
    return _option


def queue(name: str) -> SubscribeOption:
    """Set queue name for subscription."""
    def _option(o: SubscribeOptions) -> None:
        o.queue = name
    return _option


def registry(r: Any) -> Option:
    """Set registry for clustering."""
    def _option(o: Options) -> None:
        o.registry = r
    return _option


def secure(b: bool) -> Option:
    """Set secure connection."""
    def _option(o: Options) -> None:
        o.secure = b
    return _option


def tls_config(t: SSLContext) -> Option:
    """Set TLS configuration."""
    def _option(o: Options) -> None:
        o.tls_config = t
    return _option


def logger(l: Any) -> Option:
    """Set logger."""
    def _option(o: Options) -> None:
        o.logger = l
    return _option


def subscribe_context(ctx: Dict[str, Any]) -> SubscribeOption:
    """Set subscribe context."""
    def _option(o: SubscribeOptions) -> None:
        o.context = ctx
    return _option


def publish_context(ctx: Dict[str, Any]) -> PublishOption:
    """Set publish context."""
    def _option(o: PublishOptions) -> None:
        o.context = ctx
    return _option


# Default broker will be set after HTTP broker is imported
default_broker: Optional[Broker] = None

# This will be set to HTTP broker after import, corresponding to go-micro's DefaultBroker
def set_default_broker(broker: Broker) -> None:
    """Set the default broker instance."""
    global default_broker
    default_broker = broker


# Global broker functions corresponding to go-micro's global functions
async def init(*opts: Option) -> None:
    """Initialize the default broker."""
    if default_broker:
        await default_broker.init(**{"options": new_options(*opts).__dict__})


async def connect() -> None:
    """Connect the default broker."""
    if default_broker:
        await default_broker.connect()


async def disconnect() -> None:
    """Disconnect the default broker."""
    if default_broker:
        await default_broker.disconnect()


async def publish(topic: str, msg: Message, *opts: PublishOption) -> None:
    """Publish using the default broker."""
    if default_broker:
        pub_opts = new_publish_options(*opts)
        await default_broker.publish(topic, msg, **pub_opts.__dict__)


async def subscribe(topic: str, handler: AsyncHandler, *opts: SubscribeOption) -> Optional[Subscriber]:
    """Subscribe using the default broker."""
    if default_broker:
        sub_opts = new_subscribe_options(*opts)
        return await default_broker.subscribe(topic, handler, **sub_opts.__dict__)
    return None


def string() -> str:
    """Return the name of the default broker."""
    if default_broker:
        return default_broker.string()
    return "none"