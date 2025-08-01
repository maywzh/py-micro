"""NATS transport implementation for py-micro."""

import asyncio
import json
import uuid
from typing import Dict, Optional, Any, Callable
from datetime import datetime, timedelta
import time

import nats
from nats.aio.client import Client as NATS

from ..transport import Transport, TransportMessage, Socket, Client, Listener
from ..options import Options, DialOptions, ListenOptions


class NATSTransportError(Exception):
    """NATS transport specific error."""
    pass


class NATSClient(Client):
    """NATS transport client."""
    
    def __init__(self, conn: NATS, addr: str, client_id: str, local: str, remote: str, 
                 sub: Any, opts: DialOptions):
        self.conn = conn
        self.addr = addr
        self.id = client_id
        self.local_addr = local
        self.remote_addr = remote
        self.sub = sub
        self.opts = opts
        self.closed = False
    
    async def send(self, message: TransportMessage) -> None:
        """Send message."""
        if self.closed:
            raise NATSTransportError("Client is closed")
        
        # Marshal message
        data = json.dumps({
            'id': message.id,
            'topic': message.topic,
            'body': message.body.decode('utf-8') if isinstance(message.body, bytes) else message.body,
            'headers': message.headers,
            'timestamp': message.timestamp.isoformat() if message.timestamp else None,
            'source': message.source,
            'destination': message.destination
        }).encode('utf-8')
        
        # Send with timeout if specified
        if self.opts.timeout > 0:
            try:
                await asyncio.wait_for(
                    self.conn.publish(self.addr, data, reply=self.id),
                    timeout=self.opts.timeout
                )
            except asyncio.TimeoutError:
                raise NATSTransportError("Send timeout exceeded")
        else:
            await self.conn.publish(self.addr, data, reply=self.id)
    
    async def recv(self) -> TransportMessage:
        """Receive message."""
        if self.closed:
            raise NATSTransportError("Client is closed")
        
        timeout = self.opts.timeout if self.opts.timeout > 0 else 10.0
        
        try:
            msg = await asyncio.wait_for(self.sub.next_msg(), timeout=timeout)
        except asyncio.TimeoutError:
            raise NATSTransportError("Receive timeout exceeded")
        
        # Unmarshal message
        try:
            data = json.loads(msg.data.decode('utf-8'))
            return TransportMessage(
                id=data.get('id', ''),
                topic=data.get('topic', ''),
                body=data.get('body', '').encode('utf-8') if isinstance(data.get('body'), str) else data.get('body', b''),
                headers=data.get('headers', {}),
                timestamp=datetime.fromisoformat(data['timestamp']) if data.get('timestamp') else None,
                source=data.get('source', ''),
                destination=data.get('destination', '')
            )
        except (json.JSONDecodeError, KeyError) as e:
            raise NATSTransportError(f"Failed to unmarshal message: {e}")
    
    async def close(self) -> None:
        """Close client."""
        if not self.closed:
            self.closed = True
            if self.sub:
                await self.sub.unsubscribe()
            if self.conn:
                await self.conn.close()


class NATSSocket(Socket):
    """NATS transport socket."""
    
    def __init__(self, conn: NATS, msg: Any, local: str, remote: str, opts: Options):
        super().__init__(id=str(uuid.uuid4()), local=local, remote=remote)
        self.conn = conn
        self.msg = msg
        self.opts = opts
        self.closed = False
        self.recv_queue: asyncio.Queue = asyncio.Queue()
        self.backlog = []
    
    async def send(self, message: TransportMessage) -> None:
        """Send message through socket."""
        if self.closed:
            raise NATSTransportError("Socket is closed")
        
        # Marshal message
        data = json.dumps({
            'id': message.id,
            'topic': message.topic,
            'body': message.body.decode('utf-8') if isinstance(message.body, bytes) else message.body,
            'headers': message.headers,
            'timestamp': message.timestamp.isoformat() if message.timestamp else None,
            'source': message.source,
            'destination': message.destination
        }).encode('utf-8')
        
        # Send response
        if self.msg and self.msg.reply:
            await self.conn.publish(self.msg.reply, data)
    
    async def recv(self) -> TransportMessage:
        """Receive message from socket."""
        if self.closed:
            raise NATSTransportError("Socket is closed")
        
        timeout = self.opts.timeout if self.opts.timeout > 0 else None
        
        try:
            if timeout:
                msg = await asyncio.wait_for(self.recv_queue.get(), timeout=timeout)
            else:
                msg = await self.recv_queue.get()
        except asyncio.TimeoutError:
            raise NATSTransportError("Receive timeout exceeded")
        
        # Unmarshal message
        try:
            data = json.loads(msg.data.decode('utf-8'))
            return TransportMessage(
                id=data.get('id', ''),
                topic=data.get('topic', ''),
                body=data.get('body', '').encode('utf-8') if isinstance(data.get('body'), str) else data.get('body', b''),
                headers=data.get('headers', {}),
                timestamp=datetime.fromisoformat(data['timestamp']) if data.get('timestamp') else None,
                source=data.get('source', ''),
                destination=data.get('destination', '')
            )
        except (json.JSONDecodeError, KeyError) as e:
            raise NATSTransportError(f"Failed to unmarshal message: {e}")
    
    async def close(self) -> None:
        """Close socket."""
        if not self.closed:
            self.closed = True


class NATSListener(Listener):
    """NATS transport listener."""
    
    def __init__(self, conn: NATS, addr: str, opts: ListenOptions):
        super().__init__(addr=addr)
        self.conn = conn
        self.opts = opts
        self.closed = False
        self.sockets: Dict[str, NATSSocket] = {}
        self.exit_event = asyncio.Event()
    
    async def accept(self, handler: Callable[[Socket], None]) -> None:
        """Accept connections."""
        if self.closed:
            raise NATSTransportError("Listener is closed")
        
        async def message_handler(msg):
            if self.closed:
                return
            
            # Create socket for this message
            socket = NATSSocket(
                conn=self.conn,
                msg=msg,
                local=self.addr,
                remote=msg.reply or "unknown",
                opts=self.opts
            )
            
            # Add to socket map
            self.sockets[socket.id] = socket
            
            # Add message to socket's receive queue
            await socket.recv_queue.put(msg)
            
            # Call handler
            if handler:
                await handler(socket)
        
        # Subscribe to the address
        sub = await self.conn.subscribe(self.addr, cb=message_handler)
        
        # Wait for exit signal
        await self.exit_event.wait()
        
        # Cleanup
        await sub.unsubscribe()
    
    async def close(self) -> None:
        """Close listener."""
        if not self.closed:
            self.closed = True
            self.exit_event.set()
            
            # Close all sockets
            for socket in self.sockets.values():
                await socket.close()
            self.sockets.clear()


class NATSTransport(Transport):
    """NATS transport implementation."""
    
    def __init__(self):
        self.addrs = []
        self.opts = Options()
        self.nats_opts = {}
        
        if nats is None:
            raise ImportError("nats-py is required for NATS transport. Install with: pip install nats-py")
    
    async def init(self, **kwargs) -> None:
        """Initialize transport."""
        # Configure options
        if 'addrs' in kwargs:
            self.addrs = kwargs['addrs']
        if 'timeout' in kwargs:
            self.opts.timeout = kwargs['timeout']
        if 'secure' in kwargs:
            self.opts.secure = kwargs['secure']
        if 'tls_config' in kwargs:
            self.opts.tls_config = kwargs['tls_config']
    
    async def options(self) -> Dict[str, Any]:
        """Get transport options."""
        return {
            'addrs': self.addrs,
            'timeout': self.opts.timeout,
            'secure': self.opts.secure,
            'tls_config': self.opts.tls_config
        }
    
    def _set_addrs(self, addrs):
        """Set and normalize addresses."""
        c_addrs = []
        for addr in addrs:
            if not addr:
                continue
            if not addr.startswith('nats://'):
                addr = 'nats://' + addr
            c_addrs.append(addr)
        
        if not c_addrs:
            c_addrs = ['nats://localhost:4222']
        
        return c_addrs
    
    async def dial(self, addr: str, **kwargs) -> NATSClient:
        """Dial to an address."""
        dial_opts = DialOptions(**kwargs)
        
        # Normalize addresses
        addrs = self._set_addrs([addr] if addr else self.addrs)
        
        # Connect to NATS
        nc = NATS()
        await nc.connect(servers=addrs)
        
        # Create unique client ID
        client_id = str(uuid.uuid4())
        
        # Subscribe for responses
        sub = await nc.subscribe(client_id)
        
        return NATSClient(
            conn=nc,
            addr=addr,
            client_id=client_id,
            local=client_id,
            remote=addr,
            sub=sub,
            opts=dial_opts
        )
    
    async def listen(self, addr: str, **kwargs) -> NATSListener:
        """Listen on an address."""
        listen_opts = ListenOptions(**kwargs)
        
        # Normalize addresses
        addrs = self._set_addrs(self.addrs)
        
        # Connect to NATS
        nc = NATS()
        await nc.connect(servers=addrs)
        
        return NATSListener(
            conn=nc,
            addr=addr,
            opts=listen_opts
        )
    
    def string(self) -> str:
        """Return the name of the implementation."""
        return "nats"


def new_transport(**kwargs) -> NATSTransport:
    """Create a new NATS transport."""
    transport = NATSTransport()
    return transport