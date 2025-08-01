"""RPC server implementation for py-micro."""

import asyncio
import json
import logging
from typing import Any, Dict, Optional, List, Callable, Awaitable
from abc import ABC, abstractmethod
from aiohttp import web

from .server_base import Server, Handler, Request, Response, BaseServer
from ..server_base import ServerOptions
from ..options import Options as HttpOptions
from ..http import HttpServer


class RpcHandler(ABC):
    """Abstract RPC handler interface."""
    
    @abstractmethod
    async def handle(self, request: Request) -> Response:
        """Handle RPC request."""
        pass
    
    @abstractmethod
    def service_name(self) -> str:
        """Get service name."""
        pass
    
    @abstractmethod
    def method_name(self) -> str:
        """Get method name."""
        pass


class RpcMethodHandler(RpcHandler):
    """RPC method handler implementation."""
    
    def __init__(self, service: str, method: str, handler: Handler):
        """Initialize RPC method handler."""
        self._service = service
        self._method = method
        self._handler = handler
    
    async def handle(self, request: Request) -> Response:
        """Handle RPC request."""
        try:
            result = await self._handler(request)
            if isinstance(result, Response):
                return result
            else:
                return Response(body=result)
        except Exception as e:
            return Response(
                status_code=500,
                body={"error": str(e), "code": "INTERNAL_ERROR"}
            )
    
    def service_name(self) -> str:
        """Get service name."""
        return self._service
    
    def method_name(self) -> str:
        """Get method name."""
        return self._method


class RpcRegistry:
    """RPC service and method registry."""
    
    def __init__(self):
        """Initialize RPC registry."""
        self._handlers: Dict[str, RpcHandler] = {}
        self._services: Dict[str, List[str]] = {}
    
    def register_handler(self, handler: RpcHandler) -> None:
        """Register RPC handler."""
        service = handler.service_name()
        method = handler.method_name()
        key = f"{service}.{method}"
        
        self._handlers[key] = handler
        
        if service not in self._services:
            self._services[service] = []
        if method not in self._services[service]:
            self._services[service].append(method)
    
    def register_method(self, service: str, method: str, handler: Handler) -> None:
        """Register RPC method."""
        rpc_handler = RpcMethodHandler(service, method, handler)
        self.register_handler(rpc_handler)
    
    def get_handler(self, service: str, method: str) -> Optional[RpcHandler]:
        """Get RPC handler."""
        key = f"{service}.{method}"
        return self._handlers.get(key)
    
    def get_services(self) -> List[str]:
        """Get all registered services."""
        return list(self._services.keys())
    
    def get_methods(self, service: str) -> List[str]:
        """Get methods for a service."""
        return self._services.get(service, [])
    
    def has_service(self, service: str) -> bool:
        """Check if service is registered."""
        return service in self._services
    
    def has_method(self, service: str, method: str) -> bool:
        """Check if method is registered."""
        return service in self._services and method in self._services[service]
    
    def unregister_service(self, service: str) -> None:
        """Unregister all methods for a service."""
        if service in self._services:
            methods = self._services[service]
            for method in methods:
                key = f"{service}.{method}"
                self._handlers.pop(key, None)
            del self._services[service]
    
    def unregister_method(self, service: str, method: str) -> None:
        """Unregister a specific method."""
        key = f"{service}.{method}"
        self._handlers.pop(key, None)
        
        if service in self._services and method in self._services[service]:
            self._services[service].remove(method)
            if not self._services[service]:
                del self._services[service]
    
    def clear(self) -> None:
        """Clear all registrations."""
        self._handlers.clear()
        self._services.clear()


class RpcServer(BaseServer):
    """RPC server implementation."""
    
    def __init__(self, options: Optional[ServerOptions] = None):
        """Initialize RPC server."""
        super().__init__()
        self._options = options or ServerOptions()
        self._registry = RpcRegistry()
        self._http_server: Optional[HttpServer] = None
        self._logger = logging.getLogger(__name__)
    
    async def init(self, **kwargs) -> None:
        """Initialize the RPC server.""" 
        self._logger.info(f"Initializing RPC server with address: {self.address()}")
        # Create HTTP server for RPC transport
        http_options = HttpOptions()

        self._http_server = HttpServer(options=self._options, http_options=http_options)

        # Register RPC endpoint
        await self._http_server.init(**kwargs)
        self._http_server.register(
            "rpc", "call", self._handle_rpc_request
        )

        # Register introspection endpoints
        self._http_server.register(
            "rpc", "services", self._handle_services_request
        )
        self._http_server.register(
            "rpc", "methods", self._handle_methods_request
        )
        self._logger.info(f"RPC server initialized with address: {self.address()}")
    
    async def start(self) -> None:
        """Start the RPC server."""
        if self._http_server:
            await self._http_server.start()
            self._running = True
            self._logger.info(f"RPC server started on {self.address()}")
    
    def address(self) -> str:
        """Return the server's address."""
        return f"{self._options.host}:{self._options.port}"

    async def stop(self) -> None:
        """Stop the RPC server."""
        self._logger.info(f"Stopping RPC server at {self.address()}")
        if self._http_server:
            await self._http_server.stop()
            self._running = False
            self._logger.info(f"RPC server at {self.address()} stopped")
    
    def register(self, service: str, method: str, handler: Handler, **kwargs) -> None:
        """Register RPC method."""
        self._registry.register_method(service, method, handler)
        self._logger.debug(f"Registered RPC method: {service}.{method}")
    
    def register_handler(self, handler: RpcHandler) -> None:
        """Register RPC handler."""
        self._registry.register_handler(handler)
        self._logger.debug(
            f"Registered RPC handler: {handler.service_name()}.{handler.method_name()}"
        )

    async def _handle_rpc_request(self, request: web.Request) -> web.Response:
        """Handle incoming RPC requests."""
        try:
            data = await request.json()
            service_name = data.get("service")
            method_name = data.get("method")

            if not service_name or not method_name:
                return web.json_response(
                    {"error": "Service and method are required."}, status=400
                )

            handler = self._registry.get_handler(service_name, method_name)
            if not handler:
                return web.json_response(
                    {"error": f"Method {method_name} not found in service {service_name}"},
                    status=404,
                )

            req_body = data.get("request", {})
            server_request = Request(
                service=service_name,
                method=method_name,
                endpoint=f"/{service_name}/{method_name}",
                body=req_body,
                headers=dict(request.headers),
            )

            response = await handler.handle(server_request)
            return web.json_response(response.body, status=response.status_code)

        except json.JSONDecodeError:
            return web.json_response({"error": "Invalid JSON in request body."}, status=400)
        except Exception as e:
            self._logger.error(f"Error handling RPC request: {e}", exc_info=True)
            return web.json_response({"error": str(e)}, status=500)

    async def _handle_services_request(self, request: web.Request) -> web.Response:
        """Handle request for listing services."""
        services = self._registry.get_services()
        return web.json_response({"services": services})

    async def _handle_methods_request(self, request: web.Request) -> web.Response:
        """Handle request for listing methods of a service."""
        service_name = request.query.get("service")
        if not service_name:
            return web.json_response(
                {"error": "Service name is required as a query parameter."},
                status=400
            )

        methods = self._registry.get_methods(service_name)
        return web.json_response({"service": service_name, "methods": methods})

def new_server(options: Optional[ServerOptions] = None) -> RpcServer:
    """Create a new RPC server."""
    return RpcServer(options)

def new_rpc_handler(service: str, method: str, handler: Handler) -> RpcMethodHandler:
    """Create a new RPC method handler."""
    return RpcMethodHandler(service, method, handler)

def new_rpc_registry() -> RpcRegistry:
    """Create a new RPC registry."""
    return RpcRegistry()
    
    def unregister(self, service: str, method: Optional[str] = None) -> None:
        """Unregister RPC method or service."""
        if method:
            self._registry.unregister_method(service, method)
            self._logger.debug(f"Unregistered RPC method: {service}.{method}")
        else:
            self._registry.unregister_service(service)
            self._logger.debug(f"Unregistered RPC service: {service}")
    
    def address(self) -> str:
        """Get server address."""
        if self._http_server:
            return self._http_server.address()
        return f"http://{self._options.host}:{self._options.port}"
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return "rpc"
    
    def get_services(self) -> List[str]:
        """Get all registered services."""
        return self._registry.get_services()
    
    def get_methods(self, service: str) -> List[str]:
        """Get methods for a service."""
        return self._registry.get_methods(service)
    
    def has_service(self, service: str) -> bool:
        """Check if service is registered."""
        return self._registry.has_service(service)
    
    def has_method(self, service: str, method: str) -> bool:
        """Check if method is registered."""
        return self._registry.has_method(service, method)
    
    async def _handle_rpc_request(self, request: Request) -> Response:
        """Handle RPC request."""
        try:
            # Parse RPC request
            if not request.body:
                return Response(
                    status_code=400,
                    body={"error": "Missing request body", "code": "INVALID_REQUEST"}
                )
            
            rpc_data = request.body
            if isinstance(rpc_data, str):
                rpc_data = json.loads(rpc_data)
            
            service = rpc_data.get("service")
            method = rpc_data.get("method")
            params = rpc_data.get("params", {})
            
            if not service or not method:
                return Response(
                    status_code=400,
                    body={
                        "error": "Missing service or method",
                        "code": "INVALID_REQUEST"
                    }
                )
            
            # Get handler
            handler = self._registry.get_handler(service, method)
            if not handler:
                return Response(
                    status_code=404,
                    body={
                        "error": f"Method {service}.{method} not found",
                        "code": "METHOD_NOT_FOUND"
                    }
                )
            
            # Create RPC request
            rpc_request = Request(
                service=service,
                method=method,
                endpoint=f"/{service}/{method}",
                body=params,
                headers=request.headers
            )
            
            # Execute handler
            response = await handler.handle(rpc_request)
            return response
            
        except json.JSONDecodeError:
            return Response(
                status_code=400,
                body={"error": "Invalid JSON", "code": "INVALID_JSON"}
            )
        except Exception as e:
            self._logger.error(f"RPC request error: {e}")
            return Response(
                status_code=500,
                body={"error": str(e), "code": "INTERNAL_ERROR"}
            )
    
    async def _handle_services_request(self, request: Request) -> Response:
        """Handle services introspection request."""
        services = self.get_services()
        return Response(body={"services": services})
    
    async def _handle_methods_request(self, request: Request) -> Response:
        """Handle methods introspection request."""
        service = request.headers.get("X-Service")
        if not service:
            # Return all methods for all services
            all_methods = {}
            for svc in self.get_services():
                all_methods[svc] = self.get_methods(svc)
            return Response(body={"methods": all_methods})
        else:
            # Return methods for specific service
            methods = self.get_methods(service)
            return Response(body={"service": service, "methods": methods})


# Factory functions
def new_server(options: Optional[ServerOptions] = None) -> RpcServer:
    """Create a new RPC server."""
    return RpcServer(options)


def new_rpc_handler(service: str, method: str, handler: Handler) -> RpcMethodHandler:
    """Create a new RPC method handler."""
    return RpcMethodHandler(service, method, handler)


def new_rpc_registry() -> RpcRegistry:
    """Create a new RPC registry."""
    return RpcRegistry()