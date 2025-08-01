"""UDP transport implementation for py-micro."""

import asyncio
import json
import socket
from typing import Dict, Optional, Any, Callable, Tuple
from datetime import datetime

from .transport import Transport, TransportMessage, Socket, Listener, Client, Server, Stream
from .options import Options, DialOptions, ListenOptions


class UDPSocket(Socket):
    """UDP socket implementation."""
    
    def __init__(self, socket_id: str, local: str, remote: str,
                 transport: asyncio.DatagramTransport, protocol: asyncio.DatagramProtocol,
                 timeout: int = 30, secure: bool = False, metadata: Optional[Dict[str, str]] = None):
        """Initialize UDP socket."""
        super().__init__(socket_id, local, remote, timeout, secure, metadata or {})
        self.transport = transport
        self.protocol = protocol
        self._closed = False
        self._message_queue = asyncio.Queue()
        
        # Set up protocol to forward messages to queue
        if hasattr(protocol, 'set_message_handler'):
            protocol.set_message_handler(self._handle_message)
    
    def _handle_message(self, data: bytes, addr: Tuple[str, int]) -> None:
        """Handle incoming message."""
        try:
            record = json.loads(data.decode('utf-8'))
            message = TransportMessage(
                id=record['id'],
                topic=record['topic'],
                body=record['body'].encode('utf-8') if isinstance(record['body'], str) else record['body'],
                headers=record['headers'],
                timestamp=datetime.fromisoformat(record['timestamp']) if record.get('timestamp') else datetime.now(),
                source=record['source'],
                destination=record['destination']
            )
            self._message_queue.put_nowait(message)
        except Exception as e:
            print(f"Error handling UDP message: {e}")
    
    async def send(self, message: TransportMessage) -> None:
        """Send message over UDP socket."""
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
        
        # Send data
        if self.remote:
            host, port = self.remote.split(':')
            self.transport.sendto(data, (host, int(port)))
        else:
            # Broadcast or multicast
            self.transport.sendto(data)
    
    async def recv(self) -> TransportMessage:
        """Receive message from UDP socket."""
        if self._closed:
            raise ConnectionError("Socket is closed")
        
        try:
            # Wait for message with timeout
            message = await asyncio.wait_for(
                self._message_queue.get(),
                timeout=self.timeout
            )
            return message
        except asyncio.TimeoutError:
            raise ConnectionError("Receive timeout")
    
    async def close(self) -> None:
        """Close UDP socket."""
        if not self._closed:
            self._closed = True
            if self.transport:
                self.transport.close()


class UDPProtocol(asyncio.DatagramProtocol):
    """UDP protocol implementation."""
    
    def __init__(self):
        """Initialize UDP protocol."""
        self.transport = None
        self.message_handler = None
    
    def connection_made(self, transport: asyncio.DatagramTransport) -> None:
        """Called when connection is made."""
        self.transport = transport
    
    def datagram_received(self, data: bytes, addr: Tuple[str, int]) -> None:
        """Called when datagram is received."""
        if self.message_handler:
            self.message_handler(data, addr)
    
    def error_received(self, exc: Exception) -> None:
        """Called when error is received."""
        print(f"UDP error: {exc}")
    
    def connection_lost(self, exc: Optional[Exception]) -> None:
        """Called when connection is lost."""
        if exc:
            print(f"UDP connection lost: {exc}")
    
    def set_message_handler(self, handler: Callable[[bytes, Tuple[str, int]], None]) -> None:
        """Set message handler."""
        self.message_handler = handler


class UDPClient(Client):
    """UDP client implementation."""
    
    def __init__(self, socket: UDPSocket):
        """Initialize UDP client."""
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


class UDPStream(Stream):
    """UDP stream implementation."""
    
    def __init__(self, socket: UDPSocket):
        """Initialize UDP stream."""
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


class UDPListener(Listener):
    """UDP listener implementation."""
    
    def __init__(self, addr: str, transport: asyncio.DatagramTransport, protocol: UDPProtocol,
                 secure: bool = False, metadata: Optional[Dict[str, str]] = None):
        """Initialize UDP listener."""
        super().__init__(addr, secure, metadata or {})
        self.transport = transport
        self.protocol = protocol
        self._closed = False
        self._handler = None
    
    async def accept(self, handler: Callable[[UDPSocket], None]) -> None:
        """Accept connections."""
        if self._closed:
            raise ConnectionError("Listener is closed")
        
        self._handler = handler
        
        def handle_message(data: bytes, addr: Tuple[str, int]) -> None:
            """Handle incoming message."""
            try:
                # Create socket for this client
                socket_id = f"udp-{addr[0]}:{addr[1]}-{datetime.now().timestamp()}"
                local_addr = self.addr
                remote_addr = f"{addr[0]}:{addr[1]}"
                
                # Create a new protocol for this socket
                client_protocol = UDPProtocol()
                client_protocol.transport = self.transport
                
                udp_socket = UDPSocket(
                    socket_id=socket_id,
                    local=local_addr,
                    remote=remote_addr,
                    transport=self.transport,
                    protocol=client_protocol,
                    secure=self.secure,
                    metadata=self.metadata
                )
                
                # Handle the message directly
                udp_socket._handle_message(data, addr)
                
                # Call handler
                handler(udp_socket)
                
            except Exception as e:
                print(f"Error handling UDP client: {e}")
        
        # Set message handler
        self.protocol.set_message_handler(handle_message)
    
    async def close(self) -> None:
        """Close listener."""
        if not self._closed:
            self._closed = True
            if self.transport:
                self.transport.close()


class UDPServer(Server):
    """UDP server implementation."""
    
    def __init__(self, listener: UDPListener):
        """Initialize UDP server."""
        self.listener = listener
    
    async def accept(self, handler: Callable[[Socket], None]) -> None:
        """Accept connections."""
        await self.listener.accept(handler)
    
    async def close(self) -> None:
        """Close server."""
        await self.listener.close()


class UDPTransport(Transport):
    """UDP transport implementation."""
    
    def __init__(self):
        """Initialize UDP transport."""
        self.options: Optional[Options] = None
    
    async def init(self, **kwargs) -> None:
        """Initialize UDP transport."""
        self.options = Options(**kwargs)
    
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
            metadata=kwargs.get('metadata', {})
        )
        
        try:
            # Create UDP endpoint
            loop = asyncio.get_event_loop()
            protocol = UDPProtocol()
            
            transport, _ = await loop.create_datagram_endpoint(
                lambda: protocol,
                remote_addr=(host, port)
            )
            
            # Get local address
            sock = transport.get_extra_info('socket')
            local_addr = f"{sock.getsockname()[0]}:{sock.getsockname()[1]}"
            remote_addr = f"{host}:{port}"
            
            # Create socket
            socket_id = f"udp-{remote_addr}-{datetime.now().timestamp()}"
            return UDPSocket(
                socket_id=socket_id,
                local=local_addr,
                remote=remote_addr,
                transport=transport,
                protocol=protocol,
                timeout=dial_opts.timeout,
                secure=dial_opts.secure,
                metadata=dial_opts.metadata
            )
            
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
            metadata=kwargs.get('metadata', {}),
            max_connections=kwargs.get('max_connections', self.options.max_connections),
            reuse_port=kwargs.get('reuse_port', False)
        )
        
        try:
            # Create UDP server
            loop = asyncio.get_event_loop()
            protocol = UDPProtocol()
            
            transport, _ = await loop.create_datagram_endpoint(
                lambda: protocol,
                local_addr=(host, port),
                reuse_port=listen_opts.reuse_port
            )
            
            # Get actual address
            sock = transport.get_extra_info('socket')
            actual_addr = f"{sock.getsockname()[0]}:{sock.getsockname()[1]}"
            
            return UDPListener(
                addr=actual_addr,
                transport=transport,
                protocol=protocol,
                secure=listen_opts.secure,
                metadata=listen_opts.metadata
            )
            
        except Exception as e:
            raise ConnectionError(f"Failed to listen on {host}:{port}: {e}")
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return "udp"