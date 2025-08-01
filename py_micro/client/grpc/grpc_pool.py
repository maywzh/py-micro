import threading
import time
from typing import Dict, Optional, Any
from enum import Enum

import grpc


class ConnectivityState(Enum):
    """GRPC connectivity states."""
    IDLE = "IDLE"
    CONNECTING = "CONNECTING"
    READY = "READY"
    TRANSIENT_FAILURE = "TRANSIENT_FAILURE"
    SHUTDOWN = "SHUTDOWN"


class PoolConn:
    """Pool connection wrapper."""
    
    def __init__(self, client_conn: Any, err: Optional[Exception], addr: str, 
                 pool: 'Pool', sp: 'StreamsPool', streams: int, created: int):
        # grpc conn
        self.client_conn = client_conn
        self.err = err
        self.addr = addr
        
        # pool and streams pool
        self.pool = pool
        self.sp = sp
        self.streams = streams
        self.created = created
        
        # list
        self.pre: Optional['PoolConn'] = None
        self.next: Optional['PoolConn'] = None
        self.in_list = False
    
    def get_state(self) -> ConnectivityState:
        """Get connection state."""
        if not grpc or not self.client_conn:
            return ConnectivityState.SHUTDOWN
        
        try:
            # Check connectivity state
            state = self.client_conn.get_state()
            if state == grpc.ChannelConnectivity.IDLE:
                return ConnectivityState.IDLE
            elif state == grpc.ChannelConnectivity.CONNECTING:
                return ConnectivityState.CONNECTING
            elif state == grpc.ChannelConnectivity.READY:
                return ConnectivityState.READY
            elif state == grpc.ChannelConnectivity.TRANSIENT_FAILURE:
                return ConnectivityState.TRANSIENT_FAILURE
            elif state == grpc.ChannelConnectivity.SHUTDOWN:
                return ConnectivityState.SHUTDOWN
            else:
                return ConnectivityState.SHUTDOWN
        except Exception:
            return ConnectivityState.SHUTDOWN
    
    def close(self):
        """Close the connection."""
        self.pool.release(self.addr, self, self.err)


class StreamsPool:
    """Streams pool for managing connections."""
    
    def __init__(self):
        # head of list
        self.head = PoolConn(None, None, "", None, None, 0, 0)
        # busy conns list
        self.busy = PoolConn(None, None, "", None, None, 0, 0)
        # the size of list
        self.count = 0
        # idle conn
        self.idle = 0


class Pool:
    """Connection pool for GRPC clients."""
    
    def __init__(self, size: int, ttl: int, max_streams: int, max_idle: int):
        self.size = size
        self.ttl = ttl  # in seconds
        
        # max streams on a *poolConn
        self.max_streams = max_streams if max_streams > 0 else 1
        # max idle conns
        self.max_idle = max_idle if max_idle >= 0 else 0
        
        self._lock = threading.Lock()
        self.conns: Dict[str, StreamsPool] = {}
    
    def get_conn(self, dial_ctx: Any, addr: str, *opts) -> tuple[Optional[PoolConn], Optional[Exception]]:
        """Get a connection from the pool."""
        now = int(time.time())
        
        with self._lock:
            sp = self.conns.get(addr)
            if not sp:
                sp = StreamsPool()
                self.conns[addr] = sp
            
            # while we have conns check streams and then return one
            # otherwise we'll create a new conn
            conn = sp.head.next
            while conn is not None:
                # check conn state
                # https://github.com/grpc/grpc/blob/master/doc/connectivity-semantics-and-api.md
                state = conn.get_state()
                
                if state == ConnectivityState.CONNECTING:
                    conn = conn.next
                    continue
                elif state == ConnectivityState.SHUTDOWN:
                    next_conn = conn.next
                    if conn.streams == 0:
                        remove_conn(conn)
                        sp.idle -= 1
                    conn = next_conn
                    continue
                elif state == ConnectivityState.TRANSIENT_FAILURE:
                    next_conn = conn.next
                    if conn.streams == 0:
                        remove_conn(conn)
                        if conn.client_conn:
                            conn.client_conn.close()
                        sp.idle -= 1
                    conn = next_conn
                    continue
                elif state in [ConnectivityState.READY, ConnectivityState.IDLE]:
                    pass
                
                # a old conn
                if now - conn.created > self.ttl:
                    next_conn = conn.next
                    if conn.streams == 0:
                        remove_conn(conn)
                        if conn.client_conn:
                            conn.client_conn.close()
                        sp.idle -= 1
                    conn = next_conn
                    continue
                
                # a busy conn
                if conn.streams >= self.max_streams:
                    next_conn = conn.next
                    remove_conn(conn)
                    add_conn_after(conn, sp.busy)
                    conn = next_conn
                    continue
                
                # a idle conn
                if conn.streams == 0:
                    sp.idle -= 1
                
                # a good conn
                conn.streams += 1
                return conn, None
        
        # create new conn
        try:
            if not grpc:
                return None, Exception("grpc module not available")
            
            cc = grpc.insecure_channel(addr, options=opts)
            conn = PoolConn(cc, None, addr, self, sp, 1, int(time.time()))
            
            # add conn to streams pool
            with self._lock:
                if sp.count < self.size:
                    add_conn_after(conn, sp.head)
            
            return conn, None
        except Exception as e:
            return None, e
    
    def release(self, addr: str, conn: PoolConn, err: Optional[Exception]):
        """Release a connection back to the pool."""
        with self._lock:
            pool, sp, created = conn.pool, conn.sp, conn.created
            
            # try to add conn
            if not conn.in_list and sp.count < pool.size:
                add_conn_after(conn, sp.head)
            
            if not conn.in_list:
                if conn.client_conn:
                    conn.client_conn.close()
                return
            
            # a busy conn
            if conn.streams >= pool.max_streams:
                remove_conn(conn)
                add_conn_after(conn, sp.head)
            
            conn.streams -= 1
            
            # if streams == 0, we can do something
            if conn.streams == 0:
                # 1. it has errored
                # 2. too many idle conn or
                # 3. conn is too old
                now = int(time.time())
                if err is not None or sp.idle >= pool.max_idle or now - created > pool.ttl:
                    remove_conn(conn)
                    if conn.client_conn:
                        conn.client_conn.close()
                    return
                sp.idle += 1


def new_pool(size: int, ttl_seconds: int, idle: int, ms: int) -> Pool:
    """Create a new connection pool."""
    if ms <= 0:
        ms = 1
    if idle < 0:
        idle = 0
    return Pool(size, ttl_seconds, ms, idle)


def remove_conn(conn: PoolConn):
    """Remove connection from the list."""
    if conn.pre is not None:
        conn.pre.next = conn.next
    if conn.next is not None:
        conn.next.pre = conn.pre
    conn.pre = None
    conn.next = None
    conn.in_list = False
    conn.sp.count -= 1


def add_conn_after(conn: PoolConn, after: PoolConn):
    """Add connection after the specified connection."""
    conn.next = after.next
    conn.pre = after
    if after.next is not None:
        after.next.pre = conn
    after.next = conn
    conn.in_list = True
    conn.sp.count += 1