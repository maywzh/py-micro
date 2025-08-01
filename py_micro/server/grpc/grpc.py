"""gRPC server implementation for py-micro."""

import asyncio
import threading
import time
from typing import Any, Dict, List, Optional, Callable

import grpc
from grpc import aio as grpc_aio

from ...broker import Broker, Subscriber as BrokerSubscriber
from ...cmd import default_servers
from ...errors import InternalError
from ...logger import Logger
from ...metadata import new_context
from ...registry import Registry, Service as RegistryService
from ...server import (
    Server, Options, Handler, Subscriber, 
    HandlerOption, SubscriberOption, Option
)
from ...util.addr import extract
from ...util.backoff import exponential
from ...util.net import listen

from .codec import default_grpc_codecs, WrapCodec, JsonCodec, ProtoCodec, BytesCodec
from .handler import new_rpc_handler
from .options import new_options
from .subscriber import new_subscriber, validate_subscriber, create_sub_handler
from .util import wait, convert_code

# Constants
DEFAULT_MAX_MSG_SIZE = 1024 * 1024 * 4  # 4MB
DEFAULT_CONTENT_TYPE = "application/grpc"

# Register default server
default_servers["grpc"] = lambda *opts: new_server(*opts)


class GrpcRouter:
    """gRPC router for handling requests and messages."""
    
    def __init__(self, h: Callable = None, m: Callable = None):
        self.h = h  # Request handler
        self.m = m  # Message handler
    
    def process_message(self, ctx: Dict[str, Any], msg: Any) -> Optional[Exception]:
        """Process message."""
        if self.m:
            return self.m(ctx, msg)
        return None
    
    def serve_request(self, ctx: Dict[str, Any], req: Any, rsp: Any) -> Optional[Exception]:
        """Serve request."""
        if self.h:
            return self.h(ctx, req, rsp)
        return None


class GrpcServer(Server):
    """gRPC server implementation."""
    
    def __init__(self, opts: Options):
        self._opts = opts
        self._rpc = None  # RServer equivalent
        self._srv = None  # grpc.Server
        self._exit = asyncio.Queue()  # Exit channel
        self._wg = None  # Wait group
        self._lock = threading.RLock()
        self._handlers = {}  # Map of handlers
        self._subscribers = {}  # Map of subscribers
        self._started = False
        self._registered = False
        self._rsvc = None  # Registry service
        
        # Initialize wait group from context
        self._wg = wait(opts.context)
        
        # Configure the server
        self._configure()
    
    def _configure(self, *opts: Option) -> None:
        """Configure the gRPC server."""
        # Apply additional options
        for opt in opts:
            opt(self._opts)
        
        # Register codecs if grpc is available
        if grpc:
            # Register default codecs
            pass  # Codec registration would be done here
    
    def _get_max_msg_size(self) -> int:
        """Get maximum message size."""
        if hasattr(self._opts, 'context') and self._opts.context:
            max_msg_size = self._opts.context.get('max_msg_size')
            if max_msg_size:
                return max_msg_size
        return DEFAULT_MAX_MSG_SIZE
    
    def _get_credentials(self) -> Any:
        """Get transport credentials."""
        if hasattr(self._opts, 'tls_config') and self._opts.tls_config:
            # Return TLS credentials if available
            return None  # Placeholder
        return None
    
    def _get_grpc_options(self) -> List[Any]:
        """Get gRPC server options."""
        opts = []
        
        # Add max message size
        max_msg_size = self._get_max_msg_size()
        if grpc:
            opts.extend([
                ('grpc.max_receive_message_length', max_msg_size),
                ('grpc.max_send_message_length', max_msg_size)
            ])
        
        return opts
    
    def _get_listener(self) -> Any:
        """Get network listener."""
        if hasattr(self._opts, 'context') and self._opts.context:
            listener = self._opts.context.get('listener')
            if listener:
                return listener
        return None
    
    def _get_grpc_server(self) -> Any:
        """Get gRPC server instance."""
        if hasattr(self._opts, 'context') and self._opts.context:
            server = self._opts.context.get('server')
            if server:
                return server
        return None
    
    def _new_grpc_codec(self, content_type: str) -> Any:
        """Create new gRPC codec."""
        codec = default_grpc_codecs.get(content_type)
        if codec:
            return codec
        return default_grpc_codecs.get(DEFAULT_CONTENT_TYPE)
    
    def options(self) -> Options:
        """Return server options."""
        with self._lock:
            return self._opts
    
    def init(self, *opts: Option) -> Optional[Exception]:
        """Initialize server with options."""
        self._configure(*opts)
        return None
    
    def new_handler(self, h: Any, *opts: HandlerOption) -> Handler:
        """Create new handler."""
        return new_rpc_handler(h, *opts)
    
    def handle(self, h: Handler) -> Optional[Exception]:
        """Register handler."""
        with self._lock:
            self._handlers[h.name()] = h
        return None
    
    def new_subscriber(self, topic: str, sb: Any, *opts: SubscriberOption) -> Subscriber:
        """Create new subscriber."""
        return new_subscriber(topic, sb, *opts)
    
    def subscribe(self, sb: Subscriber) -> Optional[Exception]:
        """Register subscriber."""
        # Validate subscriber
        err = validate_subscriber(sb)
        if err:
            return err
        
        with self._lock:
            if sb not in self._subscribers:
                self._subscribers[sb] = []
            
            # Create broker handler
            handler = create_sub_handler(sb, self._opts, self._opts.logger, self._new_grpc_codec, self._wg)
            
            # Subscribe to broker
            if self._opts.broker:
                broker_sub = self._opts.broker.subscribe(sb.topic(), handler)
                if broker_sub:
                    self._subscribers[sb].append(broker_sub)
        
        return None
    
    def register(self) -> Optional[Exception]:
        """Register server with registry."""
        # Implementation would register service with registry
        with self._lock:
            self._registered = True
        return None
    
    def deregister(self) -> Optional[Exception]:
        """Deregister server from registry."""
        # Implementation would deregister service from registry
        with self._lock:
            self._registered = False
        return None
    
    def start(self) -> Optional[Exception]:
        """Start the gRPC server."""
        with self._lock:
            if self._started:
                return None
            
            # Create gRPC server if not exists
            if not self._srv and grpc:
                options = self._get_grpc_options()
                self._srv = grpc.server(
                    futures.ThreadPoolExecutor(max_workers=10),
                    options=options
                )
            
            # Start listening
            if self._srv:
                address = f"{self._opts.address}:{self._opts.port or 0}"
                self._srv.add_insecure_port(address)
                self._srv.start()
            
            self._started = True
        
        return None
    
    def stop(self) -> Optional[Exception]:
        """Stop the gRPC server."""
        with self._lock:
            if not self._started:
                return None
            
            # Stop gRPC server
            if self._srv:
                self._srv.stop(grace=30)
            
            # Unsubscribe from broker
            for sb, subs in self._subscribers.items():
                for sub in subs:
                    if hasattr(sub, 'unsubscribe'):
                        sub.unsubscribe()
            
            self._started = False
        
        return None
    
    def string(self) -> str:
        """Return string representation."""
        return "grpc"


def new_server(*opts: Option) -> Server:
    """Create new gRPC server."""
    options = new_options(*opts)
    return GrpcServer(options)


# Go-style aliases
grpcRouter = GrpcRouter
grpcServer = GrpcServer
newGRPCServer = new_server
NewServer = new_server