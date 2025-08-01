"""Server factory for py-micro."""

from typing import Any, Dict, List, Optional, Type, Callable
from .server_base import Server
from .server_base import ServerOptions
from .options import Options as HttpOptions

# Placeholder classes for missing options
class GrpcOptions:
    pass

class WebSocketOptions:
    pass
from .http import HttpServer
from .grpc.rpc import RpcServer


class ServerFactory:
    """Factory for creating different types of servers."""
    
    def __init__(self):
        """Initialize server factory."""
        self._servers: Dict[str, Type[Server]] = {}
        self._default_server_type = "rpc"
        self._default_server: Optional[Server] = None
        
        # Register built-in servers
        self.register("http", HttpServer)
        self.register("rpc", RpcServer)
    
    def register(self, name: str, server_class: Type[Server]) -> None:
        """Register a server implementation."""
        self._servers[name] = server_class
    
    def unregister(self, name: str) -> None:
        """Unregister a server implementation."""
        if name in self._servers:
            del self._servers[name]
    
    def create(self, server_type: str, **kwargs) -> Server:
        """Create a server instance."""
        if server_type not in self._servers:
            raise ValueError(f"Unknown server type: {server_type}")
        
        server_class = self._servers[server_type]
        return server_class(**kwargs)
    
    def get_available_types(self) -> List[str]:
        """Get list of available server types."""
        return list(self._servers.keys())
    
    def set_default_type(self, server_type: str) -> None:
        """Set default server type."""
        if server_type not in self._servers:
            raise ValueError(f"Unknown server type: {server_type}")
        self._default_server_type = server_type
    
    def get_default_type(self) -> str:
        """Get default server type."""
        return self._default_server_type
    
    def get_default_server(self, **kwargs) -> Server:
        """Get or create default server instance."""
        if self._default_server is None:
            self._default_server = self.create(self._default_server_type, **kwargs)
        return self._default_server
    
    def set_default_server(self, server: Server) -> None:
        """Set default server instance."""
        self._default_server = server
    
    async def close_default_server(self) -> None:
        """Close default server if it exists."""
        if self._default_server and hasattr(self._default_server, 'is_running') and self._default_server.is_running():
            await self._default_server.stop()
        self._default_server = None


# Global server factory instance
_factory = ServerFactory()


def register_server(name: str, server_class: Type[Server]) -> None:
    """Register a server implementation globally."""
    _factory.register(name, server_class)


def unregister_server(name: str) -> None:
    """Unregister a server implementation globally."""
    _factory.unregister(name)


def create_server(server_type: str, **kwargs) -> Server:
    """Create a server instance globally."""
    return _factory.create(server_type, **kwargs)


def get_available_server_types() -> List[str]:
    """Get list of available server types globally."""
    return _factory.get_available_types()


def set_default_server_type(server_type: str) -> None:
    """Set default server type globally."""
    _factory.set_default_type(server_type)


def get_default_server_type() -> str:
    """Get default server type globally."""
    return _factory.get_default_type()


def get_default_server(**kwargs) -> Server:
    """Get or create default server instance globally."""
    return _factory.get_default_server(**kwargs)


def set_default_server(server: Server) -> None:
    """Set default server instance globally."""
    _factory.set_default_server(server)


async def close_default_server() -> None:
    """Close default server globally."""
    await _factory.close_default_server()


# Convenience functions for creating specific server types
def create_http_server(
    host: str = "localhost", 
    port: int = 8080, 
    options: Optional[ServerOptions] = None,
    http_options: Optional[HttpOptions] = None
) -> HttpServer:
    """Create HTTP server with options."""
    return HttpServer(host, port, options, http_options)


def create_grpc_server(
    host: str = "localhost", 
    port: int = 8080, 
    options: Optional[ServerOptions] = None,
    http_options: Optional[HttpOptions] = None
) -> RpcServer:
    """Create RPC server with options."""
    return RpcServer(host, port, options, http_options)


def create_server_builder():
    pass

def create_development_server() -> Server:
    return HttpServer()

def create_production_server() -> Server:
    return HttpServer()


# Try to import and register additional server implementations
from .grpc import GrpcServer
register_server("grpc", GrpcServer)

from .websocket import WebSocketServer
register_server("websocket", WebSocketServer)

from .fastapi import FastAPIServer
register_server("fastapi", FastAPIServer)