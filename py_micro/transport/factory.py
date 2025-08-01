"""Transport factory for py-micro."""

import importlib
from typing import Dict, Type, Optional, Any

from .transport import Transport
from .tcp import TCPTransport
from .udp import UDPTransport


class TransportFactory:
    """Factory for creating and managing transport instances."""
    
    def __init__(self):
        """Initialize transport factory."""
        self._transports: Dict[str, Type[Transport]] = {}
        self._default_transport: Optional[Transport] = None
        self._default_type: str = "tcp"
        
        # Register built-in transports
        self.register("tcp", TCPTransport)
        self.register("udp", UDPTransport)
        
        # Try to register optional transports
        self._register_optional_transports()
    
    def _register_optional_transports(self) -> None:
        """Register optional transports."""
        # Import and register memory transport
        from .memory import MemoryTransport
        self.register("memory", MemoryTransport)
        
        # Import and register gRPC transport
        from .grpc import GRPCTransport
        self.register("grpc", GRPCTransport)
        
        # Import and register HTTP transport
        from .http_transport import HTTPTransport
        self.register("http", HTTPTransport)
        
        # Import and register WebSocket transport
        from .websocket import WebSocketTransport
        self.register("websocket", WebSocketTransport)
        self.register("ws", WebSocketTransport)
        
        # Import and register QUIC transport
        from .quic import QUICTransport
        self.register("quic", QUICTransport)
    
    def register(self, name: str, transport_class: Type[Transport]) -> None:
        """Register a transport implementation.
        
        Args:
            name: Transport name
            transport_class: Transport class
        """
        self._transports[name] = transport_class
    
    def unregister(self, name: str) -> None:
        """Unregister a transport implementation.
        
        Args:
            name: Transport name
        """
        if name in self._transports:
            del self._transports[name]
    
    def create(self, name: str, **kwargs) -> Transport:
        """Create a transport instance.
        
        Args:
            name: Transport name
            **kwargs: Transport options
            
        Returns:
            Transport instance
            
        Raises:
            ValueError: If transport not found
        """
        if name not in self._transports:
            raise ValueError(f"Transport '{name}' not found")
        
        transport_class = self._transports[name]
        return transport_class()
    
    def get_default(self) -> Transport:
        """Get default transport instance.
        
        Returns:
            Default transport instance
        """
        if self._default_transport is None:
            self._default_transport = self.create(self._default_type)
        return self._default_transport
    
    def set_default(self, transport: Transport) -> None:
        """Set default transport instance.
        
        Args:
            transport: Transport instance
        """
        self._default_transport = transport
    
    def set_default_type(self, transport_type: str) -> None:
        """Set default transport type.
        
        Args:
            transport_type: Transport type name
        """
        if transport_type not in self._transports:
            raise ValueError(f"Transport '{transport_type}' not found")
        
        self._default_type = transport_type
        self._default_transport = None  # Reset to force recreation
    
    def list_transports(self) -> Dict[str, Type[Transport]]:
        """List all registered transports.
        
        Returns:
            Dictionary of transport name to class mappings
        """
        return self._transports.copy()
    
    def has_transport(self, name: str) -> bool:
        """Check if transport is registered.
        
        Args:
            name: Transport name
            
        Returns:
            True if transport is registered
        """
        return name in self._transports
    
    async def close_default(self) -> None:
        """Close default transport if it exists."""
        if self._default_transport and hasattr(self._default_transport, 'close'):
            await self._default_transport.close()
        self._default_transport = None


# Global transport factory instance
_transport_factory = TransportFactory()


# Convenience functions
def register_transport(name: str, transport_class: Type[Transport]) -> None:
    """Register a transport implementation.
    
    Args:
        name: Transport name
        transport_class: Transport class
    """
    _transport_factory.register(name, transport_class)


def unregister_transport(name: str) -> None:
    """Unregister a transport implementation.
    
    Args:
        name: Transport name
    """
    _transport_factory.unregister(name)


def create_transport(name: str, **kwargs) -> Transport:
    """Create a transport instance.
    
    Args:
        name: Transport name
        **kwargs: Transport options
        
    Returns:
        Transport instance
    """
    return _transport_factory.create(name, **kwargs)


def get_transport() -> Transport:
    """Get default transport instance.
    
    Returns:
        Default transport instance
    """
    return _transport_factory.get_default()


def set_transport(transport: Transport) -> None:
    """Set default transport instance.
    
    Args:
        transport: Transport instance
    """
    _transport_factory.set_default(transport)


def set_transport_type(transport_type: str) -> None:
    """Set default transport type.
    
    Args:
        transport_type: Transport type name
    """
    _transport_factory.set_default_type(transport_type)


def list_transports() -> Dict[str, Type[Transport]]:
    """List all registered transports.
    
    Returns:
        Dictionary of transport name to class mappings
    """
    return _transport_factory.list_transports()


def has_transport(name: str) -> bool:
    """Check if transport is registered.
    
    Args:
        name: Transport name
        
    Returns:
        True if transport is registered
    """
    return _transport_factory.has_transport(name)


async def close_transport() -> None:
    """Close default transport."""
    await _transport_factory.close_default()


# Initialize default transport
async def init_transport(transport_type: str = "tcp", **kwargs) -> Transport:
    """Initialize and return a transport.
    
    Args:
        transport_type: Type of transport to create
        **kwargs: Transport initialization options
        
    Returns:
        Initialized transport instance
    """
    transport = create_transport(transport_type, **kwargs)
    await transport.init(**kwargs)
    return transport