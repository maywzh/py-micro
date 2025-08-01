"""HTTP server implementation for py-micro."""

from typing import Any, Dict, List, Optional, Callable, Awaitable
import asyncio
from aiohttp import web
import json
import logging
from .server_base import BaseServer, Handler, Request, Response
from .server_base import ServerOptions
from .options import Options as HttpOptions


logger = logging.getLogger(__name__)


class HttpServer(BaseServer):
    """HTTP server implementation."""
    
    def __init__(self, host: str = "localhost", port: int = 8080, options: Optional[ServerOptions] = None, http_options: Optional[HttpOptions] = None) -> None:
        """Initialize HTTP server."""
        super().__init__()
        self.options = options or ServerOptions()
        if options:
            self.host = self.options.host
            self.port = self.options.port
        else:
            self.host = host
            self.port = port
        if self.options.address:
            parts = self.options.address.split(':')
            if len(parts) == 2:
                self.host = parts[0] or self.host
                if parts[1]:
                    self.port = int(parts[1])
        logger.info(f"HttpServer initializing with address: {self.host}:{self.port}")
        self.http_options = http_options or HttpOptions()
        self._app: Optional[web.Application] = None
        self._runner: Optional[web.AppRunner] = None
        self._site: Optional[web.TCPSite] = None
    
    async def init(self, **kwargs) -> None:
        """Initialize the server."""
        self._app = web.Application()
        
        # Add routes
        self._app.router.add_post('/{service}/{method}', self._handle_request)
        self._app.router.add_post('/rpc', self._handle_rpc)
        
        # Add health check if enabled
        if self.options.enable_health_check:
            self._app.router.add_get(self.options.health_check_path, self._handle_health)
        
        # Add metrics if enabled
        if self.options.enable_metrics:
            self._app.router.add_get(self.options.metrics_path, self._handle_metrics)
        
        # Add static files if configured
        if self.http_options.static_path:
            self._app.router.add_static(
                self.http_options.static_url_path,
                self.http_options.static_path
            )
        
        # Add CORS middleware if enabled
        if self.options.enable_cors:
            self._setup_cors()
    
    async def start(self) -> None:
        """Start the server."""
        if not self._app:
            await self.init()
        
        self._runner = web.AppRunner(self._app)
        await self._runner.setup()
        
        # Create SSL context if TLS is configured
        ssl_context = None
        if self.options.tls_cert and self.options.tls_key:
            import ssl
            ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            ssl_context.load_cert_chain(self.options.tls_cert, self.options.tls_key)
            if self.options.tls_ca:
                ssl_context.load_verify_locations(self.options.tls_ca)
        
        logger.info(f"Attempting to bind HTTP server to {self.host}:{self.port}")
        self._site = web.TCPSite(
            self._runner, 
            self.host, 
            self.port,
            ssl_context=ssl_context
        )
        await self._site.start()
        logger.info(f"HTTP server started at http://{self.host}:{self.port}")
        self._running = True
    
    async def stop(self) -> None:
        """Stop the server."""
        logger.info(f"Stopping HTTP server at {self.host}:{self.port}")
        if self._runner:
            await self._runner.cleanup()
            self._runner = None
            self._site = None
        self._running = False
        logger.info(f"HTTP server at {self.host}:{self.port} stopped")
    
    def register(self, service: str, method: str, handler: Callable[..., Awaitable[Any]], **kwargs) -> None:
        """Register a handler for a specific service and method."""
        self._app.router.add_post(f'/{service}/{method}', handler)

    def string(self) -> str:
        """Return the name of the implementation."""
        return "http"
    
    async def _handle_request(self, request: web.Request) -> web.Response:
        """Handle HTTP request."""
        service = request.match_info['service']
        method = request.match_info['method']
        
        handler = self.get_handler(service, method)
        if not handler:
            return web.json_response(
                {"error": f"Method {method} not found in service {service}"},
                status=404
            )
        
        try:
            # Parse request body
            if request.content_type == 'application/json':
                body = await request.json()
            else:
                body = await request.text()
            
            # Create server request
            server_request = Request(
                service=service,
                method=method,
                endpoint=f"/{service}/{method}",
                body=body,
                headers=dict(request.headers)
            )
            
            # Execute handler with middleware
            response = await self.execute_handler(handler, server_request)
            
            return web.json_response(
                response.body, 
                status=response.status_code, 
                headers=response.headers
            )
            
        except Exception as e:
            return web.json_response(
                {"error": str(e)},
                status=500
            )
    
    async def _handle_rpc(self, request: web.Request) -> web.Response:
        """Handle RPC request."""
        try:
            data = await request.json()
            service = data.get('service')
            method = data.get('method')
            request_body = data.get('request')
            
            handler = self.get_handler(service, method)
            if not handler:
                return web.json_response(
                    {"error": f"Method {method} not found in service {service}"},
                    status=404
                )
            
            server_request = Request(
                service=service,
                method=method,
                endpoint="/rpc",
                body=request_body,
                headers=dict(request.headers)
            )
            
            response = await self.execute_handler(handler, server_request)
            
            return web.json_response({
                "response": response.body
            }, status=response.status_code)
            
        except Exception as e:
            return web.json_response(
                {"error": str(e)},
                status=500
            )
    
    async def _handle_health(self, request: web.Request) -> web.Response:
        """Handle health check request."""
        return web.json_response({
            "status": "ok",
            "server": self.options.name,
            "version": self.options.version,
            "timestamp": asyncio.get_event_loop().time()
        })
    
    async def _handle_metrics(self, request: web.Request) -> web.Response:
        """Handle metrics request."""
        # Basic metrics - can be extended with prometheus or other metrics libraries
        metrics = {
            "handlers_count": len(self._handlers),
            "middlewares_count": len(self._middlewares),
            "running": self._running
        }
        return web.json_response(metrics)
    
    def _setup_cors(self) -> None:
        """Setup CORS middleware."""
        from aiohttp_cors import setup as cors_setup, ResourceOptions
        
        cors = cors_setup(self._app, defaults={
            origin: ResourceOptions(
                allow_credentials=True,
                expose_headers="*",
                allow_headers=self.options.cors_headers,
                allow_methods=self.options.cors_methods
            ) for origin in self.options.cors_origins
        })
        
        # Add CORS to all routes
        for route in list(self._app.router.routes()):
            cors.add(route)