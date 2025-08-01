import time
import threading
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta

# Import dependencies (these would need to be implemented in py-micro)
from py_micro.transport import Client, Transport


class Conn(ABC):
    """Conn interface for pool connections."""
    
    @abstractmethod
    def id(self) -> str:
        """Return connection ID."""
        pass
    
    @abstractmethod
    def created(self) -> datetime:
        """Return connection creation time."""
        pass
    
    @abstractmethod
    def close(self) -> Optional[Exception]:
        """Close the connection."""
        pass


class Pool(ABC):
    """Pool interface for connection pooling."""
    
    @abstractmethod
    def close(self) -> Optional[Exception]:
        """Close the pool."""
        pass
    
    @abstractmethod
    def get(self, addr: str, opts: Optional[Dict[str, Any]] = None) -> tuple[Conn, Optional[Exception]]:
        """Get a connection from the pool."""
        pass
    
    @abstractmethod
    def release(self, conn: Conn, err: Optional[Exception]) -> Optional[Exception]:
        """Release a connection back to the pool."""
        pass


class PoolConn(Conn):
    """PoolConn represents a pooled connection."""
    
    def __init__(self, client: Client, pool_instance, conn_id: str, created_time: datetime):
        self.client = client
        self.pool_instance = pool_instance
        self._id = conn_id
        self._created = created_time
    
    def id(self) -> str:
        """Return connection ID."""
        return self._id
    
    def created(self) -> datetime:
        """Return connection creation time."""
        return self._created
    
    def close(self) -> Optional[Exception]:
        """Close the connection."""
        if self.client:
            return self.client.close()
        return None
    
    def __getattr__(self, name):
        """Delegate attribute access to the underlying client."""
        if self.client:
            return getattr(self.client, name)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")


class DefaultPool(Pool):
    """Default implementation of connection pool."""
    
    def __init__(self, transport=None, size: int = 1, ttl: timedelta = timedelta(minutes=1)):
        self.transport = transport
        self.size = size
        self.ttl = ttl
        self.conns: Dict[str, List[PoolConn]] = {}
        self.lock = threading.RLock()
        self._closed = False
    
    def close(self) -> Optional[Exception]:
        """Close the pool and all connections."""
        with self.lock:
            if self._closed:
                return None
            
            self._closed = True
            
            # Close all connections
            for addr_conns in self.conns.values():
                for conn in addr_conns:
                    try:
                        conn.close()
                    except Exception:
                        pass  # Ignore errors during cleanup
            
            self.conns.clear()
            return None
    
    def get(self, addr: str, opts: Optional[Dict[str, Any]] = None) -> tuple[Conn, Optional[Exception]]:
        """Get a connection from the pool.
        
        Args:
            addr: Address to connect to
            opts: Optional connection options
            
        Returns:
            tuple[Conn, Optional[Exception]]: (connection, error)
        """
        with self.lock:
            if self._closed:
                return None, Exception("pool is closed")
            
            # Get connections for this address
            addr_conns = self.conns.get(addr, [])
            
            # Check for existing valid connections
            now = datetime.now()
            for i, conn in enumerate(addr_conns):
                # Check if connection is still valid (within TTL)
                if now - conn.created() < self.ttl:
                    # Remove from pool and return
                    addr_conns.pop(i)
                    if not addr_conns:
                        del self.conns[addr]
                    else:
                        self.conns[addr] = addr_conns
                    return conn, None
            
            # No valid connections found, create a new one
            if not self.transport:
                return None, Exception("no transport available")
            
            try:
                # Create new client connection
                client = self.transport.dial(addr, opts or {})
                if not client:
                    return None, Exception("failed to create connection")
                
                # Create pool connection
                conn_id = f"{addr}_{int(time.time() * 1000000)}"  # microsecond timestamp
                pool_conn = PoolConn(client, self, conn_id, now)
                
                return pool_conn, None
                
            except Exception as e:
                return None, e
    
    def release(self, conn: Conn, err: Optional[Exception]) -> Optional[Exception]:
        """Release a connection back to the pool.
        
        Args:
            conn: Connection to release
            err: Error that occurred (if any)
            
        Returns:
            Optional[Exception]: Error if release failed
        """
        with self.lock:
            if self._closed:
                # Pool is closed, just close the connection
                if conn:
                    conn.close()
                return None
            
            # If there was an error, don't return to pool
            if err is not None:
                if conn:
                    conn.close()
                return None
            
            # Don't return to pool if not a PoolConn
            if not isinstance(conn, PoolConn):
                if conn:
                    conn.close()
                return None
            
            # Extract address from connection ID (simplified)
            conn_id = conn.id()
            addr = conn_id.rsplit('_', 1)[0] if '_' in conn_id else conn_id
            
            # Check if we have room in the pool
            addr_conns = self.conns.get(addr, [])
            if len(addr_conns) >= self.size:
                # Pool is full, close the connection
                conn.close()
                return None
            
            # Add back to pool
            addr_conns.append(conn)
            self.conns[addr] = addr_conns
            
            return None


def new_pool(transport=None, size: int = 1, ttl: timedelta = timedelta(minutes=1)) -> Pool:
    """Create a new connection pool.
    
    Args:
        transport: Transport to use for creating connections
        size: Maximum number of connections per address
        ttl: Time-to-live for connections
        
    Returns:
        Pool: New pool instance
    """
    return DefaultPool(transport=transport, size=size, ttl=ttl)