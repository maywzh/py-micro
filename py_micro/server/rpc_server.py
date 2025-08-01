"""RPC server implementation for py-micro."""

import asyncio
import threading
from typing import Any, Dict, Optional, List, Callable, Union
from abc import ABC, abstractmethod


# RWLock implementation for Python (synchronous version)
class RWLock:
    """Read-Write lock implementation."""
    
    def __init__(self):
        self._read_ready = threading.Condition(threading.RLock())
        self._readers = 0
    
    def reader_lock(self):
        """Acquire reader lock."""
        self._read_ready.acquire()
        try:
            self._readers += 1
        finally:
            self._read_ready.release()
    
    def reader_unlock(self):
        """Release reader lock."""
        self._read_ready.acquire()
        try:
            self._readers -= 1
            if self._readers == 0:
                self._read_ready.notifyAll()
        finally:
            self._read_ready.release()
    
    def writer_lock(self):
        """Acquire writer lock."""
        self._read_ready.acquire()
        while self._readers > 0:
            self._read_ready.wait()
    
    def writer_unlock(self):
        """Release writer lock."""
        self._read_ready.release()
    
    def reader(self):
        """Get reader lock context manager."""
        return _ReaderLock(self)
    
    def writer(self):
        """Get writer lock context manager."""
        return _WriterLock(self)


class _ReaderLock:
    """Reader lock context manager."""
    
    def __init__(self, rwlock: RWLock):
        self.rwlock = rwlock
    
    def __enter__(self):
        self.rwlock.reader_lock()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.rwlock.reader_unlock()


class _WriterLock:
    """Writer lock context manager."""
    
    def __init__(self, rwlock: RWLock):
        self.rwlock = rwlock
    
    def __enter__(self):
        self.rwlock.writer_lock()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.rwlock.writer_unlock()

from ..broker import Broker, Subscriber as BrokerSubscriber
from ..codec import Codec
from ..logger import Logger
from ..metadata import Metadata
from ..registry import Registry, Service as RegistryService, Node as RegistryNode, Endpoint as RegistryEndpoint
from ..transport import Transport, Socket as TransportSocket, Listener as TransportListener, Message as TransportMessage
from ..util.addr import get_addr
from ..util.backoff import Backoff
from ..util.net import get_net
from ..util.socket import Pool as SocketPool, Socket as UtilSocket

from .options import Options
from .router import Router, new_rpc_router
from .server_base import Server, Handler, Subscriber
from .wait_group import WaitGroup, wait


class RPCServer(Server):
    """RPC server implementation matching go-micro rpcServer."""
    
    def __init__(self, opts: Options):
        """Initialize RPC server."""
        self.opts = opts
        # Subscribe to service name
        self.subscriber: Optional[BrokerSubscriber] = None
        # Goal:
        # router Router
        self.router: Router = new_rpc_router()
        self.router.hdlr_wrappers = opts.hdlr_wrappers
        self.router.sub_wrappers = opts.sub_wrappers
        
        self.exit: asyncio.Queue = asyncio.Queue()
        
        self.handlers: Dict[str, Handler] = {}
        self.subscribers: Dict[Subscriber, List[BrokerSubscriber]] = {}
        # Graceful exit
        self.wg: Optional[WaitGroup] = wait(opts.context)
        # Cached service
        self.rsvc: Optional[RegistryService] = None
        
        # RWMutex equivalent
        self._rwlock = RWLock()
        # Marks the serve as started
        self.started = False
        # Used for first registration
        self.registered = False
    
    def init(self, *opts) -> Optional[Exception]:
        """Initialize server with options."""
        with self._rwlock.writer():
            for opt in opts:
                opt(self.opts)
            
            # update router if its the default
            if self.opts.router is None:
                r = new_rpc_router()
                r.hdlr_wrappers = self.opts.hdlr_wrappers
                r.service_map = self.router.service_map
                r.sub_wrappers = self.opts.sub_wrappers
                self.router = r
            
            self.rsvc = None
            return None
    
    def serve_conn(self, sock: TransportSocket) -> None:
        """Serve a single connection."""
        logger = self.opts.logger
        
        # Global error tracking
        gerr: Optional[Exception] = None
        
        # Keep track of Connection: close header
        close_conn = False
        
        # Streams are multiplexed on Micro-Stream or Micro-Id header
        pool = SocketPool()
        
        # Waitgroup to wait for processing to finish
        # A double waitgroup is used to block the global waitgroup incase it is
        # empty, but only wait for the local routines to finish with the local waitgroup.
        wg = WaitGroup(self.get_wg())
        
        def defer_func():
            # Only wait if there's no error
            if gerr is not None:
                try:
                    # Check if exit channel has data
                    self.exit.get_nowait()
                except asyncio.QueueEmpty:
                    # EOF is expected if the client closes the connection
                    if not isinstance(gerr, EOFError):
                        logger.log_error(f"error while serving connection: {gerr}")
            else:
                # Wait for all local goroutines to finish
                wg.wait()
            
            # Close the socket
            try:
                sock.close()
            except Exception as e:
                logger.log_error(f"error closing socket: {e}")
        
        # Defer cleanup
        try:
            # TODO: Implement the rest of ServeConn logic
            # This is a complex method that handles connection serving
            # For now, we'll implement a placeholder
            pass
        finally:
            defer_func()
    
    def new_handler(self, h: Any, *opts) -> Handler:
        """Create new handler."""
        return self.router.new_handler(h, *opts)
    
    def handle(self, h: Handler) -> Optional[Exception]:
        """Handle a handler."""
        with self._rwlock.writer():
            err = self.router.handle(h)
            if err is not None:
                return err
            
            self.handlers[h.name()] = h
            return None
    
    def register(self) -> Optional[Exception]:
        """Register service."""
        config = self.options()
        logger = config.logger
        
        # Registry function used to register the service
        reg_func = self.new_reg_func(config)
        
        # Directly register if service was cached
        rsvc = self.get_cached_service()
        if rsvc is not None:
            err = reg_func(rsvc)
            if err is not None:
                return Exception(f"failed to register service: {err}")
            return None
        
        # Only cache service if host IP valid
        addr, cache_service, err = self.get_addr(config)
        if err is not None:
            return err
        
        node = RegistryNode(
            # TODO: node id should be set better. Add native option to specify
            # host id through either config or ENV. Also look at logging of name.
            id=f"{config.name}-{config.id}",
            address=addr,
            metadata=self.new_node_metadata(config)
        )
        
        service = RegistryService(
            name=config.name,
            version=config.version,
            nodes=[node],
            endpoints=self.get_endpoints()
        )
        
        registered = self.is_registered()
        if not registered:
            logger.log_info(f"Registry [{config.registry.string()}] Registering node: {node.id}")
        
        # Register the service
        err = reg_func(service)
        if err is not None:
            return Exception(f"failed to register service: {err}")
        
        # Already registered? don't need to register subscribers
        if registered:
            return None
        
        with self._rwlock.writer():
            self.registered = True
            
            # Cache service
            if cache_service:
                self.rsvc = service
            
            # Set what we're advertising
            self.opts.advertise = addr
        
        return None
    
    def deregister(self) -> Optional[Exception]:
        """Deregister service."""
        config = self.options()
        logger = config.logger
        
        # Check if registered
        if not self.is_registered():
            return None
        
        # Registry function used to deregister the service
        dereg_func = self.new_dereg_func(config)
        
        # Deregister the service
        rsvc = self.get_cached_service()
        if rsvc is not None:
            err = dereg_func(rsvc)
            if err is not None:
                return Exception(f"failed to deregister service: {err}")
        
        with self._rwlock.writer():
            self.registered = False
            self.rsvc = None
        
        logger.log_info(f"Registry [{config.registry.string()}] Deregistering node: {config.name}-{config.id}")
        
        return None
    
    def start(self) -> Optional[Exception]:
        """Start the server."""
        if self.is_started():
            return None
        
        config = self.options()
        logger = config.logger
        
        # start listening on the listener
        listener, err = config.transport.listen(config.address, *config.listen_options)
        if err is not None:
            return err
        
        logger.log_info(f"Transport [{config.transport.string()}] Listening on {listener.addr()}")
        
        # swap address
        addr = self.swap_addr(config, listener.addr())
        
        # connect to the broker
        broker_name = config.broker.string()
        err = config.broker.connect()
        if err is not None:
            logger.log_error(f"Broker [{broker_name}] connect error: {err}")
            return err
        
        logger.log_info(f"Broker [{broker_name}] Connected to {config.broker.address()}")
        
        # Use RegisterCheck func before register
        err = self.opts.register_check(self.opts.context)
        if err is not None:
            logger.log_error(f"Server {config.name}-{config.id} register check error: {err}")
        else:
            err = self.register()
            if err is not None:
                # Perform initial registration
                logger.log_error(f"Server {config.name}-{config.id} register error: {err}")
        
        exit_chan = asyncio.Event()
        
        # Listen for connections
        asyncio.create_task(self.listen(listener, exit_chan))
        
        # Keep the service registered to registry
        asyncio.create_task(self.registrar(listener, addr, config, exit_chan))
        
        self.set_started(True)
        
        return None
    
    def stop(self) -> Optional[Exception]:
        """Stop the server."""
        if not self.is_started():
            return None
        
        # Create a future to wait for the result
        future = asyncio.Future()
        
        # Put the future in the exit queue
        asyncio.create_task(self.exit.put(future))
        
        # Wait for the result
        try:
            err = asyncio.run(future)
        except Exception as e:
            err = e
        
        self.set_started(False)
        
        return err
    
    def string(self) -> str:
        """Return server string representation."""
        return "mucp"
    
    def new_reg_func(self, config: Options) -> Callable[[RegistryService], Optional[Exception]]:
        """Create a new registry function used to register the service."""
        def reg_func(service: RegistryService) -> Optional[Exception]:
            # TODO: Implement registration logic
            return None
        return reg_func
    
    def new_dereg_func(self, config: Options) -> Callable[[RegistryService], Optional[Exception]]:
        """Create a new deregistry function used to deregister the service."""
        def dereg_func(service: RegistryService) -> Optional[Exception]:
            # TODO: Implement deregistration logic
            return None
        return dereg_func
    
    def get_addr(self, config: Options) -> tuple[str, bool, Optional[Exception]]:
        """Get server address."""
        # TODO: Implement address resolution logic
        return config.address, True, None
    
    def new_node_metadata(self, config: Options) -> Metadata:
        """Create new node metadata."""
        # TODO: Implement node metadata creation
        return Metadata()
    
    def get_endpoints(self) -> List[RegistryEndpoint]:
        """Get service endpoints."""
        # TODO: Implement endpoint collection
        return []
    
    async def listen(self, listener: TransportListener, exit_chan: asyncio.Event) -> None:
        """Listen for connections."""
        # TODO: Implement connection listening logic
        pass
    
    async def registrar(self, listener: TransportListener, addr: str, config: Options, exit_chan: asyncio.Event) -> None:
        """Keep the service registered to registry."""
        # TODO: Implement registry maintenance logic
        pass
    
    def serve_req(self, ctx, msg: TransportMessage, req, resp, rcodec: Codec) -> None:
        """Serve a request."""
        # TODO: Implement request serving logic
        pass
    
    def deferer(self, pool: SocketPool, psock: UtilSocket, wg: WaitGroup) -> None:
        """Defer cleanup."""
        # TODO: Implement cleanup logic
        pass
    
    def get_router(self) -> Router:
        """Get router."""
        return self.router
    
    # Helper methods
    def options(self) -> Options:
        """Get server options."""
        return self.opts
    
    def is_started(self) -> bool:
        """Check if server is started."""
        with self._rwlock.reader():
            return self.started
    
    def set_started(self, started: bool) -> None:
        """Set server started state."""
        with self._rwlock.writer():
            self.started = started
    
    def is_registered(self) -> bool:
        """Check if server is registered."""
        with self._rwlock.reader():
            return self.registered
    
    def get_cached_service(self) -> Optional[RegistryService]:
        """Get cached service."""
        with self._rwlock.reader():
            return self.rsvc
    
    def get_wg(self) -> Optional[WaitGroup]:
        """Get wait group."""
        return self.wg
    
    def swap_addr(self, config: Options, addr: str) -> str:
        """Swap address."""
        # TODO: Implement address swapping logic
        return addr


def new_rpc_server(*opts) -> Server:
    """Create a new RPC server."""
    options = Options()
    for opt in opts:
        opt(options)
    
    router = new_rpc_router()
    router.hdlr_wrappers = options.hdlr_wrappers
    router.sub_wrappers = options.sub_wrappers
    
    return RPCServer(options)