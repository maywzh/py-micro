"""Memory transport implementation for py-micro.

This module provides an in-memory transport implementation similar to go-micro's memory transport,
allowing for fast local communication without network overhead.
"""

import asyncio
import uuid
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime
from collections import defaultdict
import json
import copy

from . import Transport, TransportMessage, TransportOptions


class MemorySocket:
    """Memory socket for in-memory communication."""
    
    def __init__(self, local_addr: str, remote_addr: str):
        self.local_addr = local_addr
        self.remote_addr = remote_addr
        self.closed = False
        self.send_queue: asyncio.Queue = asyncio.Queue()
        self.recv_queue: asyncio.Queue = asyncio.Queue()
        
    async def send(self, message: TransportMessage) -> None:
        """Send message through socket."""
        if self.closed:
            raise ConnectionError("Socket is closed")
        
        # Deep copy to avoid shared state issues
        msg_copy = copy.deepcopy(message)
        await self.send_queue.put(msg_copy)
    
    async def recv(self, timeout: Optional[float] = None) -> TransportMessage:
        """Receive message from socket."""
        if self.closed:
            raise ConnectionError("Socket is closed")
        
        try:
            if timeout:
                message = await asyncio.wait_for(self.recv_queue.get(), timeout=timeout)
            else:
                message = await self.recv_queue.get()
            return message
        except asyncio.TimeoutError:
            raise TimeoutError("Receive timeout")
    
    def close(self):
        """Close the socket."""
        self.closed = True
        
        # Clear queues
        while not self.send_queue.empty():
            try:
                self.send_queue.get_nowait()
            except asyncio.QueueEmpty:
                break
                
        while not self.recv_queue.empty():
            try:
                self.recv_queue.get_nowait()
            except asyncio.QueueEmpty:
                break


class MemoryListener:
    """Memory listener for accepting connections."""
    
    def __init__(self, addr: str):
        self.addr = addr
        self.closed = False
        self.accept_queue: asyncio.Queue = asyncio.Queue()
        self.sockets: List[MemorySocket] = []
    
    async def accept(self, timeout: Optional[float] = None) -> MemorySocket:
        """Accept a new connection."""
        if self.closed:
            raise ConnectionError("Listener is closed")
        
        try:
            if timeout:
                socket = await asyncio.wait_for(self.accept_queue.get(), timeout=timeout)
            else:
                socket = await self.accept_queue.get()
            self.sockets.append(socket)
            return socket
        except asyncio.TimeoutError:
            raise TimeoutError("Accept timeout")
    
    async def _add_connection(self, socket: MemorySocket):
        """Add a new connection to the accept queue."""
        await self.accept_queue.put(socket)
    
    def close(self):
        """Close the listener."""
        self.closed = True
        
        # Close all sockets
        for socket in self.sockets:
            socket.close()
        
        # Clear accept queue
        while not self.accept_queue.empty():
            try:
                self.accept_queue.get_nowait()
            except asyncio.QueueEmpty:
                break


class MemoryTransport(Transport):
    """Memory transport implementation."""
    
    # Global registry of listeners and connections
    _listeners: Dict[str, MemoryListener] = {}
    _connections: Dict[str, List[MemorySocket]] = defaultdict(list)
    _lock = asyncio.Lock()
    
    def __init__(self):
        self.options: Optional[TransportOptions] = None
        self.socket: Optional[MemorySocket] = None
        self.listener: Optional[MemoryListener] = None
        self.local_addr: Optional[str] = None
        self.remote_addr: Optional[str] = None
    
    async def init(self, options: TransportOptions) -> None:
        """Initialize memory transport."""
        self.options = options
        self.local_addr = f"{options.host}:{options.port}"
    
    async def connect(self, remote_addr: Optional[str] = None) -> None:
        """Connect to a remote address."""
        if not self.options:
            raise ValueError("Transport not initialized")
        
        if remote_addr:
            self.remote_addr = remote_addr
        else:
            self.remote_addr = self.local_addr
        
        async with self._lock:
            # Create socket pair
            client_socket = MemorySocket(self.local_addr, self.remote_addr)
            server_socket = MemorySocket(self.remote_addr, self.local_addr)
            
            # Connect the sockets (cross-wire the queues)
            client_socket.recv_queue = server_socket.send_queue
            server_socket.recv_queue = client_socket.send_queue
            
            self.socket = client_socket
            
            # Add server socket to listener if exists
            if self.remote_addr in self._listeners:
                listener = self._listeners[self.remote_addr]
                await listener._add_connection(server_socket)
            
            # Track connection
            self._connections[self.remote_addr].append(server_socket)
    
    async def disconnect(self) -> None:
        """Disconnect from remote."""
        if self.socket:
            self.socket.close()
            self.socket = None
    
    async def send(self, message: TransportMessage) -> None:
        """Send message."""
        if not self.socket:
            raise ValueError("Not connected")
        
        await self.socket.send(message)
    
    async def receive(self, timeout: Optional[float] = None) -> TransportMessage:
        """Receive message."""
        if not self.socket:
            raise ValueError("Not connected")
        
        return await self.socket.recv(timeout)
    
    async def close(self) -> None:
        """Close transport."""
        await self.disconnect()
        
        if self.listener:
            self.listener.close()
            async with self._lock:
                if self.local_addr in self._listeners:
                    del self._listeners[self.local_addr]
    
    async def listen(self) -> MemoryListener:
        """Start listening for connections."""
        if not self.options:
            raise ValueError("Transport not initialized")
        
        async with self._lock:
            if self.local_addr in self._listeners:
                raise ValueError(f"Address {self.local_addr} already in use")
            
            self.listener = MemoryListener(self.local_addr)
            self._listeners[self.local_addr] = self.listener
            
            return self.listener
    
    async def dial(self, addr: str, timeout: Optional[float] = None) -> 'MemoryTransport':
        """Dial to a remote address."""
        transport = MemoryTransport()
        await transport.init(self.options)
        await transport.connect(addr)
        return transport
    
    async def start_server(self, handler: Callable[[TransportMessage], None]) -> None:
        """Start memory server."""
        listener = await self.listen()
        
        async def handle_connections():
            while not listener.closed:
                try:
                    socket = await listener.accept(timeout=1.0)
                    asyncio.create_task(self._handle_socket(socket, handler))
                except TimeoutError:
                    continue
                except Exception as e:
                    if not listener.closed:
                        print(f"Error accepting connection: {e}")
                    break
        
        await handle_connections()
    
    async def _handle_socket(self, socket: MemorySocket, handler: Callable[[TransportMessage], None]):
        """Handle socket messages."""
        try:
            while not socket.closed:
                try:
                    message = await socket.recv(timeout=1.0)
                    handler(message)
                except TimeoutError:
                    continue
                except Exception as e:
                    if not socket.closed:
                        print(f"Error handling message: {e}")
                    break
        finally:
            socket.close()
    
    @classmethod
    async def cleanup(cls):
        """Cleanup all memory transport resources."""
        async with cls._lock:
            # Close all listeners
            for listener in cls._listeners.values():
                listener.close()
            cls._listeners.clear()
            
            # Close all connections
            for sockets in cls._connections.values():
                for socket in sockets:
                    socket.close()
            cls._connections.clear()
    
    def __str__(self) -> str:
        return f"MemoryTransport(local={self.local_addr}, remote={self.remote_addr})"
    
    def __repr__(self) -> str:
        return self.__str__()


# Helper functions for creating memory transport instances
def new_memory_transport() -> MemoryTransport:
    """Create a new memory transport instance."""
    return MemoryTransport()


async def create_memory_pair() -> tuple[MemoryTransport, MemoryTransport]:
    """Create a pair of connected memory transports."""
    options = TransportOptions(host="memory", port=0)
    
    transport1 = MemoryTransport()
    transport2 = MemoryTransport()
    
    await transport1.init(options)
    await transport2.init(options)
    
    # Create direct connection
    addr1 = f"memory:{uuid.uuid4()}"
    addr2 = f"memory:{uuid.uuid4()}"
    
    await transport1.connect(addr2)
    await transport2.connect(addr1)
    
    return transport1, transport2