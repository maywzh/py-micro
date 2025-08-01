"""Core server interfaces and implementations for py-micro.

This module provides the core server interfaces that match go-micro's server package.
Corresponds to go-micro/server/server.go
"""

import asyncio
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union, AsyncGenerator
from dataclasses import dataclass
import uuid
import time
from datetime import timedelta

from ..codec import codec
from ..logger import logger
from ..registry import registry
from ..broker import broker
from ..transport import transport


# Default values matching go-micro
DefaultAddress = ":0"
DefaultName = "py.micro.server"
DefaultVersion = "latest"
DefaultId = str(uuid.uuid4())
DefaultRegisterInterval = timedelta(seconds=30)
DefaultRegisterTTL = timedelta(seconds=90)


class Server(ABC):
    """Server is a simple micro server abstraction.
    
    Corresponds to go-micro Server interface.
    """
    
    @abstractmethod
    async def init(self, *options: 'Option') -> None:
        """Initialize options.
        
        Corresponds to Init(...Option) error
        """
        pass
    
    @abstractmethod
    def options(self) -> 'Options':
        """Retrieve the options.
        
        Corresponds to Options() Options
        """
        pass
    
    @abstractmethod
    async def handle(self, handler: 'Handler') -> None:
        """Register a handler.
        
        Corresponds to Handle(Handler) error
        """
        pass
    
    @abstractmethod
    def new_handler(self, interface: Any, *options: 'HandlerOption') -> 'Handler':
        """Create a new handler.
        
        Corresponds to NewHandler(interface{}, ...HandlerOption) Handler
        """
        pass
    
    @abstractmethod
    def new_subscriber(self, topic: str, interface: Any, *options: 'SubscriberOption') -> 'Subscriber':
        """Create a new subscriber.
        
        Corresponds to NewSubscriber(string, interface{}, ...SubscriberOption) Subscriber
        """
        pass
    
    @abstractmethod
    async def subscribe(self, subscriber: 'Subscriber') -> None:
        """Register a subscriber.
        
        Corresponds to Subscribe(Subscriber) error
        """
        pass
    
    @abstractmethod
    async def start(self) -> None:
        """Start the server.
        
        Corresponds to Start() error
        """
        pass
    
    @abstractmethod
    async def stop(self) -> None:
        """Stop the server.
        
        Corresponds to Stop() error
        """
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Server implementation.
        
        Corresponds to String() string
        """
        pass


class Router(ABC):
    """Router handle serving messages.
    
    Corresponds to go-micro Router interface.
    """
    
    @abstractmethod
    async def process_message(self, ctx: Dict[str, Any], message: 'Message') -> None:
        """ProcessMessage processes a message.
        
        Corresponds to ProcessMessage(context.Context, Message) error
        """
        pass
    
    @abstractmethod
    async def serve_request(self, ctx: Dict[str, Any], request: 'Request', response: 'Response') -> None:
        """ServeRequest processes a request to completion.
        
        Corresponds to ServeRequest(context.Context, Request, Response) error
        """
        pass


class Message(ABC):
    """Message is an async message interface.
    
    Corresponds to go-micro Message interface.
    """
    
    @abstractmethod
    def topic(self) -> str:
        """Topic of the message.
        
        Corresponds to Topic() string
        """
        pass
    
    @abstractmethod
    def payload(self) -> Any:
        """The decoded payload value.
        
        Corresponds to Payload() interface{}
        """
        pass
    
    @abstractmethod
    def content_type(self) -> str:
        """The content type of the payload.
        
        Corresponds to ContentType() string
        """
        pass
    
    @abstractmethod
    def header(self) -> Dict[str, str]:
        """The raw headers of the message.
        
        Corresponds to Header() map[string]string
        """
        pass
    
    @abstractmethod
    def body(self) -> bytes:
        """The raw body of the message.
        
        Corresponds to Body() []byte
        """
        pass
    
    @abstractmethod
    def codec(self) -> codec.Reader:
        """Codec used to decode the message.
        
        Corresponds to Codec() codec.Reader
        """
        pass


class Request(ABC):
    """Request is a synchronous request interface.
    
    Corresponds to go-micro Request interface.
    """
    
    @abstractmethod
    def service(self) -> str:
        """Service name requested.
        
        Corresponds to Service() string
        """
        pass
    
    @abstractmethod
    def method(self) -> str:
        """The action requested.
        
        Corresponds to Method() string
        """
        pass
    
    @abstractmethod
    def endpoint(self) -> str:
        """Endpoint name requested.
        
        Corresponds to Endpoint() string
        """
        pass
    
    @abstractmethod
    def content_type(self) -> str:
        """Content type provided.
        
        Corresponds to ContentType() string
        """
        pass
    
    @abstractmethod
    def header(self) -> Dict[str, str]:
        """Header of the request.
        
        Corresponds to Header() map[string]string
        """
        pass
    
    @abstractmethod
    def body(self) -> Any:
        """Body is the initial decoded value.
        
        Corresponds to Body() interface{}
        """
        pass
    
    @abstractmethod
    async def read(self) -> bytes:
        """Read the undecoded request body.
        
        Corresponds to Read() ([]byte, error)
        """
        pass
    
    @abstractmethod
    def codec(self) -> codec.Reader:
        """The encoded message stream.
        
        Corresponds to Codec() codec.Reader
        """
        pass
    
    @abstractmethod
    def stream(self) -> bool:
        """Indicates whether its a stream.
        
        Corresponds to Stream() bool
        """
        pass


class Response(ABC):
    """Response is the response writer for unencoded messages.
    
    Corresponds to go-micro Response interface.
    """
    
    @abstractmethod
    def codec(self) -> codec.Writer:
        """Encoded writer.
        
        Corresponds to Codec() codec.Writer
        """
        pass
    
    @abstractmethod
    def write_header(self, headers: Dict[str, str]) -> None:
        """Write the header.
        
        Corresponds to WriteHeader(map[string]string)
        """
        pass
    
    @abstractmethod
    async def write(self, data: bytes) -> None:
        """Write a response directly to the client.
        
        Corresponds to Write([]byte) error
        """
        pass


class Stream(ABC):
    """Stream represents a stream established with a client.
    
    A stream can be bidirectional which is indicated by the request.
    The last error will be left in Error().
    EOF indicates end of the stream.
    
    Corresponds to go-micro Stream interface.
    """
    
    @abstractmethod
    def context(self) -> Dict[str, Any]:
        """Context of the stream.
        
        Corresponds to Context() context.Context
        """
        pass
    
    @abstractmethod
    def request(self) -> Request:
        """Request of the stream.
        
        Corresponds to Request() Request
        """
        pass
    
    @abstractmethod
    async def send(self, msg: Any) -> None:
        """Send a message.
        
        Corresponds to Send(interface{}) error
        """
        pass
    
    @abstractmethod
    async def recv(self, msg: Any) -> None:
        """Receive a message.
        
        Corresponds to Recv(interface{}) error
        """
        pass
    
    @abstractmethod
    def error(self) -> Optional[Exception]:
        """Get the last error.
        
        Corresponds to Error() error
        """
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close the stream.
        
        Corresponds to Close() error
        """
        pass


class Handler(ABC):
    """Handler interface.
    
    Corresponds to go-micro Handler interface.
    """
    
    @abstractmethod
    def name(self) -> str:
        """Name of the handler.
        
        Corresponds to Name() string
        """
        pass
    
    @abstractmethod
    def handler(self) -> Any:
        """Handler function.
        
        Corresponds to Handler() interface{}
        """
        pass
    
    @abstractmethod
    def endpoints(self) -> List[registry.Endpoint]:
        """Endpoints of the handler.
        
        Corresponds to Endpoints() []*registry.Endpoint
        """
        pass
    
    @abstractmethod
    def options(self) -> 'HandlerOptions':
        """Options of the handler.
        
        Corresponds to Options() HandlerOptions
        """
        pass


class Subscriber(ABC):
    """Subscriber interface.
    
    Corresponds to go-micro Subscriber interface.
    """
    
    @abstractmethod
    def topic(self) -> str:
        """Topic of the subscriber.
        
        Corresponds to Topic() string
        """
        pass
    
    @abstractmethod
    def subscriber(self) -> Any:
        """Subscriber function.
        
        Corresponds to Subscriber() interface{}
        """
        pass
    
    @abstractmethod
    def endpoints(self) -> List[registry.Endpoint]:
        """Endpoints of the subscriber.
        
        Corresponds to Endpoints() []*registry.Endpoint
        """
        pass
    
    @abstractmethod
    def options(self) -> 'SubscriberOptions':
        """Options of the subscriber.
        
        Corresponds to Options() SubscriberOptions
        """
        pass


# Forward declarations for options
class Options:
    """Server options."""
    pass

class HandlerOptions:
    """Handler options."""
    pass

class SubscriberOptions:
    """Subscriber options."""
    pass


# Option types
Option = Callable[[Options], Options]
HandlerOption = Callable[[HandlerOptions], HandlerOptions]
SubscriberOption = Callable[[SubscriberOptions], SubscriberOptions]


# Global variables (to be initialized by implementations)
DefaultServer: Optional[Server] = None
DefaultRouter: Optional[Router] = None
NewServer: Optional[Callable[..., Server]] = None


# Module-level functions that delegate to DefaultServer
async def init(*options: Option) -> None:
    """Initialize the default server.
    
    Corresponds to Init(opt ...Option)
    """
    if DefaultServer:
        await DefaultServer.init(*options)


def default_options() -> Options:
    """Get default options.
    
    Corresponds to DefaultOptions() Options
    """
    # Implementation will be provided by concrete server
    pass


def new_router() -> Router:
    """Create a new router.
    
    Corresponds to NewRouter() *router
    """
    if DefaultRouter:
        return DefaultRouter
    raise NotImplementedError("DefaultRouter not set")


def new_subscriber(topic: str, handler: Any, *options: SubscriberOption) -> Subscriber:
    """Create a new subscriber.
    
    Corresponds to NewSubscriber(topic string, h interface{}, opts ...SubscriberOption) Subscriber
    """
    if DefaultServer:
        return DefaultServer.new_subscriber(topic, handler, *options)
    raise NotImplementedError("DefaultServer not set")


def new_handler(handler: Any, *options: HandlerOption) -> Handler:
    """Create a new handler.
    
    Corresponds to NewHandler(h interface{}, opts ...HandlerOption) Handler
    """
    if DefaultServer:
        return DefaultServer.new_handler(handler, *options)
    raise NotImplementedError("DefaultServer not set")


async def handle(handler: Handler) -> None:
    """Register a handler.
    
    Corresponds to Handle(h Handler) error
    """
    if DefaultServer:
        await DefaultServer.handle(handler)
    else:
        raise NotImplementedError("DefaultServer not set")


async def subscribe(subscriber: Subscriber) -> None:
    """Register a subscriber.
    
    Corresponds to Subscribe(s Subscriber) error
    """
    if DefaultServer:
        await DefaultServer.subscribe(subscriber)
    else:
        raise NotImplementedError("DefaultServer not set")


async def run() -> None:
    """Run the server with signal handling.
    
    Corresponds to Run() error
    """
    if DefaultServer:
        # Start the server
        await DefaultServer.start()
        
        # Wait for shutdown signal
        try:
            # In a real implementation, this would wait for SIGINT/SIGTERM
            await asyncio.Event().wait()
        except KeyboardInterrupt:
            pass
        finally:
            await DefaultServer.stop()
    else:
        raise NotImplementedError("DefaultServer not set")


async def start() -> None:
    """Start the server.
    
    Corresponds to Start() error
    """
    if DefaultServer:
        await DefaultServer.start()
    else:
        raise NotImplementedError("DefaultServer not set")


async def stop() -> None:
    """Stop the server.
    
    Corresponds to Stop() error
    """
    if DefaultServer:
        await DefaultServer.stop()
    else:
        raise NotImplementedError("DefaultServer not set")


def string() -> str:
    """Get server string representation.
    
    Corresponds to String() string
    """
    if DefaultServer:
        return DefaultServer.string()
    return "py.micro.server"