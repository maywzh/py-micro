import asyncio
import time
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from ..transport import Transport


class Conn(ABC):
    """Pool connection interface"""
    
    @abstractmethod
    def id(self) -> str:
        """Unique id of connection"""
        pass
    
    @abstractmethod
    def created(self) -> float:
        """Time it was created"""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close the connection"""
        pass


class Pool(ABC):
    """Pool interface for connection pooling"""
    
    @abstractmethod
    async def close(self) -> None:
        """Close the pool"""
        pass
    
    @abstractmethod
    async def get(self, addr: str, **opts) -> Conn:
        """Get a connection"""
        pass
    
    @abstractmethod
    async def release(self, conn: Conn, status: Optional[Exception] = None) -> None:
        """Release the connection"""
        pass


class PoolConn(Conn):
    """Pool connection implementation"""
    
    def __init__(self, socket, conn_id: str, created_time: float, close_timeout: float = 5.0, addr: str = ""):
        self.socket = socket
        self._id = conn_id
        self._created = created_time
        self.close_timeout = close_timeout
        self.addr = addr
    
    def id(self) -> str:
        return self._id
    
    def created(self) -> float:
        return self._created
    
    async def close(self) -> None:
        if hasattr(self.socket, 'close'):
            await self.socket.close()


class DefaultPool(Pool):
    """Default pool implementation"""
    
    def __init__(self, size: int = 1, ttl: float = 60.0, transport: Optional[Transport] = None, close_timeout: float = 5.0):
        self.size = size
        self.ttl = ttl
        self.transport = transport
        self.close_timeout = close_timeout
        self.conns: Dict[str, List[PoolConn]] = {}
        self._lock = asyncio.Lock()
    
    async def close(self) -> None:
        async with self._lock:
            for addr, conn_list in self.conns.items():
                for conn in conn_list:
                    try:
                        await conn.close()
                    except Exception:
                        pass
            self.conns.clear()
    
    async def get(self, addr: str, **opts) -> Conn:
        async with self._lock:
            # Get existing connections for this address
            conn_list = self.conns.get(addr, [])
            now = time.time()
            
            # Find a valid connection
            for i, conn in enumerate(conn_list):
                # Check if connection is still valid (not expired)
                if now - conn.created() <= self.ttl:
                    # Remove from pool and return
                    conn_list.pop(i)
                    return conn
                else:
                    # Connection expired, close it
                    try:
                        await conn.close()
                    except Exception:
                        pass
            
            # Clean up expired connections
            self.conns[addr] = [c for c in conn_list if now - c.created() <= self.ttl]
        
        # Create new connection
        return await self._new_conn(addr, **opts)
    
    async def release(self, conn: Conn, status: Optional[Exception] = None) -> None:
        if status is not None:
            # Connection has error, close it
            try:
                await conn.close()
            except Exception:
                pass
            return
        
        # Return connection to pool if it's a PoolConn and pool has space
        if isinstance(conn, PoolConn):
            async with self._lock:
                addr = conn.addr
                conn_list = self.conns.get(addr, [])
                
                # Check if we have space in the pool
                if len(conn_list) < self.size:
                    conn_list.append(conn)
                    self.conns[addr] = conn_list
                    return
        
        # Pool is full or not a PoolConn, close the connection
        try:
            await conn.close()
        except Exception:
            pass
    
    async def _new_conn(self, addr: str, **opts) -> Conn:
        """Create a new connection"""
        if self.transport is None:
            raise ValueError("Transport not configured")
        
        # Create new connection using transport
        socket = await self.transport.dial(addr, **opts)
        
        import uuid
        conn_id = str(uuid.uuid4())
        created_time = time.time()
        
        return PoolConn(socket, conn_id, created_time, self.close_timeout, addr)


def new_pool(size: int = 1, ttl: float = 60.0, transport: Optional[Transport] = None, close_timeout: float = 5.0) -> Pool:
    """Create a new pool"""
    return DefaultPool(size, ttl, transport, close_timeout)


def create_client_pool(size: int = 1, ttl: float = 60.0, transport: Optional[Transport] = None, close_timeout: float = 5.0) -> Pool:
    """Create a new client pool - alias for new_pool"""
    return new_pool(size, ttl, transport, close_timeout)