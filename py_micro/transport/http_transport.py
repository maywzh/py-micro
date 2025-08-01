"""HTTP transport implementation for py-micro."""

import asyncio
import ssl
import json
import uuid
from typing import Dict, Optional, Any, Callable
from datetime import datetime
import aiohttp
from aiohttp import web, ClientSession, ClientTimeout
from aiohttp.web_runner import GracefulExit

from .transport import Transport, TransportMessage, Socket, Client, Listener
from .options import Options, DialOptions, ListenOptions


class HTTPTransportError(Exception):
    """HTTP transport specific error."""
    pass


class HTTPClient(Client):
    """HTTP transport client."""
    
    def __init__(self, addr: str, session: ClientSession, local: str, remote: str, opts: DialOptions):
        self.addr = addr
        self.session = session
        self.local_addr = local
        self.remote_addr = remote
        self.opts = opts
        self.closed = False
    
    async def send(self, message: TransportMessage) -> None:
        """Send message."""
        if self.closed:
            raise HTTPTransportError("Client is closed")
        
        # Prepare message data
        data = {
            'id': message.id,
            'topic': message.topic,
            'body': message.body.decode('utf-8') if isinstance(message.body, bytes) else message.body,
            'headers': message.headers,
            'timestamp': message.timestamp.isoformat() if message.timestamp else None,
            'source': message.source,
            'destination': message.destination
        }
        
        # Set timeout
        timeout = ClientTimeout(total=self.opts.timeout if self.opts.timeout > 0 else 30)
        
        try:
            async with self.session.post(
                self.addr,
                json=data,
                headers=message.headers,
                timeout=timeout,
                ssl=self.opts.tls_config if self.opts.secure else False
            ) as response:
                if response.status >= 400:
                    raise HTTPTransportError(f"HTTP error {response.status}: {await response.text()}")
        except asyncio.TimeoutError:
            raise HTTPTransportError("Send timeout exceeded")
        except Exception as e:
            raise HTTPTransportError(f"Send failed: {e}")
    
    async def recv(self) -> TransportMessage:
        """Receive message."""
        if self.closed:
            raise HTTPTransportError("Client is closed")
        
        # HTTP client typically doesn't receive in traditional sense
        # This would be used for streaming or long-polling scenarios
        raise NotImplementedError("HTTP client recv not implemented for request-response pattern")
    
    async def close(self) -> None:
        """Close client."""
        if not self.closed:
            self.closed = True
            if self.session and not self.session.closed:
                await self.session.close()


class HTTPSocket(Socket):
    """HTTP transport socket."""
    
    def __init__(self, request: web.Request, writer: web.StreamResponse, local: str, remote: str):
        super().__init__(id=str(uuid.uuid4()), local=local, remote=remote)
        self.request = request
        self.writer = writer
        self.closed = False
    
    async def send(self, message: TransportMessage) -> None:
        """Send message through socket."""
        if self.closed:
            raise HTTPTransportError("Socket is closed")
        
        # Prepare response data
        data = {
            'id': message.id,
            'topic': message.topic,
            'body': message.body.decode('utf-8') if isinstance(message.body, bytes) else message.body,
            'headers': message.headers,
            'timestamp': message.timestamp.isoformat() if message.timestamp else None,
            'source': message.source,
            'destination': message.destination
        }
        
        # Set response headers
        for key, value in message.headers.items():
            self.writer.headers[key] = value
        
        # Send JSON response
        self.writer.content_type = 'application/json'
        await self.writer.prepare(self.request)
        await self.writer.write(json.dumps(data).encode('utf-8'))
        await self.writer.write_eof()
    
    async def recv(self) -> TransportMessage:
        """Receive message from socket."""
        if self.closed:
            raise HTTPTransportError("Socket is closed")
        
        try:
            # Read request body
            body = await self.request.read()
            
            # Parse JSON if content type is application/json
            if self.request.content_type == 'application/json':
                data = json.loads(body.decode('utf-8'))
                return TransportMessage(
                    id=data.get('id', str(uuid.uuid4())),
                    topic=data.get('topic', ''),
                    body=data.get('body', '').encode('utf-8') if isinstance(data.get('body'), str) else data.get('body', b''),
                    headers=dict(self.request.headers),
                    timestamp=datetime.fromisoformat(data['timestamp']) if data.get('timestamp') else datetime.now(),
                    source=data.get('source', self.remote),
                    destination=data.get('destination', self.local)
                )
            else:
                # Raw body
                return TransportMessage(
                    id=str(uuid.uuid4()),
                    topic=self.request.path,
                    body=body,
                    headers=dict(self.request.headers),
                    timestamp=datetime.now(),
                    source=self.remote,
                    destination=self.local
                )
        except Exception as e:
            raise HTTPTransportError(f"Failed to receive message: {e}")
    
    async def close(self) -> None:
        """Close socket."""
        if not self.closed:
            self.closed = True


class HTTPListener(Listener):
    """HTTP transport listener."""
    
    def __init__(self, addr: str, opts: ListenOptions):
        super().__init__(addr=addr)
        self.opts = opts
        self.app = web.Application()
        self.runner = None
        self.site = None
        self.closed = False
        self.handler = None
    
    async def accept(self, handler: Callable[[Socket], None]) -> None:
        """Accept connections."""
        if self.closed:
            raise HTTPTransportError("Listener is closed")
        
        self.handler = handler
        
        # Setup route handler
        async def request_handler(request: web.Request) -> web.Response:
            # Create response
            response = web.StreamResponse()
            
            # Create socket
            socket = HTTPSocket(
                request=request,
                writer=response,
                local=self.addr,
                remote=f"{request.remote}:{request.transport.get_extra_info('peername')[1] if request.transport else 'unknown'}"
            )
            
            # Call handler
            if self.handler:
                await self.handler(socket)
            
            return response
        
        # Add route for all methods and paths
        self.app.router.add_route('*', '/{path:.*}', request_handler)
        
        # Parse address
        if ':' in self.addr:
            host, port = self.addr.rsplit(':', 1)
            port = int(port)
        else:
            host = '0.0.0.0'
            port = int(self.addr)
        
        # Setup SSL context if secure
        ssl_context = None
        if self.opts.secure and self.opts.tls_config:
            ssl_context = self.opts.tls_config
        
        # Start server
        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        
        self.site = web.TCPSite(
            self.runner,
            host=host,
            port=port,
            ssl_context=ssl_context
        )
        
        await self.site.start()
        
        # Keep running until closed
        try:
            while not self.closed:
                await asyncio.sleep(0.1)
        except GracefulExit:
            pass
    
    async def close(self) -> None:
        """Close listener."""
        if not self.closed:
            self.closed = True
            
            if self.site:
                await self.site.stop()
            
            if self.runner:
                await self.runner.cleanup()


class HTTPTransport(Transport):
    """HTTP transport implementation."""
    
    def __init__(self):
        self.opts = Options()
    
    async def init(self, **kwargs) -> None:
        """Initialize transport."""
        if 'timeout' in kwargs:
            self.opts.timeout = kwargs['timeout']
        if 'secure' in kwargs:
            self.opts.secure = kwargs['secure']
        if 'tls_config' in kwargs:
            self.opts.tls_config = kwargs['tls_config']
    
    async def options(self) -> Dict[str, Any]:
        """Get transport options."""
        return {
            'timeout': self.opts.timeout,
            'secure': self.opts.secure,
            'tls_config': self.opts.tls_config
        }
    
    async def dial(self, addr: str, **kwargs) -> HTTPClient:
        """Dial to an address."""
        dial_opts = DialOptions(**kwargs)
        
        # Ensure addr has protocol
        if not addr.startswith(('http://', 'https://')):
            if dial_opts.secure or self.opts.secure:
                addr = 'https://' + addr
            else:
                addr = 'http://' + addr
        
        # Create SSL context if needed
        ssl_context = None
        if dial_opts.secure or self.opts.secure:
            ssl_context = dial_opts.tls_config or self.opts.tls_config
            if ssl_context is None:
                ssl_context = ssl.create_default_context()
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
        
        # Create session
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        session = ClientSession(connector=connector)
        
        return HTTPClient(
            addr=addr,
            session=session,
            local="client",
            remote=addr,
            opts=dial_opts
        )
    
    async def listen(self, addr: str, **kwargs) -> HTTPListener:
        """Listen on an address."""
        listen_opts = ListenOptions(**kwargs)
        
        return HTTPListener(
            addr=addr,
            opts=listen_opts
        )
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return "http"


def new_http_transport(**kwargs) -> HTTPTransport:
    """Create a new HTTP transport."""
    transport = HTTPTransport()
    return transport