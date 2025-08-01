"""Go Server Adapter for py-micro server.

This module provides Go-style server interface adaptation that enables
1:1 compatibility between go-micro/server and py-micro/server.
"""

import asyncio
import inspect
import logging
from typing import Any, Callable, Dict, List, Optional, Type, Union
from functools import wraps
from contextlib import asynccontextmanager

from .rpc_event import Event, RequestEvent, ResponseEvent, GoError
from .rpc_events import EventManager, get_event_manager
from .rpc_handler import RPCHandler, HandlerError
from .rpc_helper import NamingConverter, TypeChecker, ReflectionUtils
from .rpc_util import PerformanceMonitor, get_performance_monitor
from .server_base import ServerBase
from .options import ServerOptions, HandlerOptions


logger = logging.getLogger(__name__)


class GoContext:
    """Go-style context implementation for Python."""
    
    def __init__(self, request_id: str = None, metadata: Optional[Dict[str, Any]] = None):
        self.request_id = request_id or f"req_{id(self)}"
        self.metadata = metadata or {}
        self.cancelled = False
        self.deadline = None
        self._values: Dict[str, Any] = {}
    
    def value(self, key: str) -> Any:
        """Get value from context (Go-style)."""
        return self._values.get(key)
    
    def with_value(self, key: str, value: Any) -> 'GoContext':
        """Create new context with value (Go-style)."""
        new_ctx = GoContext(self.request_id, self.metadata.copy())
        new_ctx._values = self._values.copy()
        new_ctx._values[key] = value
        return new_ctx
    
    def done(self) -> bool:
        """Check if context is done (Go-style)."""
        return self.cancelled
    
    def cancel(self) -> None:
        """Cancel context (Go-style)."""
        self.cancelled = True
    
    def err(self) -> Optional[GoError]:
        """Get context error (Go-style)."""
        if self.cancelled:
            return GoError("context cancelled")
        return None


class GoTypeConverter:
    """Converts between Go and Python types."""
    
    @staticmethod
    def go_error_to_python(err: Optional[GoError]) -> Optional[Exception]:
        """Convert Go error to Python exception.
        
        Args:
            err: Go error or None
        
        Returns:
            Python exception or None
        """
        if err is None:
            return None
        return HandlerError(str(err))
    
    @staticmethod
    def python_exception_to_go_error(exc: Optional[Exception]) -> Optional[GoError]:
        """Convert Python exception to Go error.
        
        Args:
            exc: Python exception or None
        
        Returns:
            Go error or None
        """
        if exc is None:
            return None
        return GoError(str(exc))
    
    @staticmethod
    def convert_method_name(name: str, go_to_python: bool = True) -> str:
        """Convert method name between Go and Python conventions.
        
        Args:
            name: Method name to convert
            go_to_python: If True, convert Go to Python; otherwise Python to Go
        
        Returns:
            Converted method name
        """
        if go_to_python:
            return NamingConverter.go_method_to_python(name)
        else:
            return NamingConverter.python_method_to_go(name)
    
    @staticmethod
    def convert_options(options: Dict[str, Any]) -> Dict[str, Any]:
        """Convert options between Go and Python formats.
        
        Args:
            options: Options dictionary
        
        Returns:
            Converted options
        """
        converted = {}
        for key, value in options.items():
            # Convert key from Go to Python naming
            python_key = NamingConverter.go_method_to_python(key)
            converted[python_key] = value
        return converted


class GoInterfaceProxy:
    """Proxy for Go-style interface methods."""
    
    def __init__(self, target: Any, adapter: 'GoServerAdapter'):
        self.target = target
        self.adapter = adapter
        self._method_cache: Dict[str, Callable] = {}
    
    def __getattr__(self, name: str) -> Callable:
        """Dynamically proxy method calls.
        
        Args:
            name: Method name (Go-style)
        
        Returns:
            Proxied method
        """
        if name in self._method_cache:
            return self._method_cache[name]
        
        # Convert Go method name to Python
        python_name = GoTypeConverter.convert_method_name(name, go_to_python=True)
        
        if hasattr(self.target, python_name):
            original_method = getattr(self.target, python_name)
            proxied_method = self._create_proxied_method(original_method, name)
            self._method_cache[name] = proxied_method
            return proxied_method
        
        raise AttributeError(f"'{type(self.target).__name__}' object has no attribute '{name}'")
    
    def _create_proxied_method(self, original_method: Callable, go_name: str) -> Callable:
        """Create proxied method with Go-style signature.
        
        Args:
            original_method: Original Python method
            go_name: Go-style method name
        
        Returns:
            Proxied method
        """
        @wraps(original_method)
        async def proxied(*args, **kwargs):
            try:
                # Convert arguments if needed
                converted_kwargs = GoTypeConverter.convert_options(kwargs)
                
                # Call original method
                if asyncio.iscoroutinefunction(original_method):
                    result = await original_method(*args, **converted_kwargs)
                else:
                    result = original_method(*args, **converted_kwargs)
                
                # Return Go-style result (value, error)
                return result, None
            
            except Exception as e:
                # Return Go-style error
                go_error = GoTypeConverter.python_exception_to_go_error(e)
                return None, go_error
        
        return proxied


class GoServerAdapter:
    """Main adapter class for Go-style server interface.
    
    Provides Go-compatible methods and error handling while
    delegating to Python server implementation.
    """
    
    def __init__(self, python_server: Optional[ServerBase] = None):
        self.python_server = python_server
        self.event_manager = get_event_manager()
        self.performance_monitor = get_performance_monitor()
        self.handlers: Dict[str, RPCHandler] = {}
        self.subscribers: Dict[str, Callable] = {}
        self.options = ServerOptions()
        self._running = False
        self._proxy_cache: Dict[str, GoInterfaceProxy] = {}
    
    # Go-style server interface methods
    
    async def Init(self, *opts) -> Optional[GoError]:
        """Initialize server with options (Go-style).
        
        Args:
            *opts: Server options
        
        Returns:
            Error if initialization fails, None otherwise
        """
        try:
            # Apply options
            for opt in opts:
                if callable(opt):
                    opt(self.options)
            
            # Initialize Python server if provided
            if self.python_server:
                await self.python_server.init()
            
            # Initialize event manager
            await self.event_manager.start()
            
            logger.info(f"GoServerAdapter initialized with options: {self.options}")
            return None
        
        except Exception as e:
            logger.error(f"Server initialization failed: {e}")
            return GoError(f"initialization failed: {e}")
    
    def Options(self) -> ServerOptions:
        """Get server options (Go-style).
        
        Returns:
            Server options
        """
        return self.options
    
    async def Handle(self, handler: RPCHandler) -> Optional[GoError]:
        """Register request handler (Go-style).
        
        Args:
            handler: RPC handler
        
        Returns:
            Error if registration fails, None otherwise
        """
        try:
            service_name = handler.service_name
            self.handlers[service_name] = handler
            
            # Set event manager for handler
            handler.set_event_manager(self.event_manager)
            
            # Initialize handler
            init_error = await handler.init()
            if init_error:
                return init_error
            
            logger.info(f"Registered handler for service: {service_name}")
            return None
        
        except Exception as e:
            logger.error(f"Handler registration failed: {e}")
            return GoError(f"handler registration failed: {e}")
    
    def NewHandler(self, interface: Any, *opts) -> tuple[RPCHandler, Optional[GoError]]:
        """Create new handler from interface (Go-style).
        
        Args:
            interface: Service interface
            *opts: Handler options
        
        Returns:
            Tuple of (handler, error)
        """
        try:
            # Extract service name from interface
            service_name = getattr(interface, '__name__', interface.__class__.__name__)
            
            # Create handler
            from .rpc_handler import SimpleRPCHandler
            handler = SimpleRPCHandler(service_name)
            
            # Register interface methods
            methods = ReflectionUtils.get_class_methods(interface.__class__ if hasattr(interface, '__class__') else interface)
            for method_name, method in methods.items():
                handler.register_method(method_name, method)
            
            # Apply options
            handler_options = HandlerOptions()
            for opt in opts:
                if callable(opt):
                    opt(handler_options)
            
            return handler, None
        
        except Exception as e:
            logger.error(f"Handler creation failed: {e}")
            return None, GoError(f"handler creation failed: {e}")
    
    async def Subscribe(self, subscriber: Callable, *opts) -> Optional[GoError]:
        """Register message subscriber (Go-style).
        
        Args:
            subscriber: Subscriber function
            *opts: Subscriber options
        
        Returns:
            Error if registration fails, None otherwise
        """
        try:
            # Extract topic from subscriber or options
            topic = getattr(subscriber, '_topic', 'default')
            
            # Register subscriber
            subscriber_id = f"subscriber_{len(self.subscribers)}"
            self.subscribers[subscriber_id] = subscriber
            
            # Subscribe to events
            self.event_manager.subscribe(
                subscriber_id,
                self._wrap_subscriber(subscriber),
                async_callback=True
            )
            
            logger.info(f"Registered subscriber for topic: {topic}")
            return None
        
        except Exception as e:
            logger.error(f"Subscriber registration failed: {e}")
            return GoError(f"subscriber registration failed: {e}")
    
    async def Start(self) -> Optional[GoError]:
        """Start server (Go-style).
        
        Returns:
            Error if start fails, None otherwise
        """
        try:
            if self._running:
                return GoError("server already running")
            
            # Start Python server if provided
            if self.python_server:
                await self.python_server.start()
            
            self._running = True
            logger.info("GoServerAdapter started")
            return None
        
        except Exception as e:
            logger.error(f"Server start failed: {e}")
            return GoError(f"start failed: {e}")
    
    async def Stop(self) -> Optional[GoError]:
        """Stop server (Go-style).
        
        Returns:
            Error if stop fails, None otherwise
        """
        try:
            if not self._running:
                return None
            
            # Cleanup handlers
            for handler in self.handlers.values():
                await handler.cleanup()
            
            # Stop event manager
            await self.event_manager.stop()
            
            # Stop Python server if provided
            if self.python_server:
                await self.python_server.stop()
            
            self._running = False
            logger.info("GoServerAdapter stopped")
            return None
        
        except Exception as e:
            logger.error(f"Server stop failed: {e}")
            return GoError(f"stop failed: {e}")
    
    def String(self) -> str:
        """Get server string representation (Go-style).
        
        Returns:
            Server string representation
        """
        return f"GoServerAdapter(running={self._running}, handlers={len(self.handlers)})"
    
    # Helper methods
    
    def _wrap_subscriber(self, subscriber: Callable) -> Callable:
        """Wrap subscriber for event handling.
        
        Args:
            subscriber: Original subscriber
        
        Returns:
            Wrapped subscriber
        """
        @wraps(subscriber)
        async def wrapped_subscriber(event: Event):
            try:
                if asyncio.iscoroutinefunction(subscriber):
                    await subscriber(event)
                else:
                    subscriber(event)
            except Exception as e:
                logger.error(f"Subscriber error: {e}")
        
        return wrapped_subscriber
    
    def get_proxy(self, interface: Any) -> GoInterfaceProxy:
        """Get Go-style proxy for interface.
        
        Args:
            interface: Interface to proxy
        
        Returns:
            Go-style interface proxy
        """
        interface_name = getattr(interface, '__name__', interface.__class__.__name__)
        
        if interface_name not in self._proxy_cache:
            self._proxy_cache[interface_name] = GoInterfaceProxy(interface, self)
        
        return self._proxy_cache[interface_name]
    
    async def handle_request(self, request: RequestEvent) -> ResponseEvent:
        """Handle incoming request.
        
        Args:
            request: Request event
        
        Returns:
            Response event
        """
        with self.performance_monitor.monitor_operation(f"handle_request_{request.service}"):
            if request.service in self.handlers:
                handler = self.handlers[request.service]
                return await handler.handle_request(request)
            else:
                error_response = ResponseEvent(
                    status_code=404,
                    error=f"Service '{request.service}' not found"
                )
                return error_response


# Go-style factory functions
def NewServer(*opts) -> tuple[GoServerAdapter, Optional[GoError]]:
    """Create new Go-style server (Go-style naming).
    
    Args:
        *opts: Server options
    
    Returns:
        Tuple of (server, error)
    """
    try:
        adapter = GoServerAdapter()
        return adapter, None
    except Exception as e:
        return None, GoError(f"server creation failed: {e}")


def NewContext(request_id: str = None, metadata: Optional[Dict[str, Any]] = None) -> GoContext:
    """Create new Go-style context (Go-style naming).
    
    Args:
        request_id: Request ID
        metadata: Context metadata
    
    Returns:
        Go-style context
    """
    return GoContext(request_id, metadata)


# Option functions (Go-style)
def Name(name: str) -> Callable[[ServerOptions], None]:
    """Server name option (Go-style)."""
    def option(opts: ServerOptions):
        opts.name = name
    return option


def Version(version: str) -> Callable[[ServerOptions], None]:
    """Server version option (Go-style)."""
    def option(opts: ServerOptions):
        opts.version = version
    return option


def Address(address: str) -> Callable[[ServerOptions], None]:
    """Server address option (Go-style)."""
    def option(opts: ServerOptions):
        if isinstance(opts.address, list):
            opts.address.append(address)
        else:
            opts.address = [address]
    return option