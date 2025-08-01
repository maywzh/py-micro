"""TCP transport implementation for py-micro."""

import asyncio
import json
import ssl
import socket
from typing import Dict, Optional, Any, Callable, Tuple
from datetime import datetime

from .transport import Transport, TransportMessage, Socket, Listener, Client, Server, Stream
from .options import Options, DialOptions, ListenOptions


class TCPSocket(Socket):
    """TCP socket implementation."""
    
    def __init__(self, socket_id: str, local: str, remote: str, 
                 reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
                 timeout: int = 30, secure: bool = False, metadata: Optional[Dict[str, str]] = None):
        """Initialize TCP socket."""
        super().__init__(socket_id, local, remote, timeout, secure, metadata or {})
        self.reader = reader
        self.writer = writer
        self._closed = False
    
    async def send(self, message: TransportMessage) -> None:
        """Send message over TCP socket."""
        if self._closed:
            raise ConnectionError("Socket is closed")
        
        # Serialize message
        data = json.dumps({
            'id': message.id,
            'topic': message.topic,
            'body': message.body.decode('utf-8') if isinstance(message.body, bytes) else message.body,
            'headers': message.headers,
            'timestamp': message.timestamp.isoformat() if message.timestamp else datetime.now().isoformat(),
            'source': message.source,
            'destination': message.destination
        }).encode('utf-8')
        
        # Send length + data
        length = len(data)
        self.writer.write(length.to_bytes(4, 'big'))
        self.writer.write(data)
        await self.writer.drain()
    
    async def recv(self) -> TransportMessage:
        """Receive message from TCP socket."""
        if self._closed:
            raise ConnectionError("Socket is closed")
        
        try:
            # Read length
            length_data = await self.reader.readexactly(4)
            length = int.from_bytes(length_data, 'big')
            
            # Read data
            data = await self.reader.readexactly(length)
            record = json.loads(data.decode('utf-8'))
            
            return TransportMessage(
                id=record['id'],
                topic=record['topic'],
                body=record['body'].encode('utf-8') if isinstance(record['body'], str) else record['body'],
                headers=record['headers'],
                timestamp=datetime.fromisoformat(record['timestamp']) if record.get('timestamp') else datetime.now(),
                source=record['source'],
                destination=record['destination']
            )
        except asyncio.IncompleteReadError:
            raise ConnectionError("Connection closed by peer")
    
    async def close(self) -> None:
        """Close TCP socket."""
        if not self._closed:
            self._closed = True
            self.writer.close()
            await self.writer.wait_closed()


class TCPClient(Client):
    """TCP client implementation."""
    
    def __init__(self, socket: TCPSocket):
        """Initialize TCP client."""
        self.socket = socket
    
    async def send(self, message: TransportMessage) -> None:
        """Send message."""
        await self.socket.send(message)
    
    async def recv(self) -> TransportMessage:
        """Receive message."""
        return await self.socket.recv()
    
    async def close(self) -> None:
        """Close client."""
        await self.socket.close()


class TCPStream(Stream):
    """TCP stream implementation."""
    
    def __init__(self, socket: TCPSocket):
        """Initialize TCP stream."""
        self.socket = socket
    
    async def send(self, message: TransportMessage) -> None:
        """Send message."""
        await self.socket.send(message)
    
    async def recv(self) -> TransportMessage:
        """Receive message."""
        return await self.socket.recv()
    
    async def close(self) -> None:
        """Close stream."""
        await self.socket.close()


class TCPListener(Listener):
    """TCP listener implementation."""
    
    def __init__(self, addr: str, server: asyncio.Server, secure: bool = False, metadata: Optional[Dict[str, str]] = None):
        """Initialize TCP listener."""
        super().__init__(addr, secure, metadata or {})
        self.server = server
        self._closed = False
    
    async def accept(self, handler: Callable[[TCPSocket], None]) -> None:
        """Accept connections."""
        if self._closed:
            raise ConnectionError("Listener is closed")
        
        async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            """Handle client connection."""
            try:
                # Get socket info
                sock = writer.get_extra_info('socket')
                local_addr = f"{sock.getsockname()[0]}:{sock.getsockname()[1]}"
                remote_addr = f"{sock.getpeername()[0]}:{sock.getpeername()[1]}"
                
                # Create socket
                socket_id = f"tcp-{remote_addr}-{datetime.now().timestamp()}"
                tcp_socket = TCPSocket(
                    socket_id=socket_id,
                    local=local_addr,
                    remote=remote_addr,
                    reader=reader,
                    writer=writer,
                    secure=self.secure,
                    metadata=self.metadata
                )
                
                # Handle socket
                handler(tcp_socket)
                
            except Exception as e:
                print(f"Error handling client: {e}")
            finally:
                if not writer.is_closing():
                    writer.close()
                    await writer.wait_closed()
        
        # Start serving
        self.server.start_serving = handle_client
        await self.server.start_serving()
    
    async def close(self) -> None:
        """Close listener."""
        if not self._closed:
            self._closed = True
            self.server.close()
            await self.server.wait_closed()


class TCPServer(Server):
    """TCP server implementation."""
    
    def __init__(self, listener: TCPListener):
        """Initialize TCP server."""
        self.listener = listener
    
    async def accept(self, handler: Callable[[Socket], None]) -> None:
        """Accept connections."""
        await self.listener.accept(handler)
    
    async def close(self) -> None:
        """Close server."""
        await self.listener.close()


class TCPTransport(Transport):
    """TCP transport implementation."""
    
    def __init__(self):
        """Initialize TCP transport."""
        self.options: Optional[Options] = None
        self._ssl_context: Optional[ssl.SSLContext] = None
    
    async def init(self, **kwargs) -> None:
        """Initialize TCP transport."""
        self.options = Options(**kwargs)
        
        # Setup SSL context if secure
        if self.options.secure and self.options.tls_config:
            self._ssl_context = self.options.tls_config
        elif self.options.secure:
            self._ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    
    async def options(self) -> Dict[str, Any]:
        """Get transport options."""
        if self.options:
            return {
                'addrs': self.options.addrs,
                'timeout': self.options.timeout,
                'secure': self.options.secure,
                'codec': self.options.codec,
                'compression': self.options.compression,
                'keepalive': self.options.keepalive,
                'max_connections': self.options.max_connections,
                'pool_size': self.options.pool_size,
            }
        return {}
    
    async def dial(self, addr: str, **kwargs) -> Socket:
        """Dial to an address."""
        if not self.options:
            raise ValueError("Transport not initialized")
        
        # Parse address
        if ':' in addr:
            host, port = addr.rsplit(':', 1)
            port = int(port)
        else:
            host = addr
            port = 8080
        
        # Create dial options
        dial_opts = DialOptions(
            timeout=kwargs.get('timeout', self.options.timeout),
            secure=kwargs.get('secure', self.options.secure),
            tls_config=kwargs.get('tls_config', self._ssl_context),
            metadata=kwargs.get('metadata', {})
        )
        
        try:
            # Connect
            if dial_opts.secure and dial_opts.tls_config:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(host, port, ssl=dial_opts.tls_config),
                    timeout=dial_opts.timeout
                )
            else:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(host, port),
                    timeout=dial_opts.timeout
                )
            
            # Get socket info
            sock = writer.get_extra_info('socket')
            local_addr = f"{sock.getsockname()[0]}:{sock.getsockname()[1]}"
            remote_addr = f"{host}:{port}"
            
            # Create socket
            socket_id = f"tcp-{remote_addr}-{datetime.now().timestamp()}"
            return TCPSocket(
                socket_id=socket_id,
                local=local_addr,
                remote=remote_addr,
                reader=reader,
                writer=writer,
                timeout=dial_opts.timeout,
                secure=dial_opts.secure,
                metadata=dial_opts.metadata
            )
            
        except asyncio.TimeoutError:
            raise ConnectionError(f"Connection timeout to {host}:{port}")
        except Exception as e:
            raise ConnectionError(f"Failed to connect to {host}:{port}: {e}")
    
    async def listen(self, addr: str, **kwargs) -> Listener:
        """Listen on an address."""
        if not self.options:
            raise ValueError("Transport not initialized")
        
        # Parse address
        if ':' in addr:
            host, port = addr.rsplit(':', 1)
            port = int(port)
        else:
            host = '0.0.0.0'
            port = int(addr)
        
        # Create listen options
        listen_opts = ListenOptions(
            secure=kwargs.get('secure', self.options.secure),
            tls_config=kwargs.get('tls_config', self._ssl_context),
            metadata=kwargs.get('metadata', {}),
            max_connections=kwargs.get('max_connections', self.options.max_connections),
            backlog=kwargs.get('backlog', 128),
            reuse_port=kwargs.get('reuse_port', False),
            nodelay=kwargs.get('nodelay', True)
        )
        
        try:
            # Create server
            if listen_opts.secure and listen_opts.tls_config:
                server = await asyncio.start_server(
                    None,  # Will be set in accept
                    host,
                    port,
                    ssl=listen_opts.tls_config,
                    backlog=listen_opts.backlog,
                    reuse_port=listen_opts.reuse_port
                )
            else:
                server = await asyncio.start_server(
                    None,  # Will be set in accept
                    host,
                    port,
                    backlog=listen_opts.backlog,
                    reuse_port=listen_opts.reuse_port
                )
            
            # Get actual address
            actual_addr = f"{host}:{port}"
            if server.sockets:
                sock = server.sockets[0]
                actual_addr = f"{sock.getsockname()[0]}:{sock.getsockname()[1]}"
            
            return TCPListener(
                addr=actual_addr,
                server=server,
                secure=listen_opts.secure,
                metadata=listen_opts.metadata
            )
            
        except Exception as e:
            raise ConnectionError(f"Failed to listen on {host}:{port}: {e}")
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return "tcp"