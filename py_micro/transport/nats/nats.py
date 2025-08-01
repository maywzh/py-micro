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
    
    def local(self) -> str:
        """Get local address."""
        return self.local_addr
    
    def remote(self) -> str:
        """Get remote address."""
        return self.remote_addr


class NATSSocket(Socket):
    """NATS transport socket."""
    
    def __init__(self, conn: NATS, msg: Any, local: str, remote: str, opts: Options):
        self.conn = conn
        self.msg = msg
        self.local_addr = local
        self.remote_addr = remote
        self.opts = opts
        self.closed = False
        self.recv_chan = asyncio.Queue()
        self.close_chan = asyncio.Event()
        self.buffer_lock = asyncio.Lock()
        self.buffer = []
    
    async def send(self, message: TransportMessage) -> None:
        """Send message."""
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
        
        # Send to reply subject if available
        if self.msg and hasattr(self.msg, 'reply') and self.msg.reply:
            await self.conn.publish(self.msg.reply, data)
        else:
            await self.conn.publish(self.remote_addr, data)
    
    async def recv(self) -> TransportMessage:
        """Receive message."""
        if self.closed:
            raise NATSTransportError("Socket is closed")
        
        # Check buffer first
        async with self.buffer_lock:
            if self.buffer:
                msg = self.buffer.pop(0)
                return self._unmarshal_message(msg)
        
        # Wait for new message
        try:
            msg = await asyncio.wait_for(self.recv_chan.get(), timeout=10.0)
            return self._unmarshal_message(msg)
        except asyncio.TimeoutError:
            raise NATSTransportError("Receive timeout exceeded")
    
    def _unmarshal_message(self, msg) -> TransportMessage:
        """Unmarshal NATS message to TransportMessage."""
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
            self.close_chan.set()
    
    def local(self) -> str:
        """Get local address."""
        return self.local_addr
    
    def remote(self) -> str:
        """Get remote address."""
        return self.remote_addr


class NATSListener(Listener):
    """NATS transport listener."""
    
    def __init__(self, conn: NATS, addr: str, opts: ListenOptions):
        self.conn = conn
        self.addr = addr
        self.opts = opts
        self.exit_chan = asyncio.Event()
        self.sockets = {}
        self.socket_lock = asyncio.RWLock()
    
    async def accept(self, handler: Callable[[Socket], None]) -> None:
        """Accept connections."""
        # Subscribe to the address
        sub = await self.conn.subscribe(self.addr)
        
        try:
            while not self.exit_chan.is_set():
                try:
                    # Wait for message with timeout
                    msg = await asyncio.wait_for(sub.next_msg(), timeout=1.0)
                    
                    # Create socket for this message
                    socket_id = msg.reply or f"{msg.subject}_{uuid.uuid4().hex[:8]}"
                    
                    async with self.socket_lock.writer():
                        if socket_id not in self.sockets:
                            socket = NATSSocket(
                                conn=self.conn,
                                msg=msg,
                                local=self.addr,
                                remote=msg.reply or msg.subject,
                                opts=self.opts
                            )
                            self.sockets[socket_id] = socket
                            
                            # Handle socket in background
                            asyncio.create_task(self._handle_socket(socket, handler))
                        else:
                            # Add message to existing socket's buffer
                            socket = self.sockets[socket_id]
                            async with socket.buffer_lock:
                                socket.buffer.append(msg)
                            await socket.recv_chan.put(msg)
                
                except asyncio.TimeoutError:
                    # Continue loop on timeout
                    continue
                except Exception as e:
                    # Log error and continue
                    print(f"Error in NATS listener: {e}")
                    continue
        
        finally:
            await sub.unsubscribe()
    
    async def _handle_socket(self, socket: NATSSocket, handler: Callable[[Socket], None]) -> None:
        """Handle socket in background."""
        try:
            await handler(socket)
        except Exception as e:
            print(f"Error handling socket: {e}")
        finally:
            # Clean up socket
            async with self.socket_lock.writer():
                socket_id = f"{socket.remote_addr}_{id(socket)}"
                if socket_id in self.sockets:
                    del self.sockets[socket_id]
            await socket.close()
    
    async def close(self) -> None:
        """Close listener."""
        self.exit_chan.set()
        
        # Close all sockets
        async with self.socket_lock.writer():
            for socket in self.sockets.values():
                await socket.close()
            self.sockets.clear()
    
    def addr(self) -> str:
        """Get listener address."""
        return self.addr


class NATSTransport(Transport):
    """NATS transport implementation."""
    
    def __init__(self):
        self.addrs = []
        self.opts = Options()
        self.nats_opts = {}
    
    def configure(self, **kwargs) -> None:
        """Configure transport options."""
        for key, value in kwargs.items():
            if hasattr(self.opts, key):
                setattr(self.opts, key, value)
            else:
                self.nats_opts[key] = value
    
    async def init(self, **kwargs) -> None:
        """Initialize transport."""
        self.configure(**kwargs)
        
        if 'addrs' in kwargs:
            self.addrs = self._set_addrs(kwargs['addrs'])
    
    async def options(self) -> Dict[str, Any]:
        """Get transport options."""
        return {
            'addrs': self.addrs,
            'opts': self.opts.__dict__,
            'nats_opts': self.nats_opts
        }
    
    def _set_addrs(self, addrs):
        """Set and normalize addresses."""
        if isinstance(addrs, str):
            addrs = [addrs]
        
        result = []
        for addr in addrs:
            if '://' not in addr:
                addr = f'nats://{addr}'
            result.append(addr)
        
        return result
    
    async def dial(self, addr: str, **kwargs) -> NATSClient:
        """Dial to NATS server."""
        if nats is None:
            raise NATSTransportError("NATS client not available. Install nats-py package.")
        
        # Parse dial options
        dial_opts = DialOptions(**kwargs)
        
        # Connect to NATS
        nc = NATS()
        servers = self.addrs if self.addrs else ['nats://localhost:4222']
        await nc.connect(servers=servers, **self.nats_opts)
        
        # Create unique client ID
        client_id = f"client_{uuid.uuid4().hex[:8]}"
        
        # Subscribe to reply subject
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
        """Listen on NATS subject."""
        if nats is None:
            raise NATSTransportError("NATS client not available. Install nats-py package.")
        
        # Parse listen options
        listen_opts = ListenOptions(**kwargs)
        
        # Connect to NATS
        nc = NATS()
        servers = self.addrs if self.addrs else ['nats://localhost:4222']
        await nc.connect(servers=servers, **self.nats_opts)
        
        return NATSListener(conn=nc, addr=addr, opts=listen_opts)
    
    def string(self) -> str:
        """Get transport string representation."""
        return "nats"


def new_transport(**kwargs) -> NATSTransport:
    """Create new NATS transport."""
    transport = NATSTransport()
    transport.configure(**kwargs)
    return transport