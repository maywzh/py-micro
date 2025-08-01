"""Server core interfaces and implementations for py-micro.

This module provides 1:1 mapping with go-micro/server package.
"""

import os
import signal
import time
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union
from dataclasses import dataclass, field

# Import dependencies that map to go-micro modules
from ..codec import Codec, Reader, Writer
from ..logger import Logger, DefaultLogger
from ..registry import Registry, Endpoint
from ..util.signal.signal import shutdown


class Server(ABC):
    """Server is a simple micro server abstraction.
    
    Maps to go-micro Server interface.
    """
    
    @abstractmethod
    def init(self, *options: 'Option') -> Optional[Exception]:
        """Initialize options."""
        pass
    
    @abstractmethod
    def options(self) -> 'Options':
        """Retrieve the options."""
        pass
    
    @abstractmethod
    def handle(self, handler: 'Handler') -> Optional[Exception]:
        """Register a handler."""
        pass
    
    @abstractmethod
    def new_handler(self, h: Any, *options: 'HandlerOption') -> 'Handler':
        """Create a new handler."""
        pass
    
    @abstractmethod
    def new_subscriber(self, topic: str, h: Any, *options: 'SubscriberOption') -> 'Subscriber':
        """Create a new subscriber."""
        pass
    
    @abstractmethod
    def subscribe(self, subscriber: 'Subscriber') -> Optional[Exception]:
        """Register a subscriber."""
        pass
    
    @abstractmethod
    def start(self) -> Optional[Exception]:
        """Start the server."""
        pass
    
    @abstractmethod
    def stop(self) -> Optional[Exception]:
        """Stop the server."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Server implementation."""
        pass


class Router(ABC):
    """Router handle serving messages.
    
    Maps to go-micro Router interface.
    """
    
    @abstractmethod
    def process_message(self, ctx: Any, message: 'Message') -> Optional[Exception]:
        """ProcessMessage processes a message."""
        pass
    
    @abstractmethod
    def serve_request(self, ctx: Any, request: 'Request', response: 'Response') -> Optional[Exception]:
        """ServeRequest processes a request to completion."""
        pass


class Message(ABC):
    """Message is an async message interface.
    
    Maps to go-micro Message interface.
    """
    
    @abstractmethod
    def topic(self) -> str:
        """Topic of the message."""
        pass
    
    @abstractmethod
    def payload(self) -> Any:
        """The decoded payload value."""
        pass
    
    @abstractmethod
    def content_type(self) -> str:
        """The content type of the payload."""
        pass
    
    @abstractmethod
    def header(self) -> Dict[str, str]:
        """The raw headers of the message."""
        pass
    
    @abstractmethod
    def body(self) -> bytes:
        """The raw body of the message."""
        pass
    
    @abstractmethod
    def codec(self) -> Reader:
        """Codec used to decode the message."""
        pass


class Request(ABC):
    """Request is a synchronous request interface.
    
    Maps to go-micro Request interface.
    """
    
    @abstractmethod
    def service(self) -> str:
        """Service name requested."""
        pass
    
    @abstractmethod
    def method(self) -> str:
        """The action requested."""
        pass
    
    @abstractmethod
    def endpoint(self) -> str:
        """Endpoint name requested."""
        pass
    
    @abstractmethod
    def content_type(self) -> str:
        """Content type provided."""
        pass
    
    @abstractmethod
    def header(self) -> Dict[str, str]:
        """Header of the request."""
        pass
    
    @abstractmethod
    def body(self) -> Any:
        """Body is the initial decoded value."""
        pass
    
    @abstractmethod
    def read(self) -> tuple[bytes, Optional[Exception]]:
        """Read the undecoded request body."""
        pass
    
    @abstractmethod
    def codec(self) -> Reader:
        """The encoded message stream."""
        pass
    
    @abstractmethod
    def stream(self) -> bool:
        """Indicates whether its a stream."""
        pass


class Response(ABC):
    """Response is the response writer for unencoded messages.
    
    Maps to go-micro Response interface.
    """
    
    @abstractmethod
    def codec(self) -> Writer:
        """Encoded writer."""
        pass
    
    @abstractmethod
    def write_header(self, headers: Dict[str, str]) -> None:
        """Write the header."""
        pass
    
    @abstractmethod
    def write(self, data: bytes) -> Optional[Exception]:
        """Write a response directly to the client."""
        pass


class Stream(ABC):
    """Stream represents a stream established with a client.
    
    A stream can be bidirectional which is indicated by the request.
    The last error will be left in Error().
    EOF indicates end of the stream.
    
    Maps to go-micro Stream interface.
    """
    
    @abstractmethod
    def context(self) -> Any:
        """Context of the stream."""
        pass
    
    @abstractmethod
    def request(self) -> Request:
        """Request of the stream."""
        pass
    
    @abstractmethod
    def send(self, msg: Any) -> Optional[Exception]:
        """Send a message."""
        pass
    
    @abstractmethod
    def recv(self, msg: Any) -> Optional[Exception]:
        """Receive a message."""
        pass
    
    @abstractmethod
    def error(self) -> Optional[Exception]:
        """Get the last error."""
        pass
    
    @abstractmethod
    def close(self) -> Optional[Exception]:
        """Close the stream."""
        pass


class Handler(ABC):
    """Handler interface represents a request handler.
    
    It's generated by passing any type of public concrete object with endpoints into server.NewHandler.
    Most will pass in a struct.
    
    Maps to go-micro Handler interface.
    """
    
    @abstractmethod
    def name(self) -> str:
        """Name of the handler."""
        pass
    
    @abstractmethod
    def handler(self) -> Any:
        """Handler object."""
        pass
    
    @abstractmethod
    def endpoints(self) -> List[Endpoint]:
        """Endpoints of the handler."""
        pass
    
    @abstractmethod
    def options(self) -> 'HandlerOptions':
        """Options of the handler."""
        pass


class Subscriber(ABC):
    """Subscriber interface represents a subscription to a given topic.
    
    Using a specific subscriber function or object with endpoints.
    It mirrors the handler in its behavior.
    
    Maps to go-micro Subscriber interface.
    """
    
    @abstractmethod
    def topic(self) -> str:
        """Topic of the subscriber."""
        pass
    
    @abstractmethod
    def subscriber(self) -> Any:
        """Subscriber object."""
        pass
    
    @abstractmethod
    def endpoints(self) -> List[Endpoint]:
        """Endpoints of the subscriber."""
        pass
    
    @abstractmethod
    def options(self) -> 'SubscriberOptions':
        """Options of the subscriber."""
        pass


# Type aliases for options
Option = Callable[['Options'], None]
HandlerOption = Callable[['HandlerOptions'], None]
SubscriberOption = Callable[['SubscriberOptions'], None]


# Default values - maps to go-micro defaults
DEFAULT_ADDRESS = ":0"
DEFAULT_NAME = "go.micro.server"
DEFAULT_VERSION = "latest"
DEFAULT_ID = str(uuid.uuid4())
DEFAULT_REGISTER_INTERVAL = 30.0  # 30 seconds
DEFAULT_REGISTER_TTL = 90.0  # 90 seconds

# Global variables - maps to go-micro globals
DefaultServer: Optional[Server] = None
DefaultRouter: Optional[Router] = None
NewServer: Callable[..., Server] = None  # Will be set to NewRPCServer


@dataclass
class Options:
    """Server options - maps to go-micro Options struct."""
    logger: Logger = field(default_factory=lambda: DefaultLogger)
    broker: Optional[Any] = None  # broker.Broker
    registry: Optional[Registry] = None
    tracer: Optional[Any] = None  # trace.Tracer
    transport: Optional[Any] = None  # transport.Transport
    context: Optional[Any] = None
    router: Optional[Router] = None
    register_check: Optional[Callable[[Any], bool]] = None
    metadata: Dict[str, str] = field(default_factory=dict)
    tls_config: Optional[Any] = None  # tls.Config equivalent
    codecs: Dict[str, Callable[[], Codec]] = field(default_factory=dict)
    name: str = DEFAULT_NAME
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    version: str = DEFAULT_VERSION
    advertise: str = ""
    address: str = DEFAULT_ADDRESS
    hdlr_wrappers: List[Any] = field(default_factory=list)  # HandlerWrapper
    listen_options: List[Any] = field(default_factory=list)  # transport.ListenOption
    sub_wrappers: List[Any] = field(default_factory=list)  # SubscriberWrapper
    register_interval: float = DEFAULT_REGISTER_INTERVAL
    register_ttl: float = DEFAULT_REGISTER_TTL


@dataclass
class HandlerOptions:
    """Handler options - maps to go-micro HandlerOptions."""
    metadata: Dict[str, str] = field(default_factory=dict)
    internal: bool = False


@dataclass
class SubscriberOptions:
    """Subscriber options - maps to go-micro SubscriberOptions."""
    auto_ack: bool = True
    queue: str = ""
    internal: bool = False
    context: Optional[Any] = None


def DefaultOptions() -> Options:
    """DefaultOptions returns config options for the default service.
    
    Maps to go-micro DefaultOptions function.
    """
    global DefaultServer
    if DefaultServer is None:
        DefaultServer = new_rpc_server()
    return DefaultServer.options()


def Init(*options: Option) -> None:
    """Init initializes the default server.
    
    Maps to go-micro Init function.
    """
    global DefaultServer
    if DefaultServer is None:
        DefaultServer = new_rpc_server(*options)
    DefaultServer.init(*options)


def NewRouter() -> Router:
    """NewRouter returns a new router.
    
    Maps to go-micro NewRouter function.
    """
    return new_rpc_router()


def NewSubscriber(topic: str, h: Any, *options: SubscriberOption) -> Subscriber:
    """NewSubscriber creates a new subscriber interface with the given topic.
    
    Maps to go-micro NewSubscriber function.
    """
    global DefaultServer
    if DefaultServer is None:
        DefaultServer = new_rpc_server()
    return DefaultServer.new_subscriber(topic, h, *options)


def NewHandler(h: Any, *options: HandlerOption) -> Handler:
    """NewHandler creates a new handler interface using the default server.
    
    Maps to go-micro NewHandler function.
    """
    global DefaultServer
    if DefaultServer is None:
        DefaultServer = new_rpc_server()
    return DefaultServer.new_handler(h, *options)


def Handle(h: Handler) -> None:
    """Handle registers a handler interface with the default server.
    
    Maps to go-micro Handle function.
    """
    global DefaultServer
    if DefaultServer is None:
        DefaultServer = new_rpc_server()
    DefaultServer.handle(h)


def Subscribe(s: Subscriber) -> None:
    """Subscribe registers a subscriber interface with the default server.
    
    Maps to go-micro Subscribe function.
    """
    global DefaultServer
    if DefaultServer is None:
        DefaultServer = new_rpc_server()
    DefaultServer.subscribe(s)


def Run() -> None:
    """Run starts the default server and waits for a kill signal.
    
    Maps to go-micro Run function.
    """
    Start()
    
    # Wait for shutdown signal
    import signal
    import threading
    
    stop_event = threading.Event()
    
    def signal_handler(signum, frame):
        stop_event.set()
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        stop_event.wait()
    finally:
        Stop()


def Start() -> None:
    """Start starts the default server.
    
    Maps to go-micro Start function.
    """
    global DefaultServer
    if DefaultServer is None:
        DefaultServer = new_rpc_server()
    
    config = DefaultServer.options()
    config.logger.info(f"Starting server {config.name} id {config.id}")
    DefaultServer.start()


def Stop() -> None:
    """Stop stops the default server.
    
    Maps to go-micro Stop function.
    """
    global DefaultServer
    if DefaultServer is not None:
        DefaultServer.options().logger.info("Stopping server")
        DefaultServer.stop()


def String() -> str:
    """String returns name of Server implementation.
    
    Maps to go-micro String function.
    """
    global DefaultServer
    if DefaultServer is None:
        return "unknown"
    return DefaultServer.string()


# Forward declarations - will be implemented in other files
def new_rpc_server(*options: Option) -> Server:
    """NewRPCServer creates a new RPC server.
    
    Maps to go-micro NewRPCServer function.
    """
    # TODO: Import from rpc_server module
    raise NotImplementedError("new_rpc_server not implemented yet")


def new_rpc_router() -> Router:
    """NewRPCRouter creates a new RPC router.
    
    Maps to go-micro newRpcRouter function.
    """
    # TODO: Import from rpc_router module
    raise NotImplementedError("new_rpc_router not implemented yet")


# Set the default new_server function
new_server = new_rpc_server

# Initialize default values
default_router = None  # Will be set when new_rpc_router is implemented