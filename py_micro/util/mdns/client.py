import asyncio
import socket
import struct
import time
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, field
from contextlib import asynccontextmanager
import threading
import ipaddress
from concurrent.futures import ThreadPoolExecutor

import dns.message
import dns.query
import dns.rdatatype
import dns.rdataclass
import dns.name

from ...logger import logger

# mDNS constants
MDNS_GROUP_IPV4 = "224.0.0.251"
MDNS_GROUP_IPV6 = "ff02::fb"
MDNS_PORT = 5353

# Wildcard addresses for binding
MDNS_WILDCARD_ADDR_IPV4 = ("0.0.0.0", MDNS_PORT)
MDNS_WILDCARD_ADDR_IPV6 = ("::", MDNS_PORT)


@dataclass
class ServiceEntry:
    """ServiceEntry represents a discovered mDNS service."""
    name: str = ""
    host: str = ""
    info: str = ""
    addr_v4: Optional[str] = None  # IPv4 address as string
    addr_v6: Optional[str] = None  # IPv6 address as string
    info_fields: List[str] = field(default_factory=list)
    
    # Deprecated field for compatibility
    addr: Optional[str] = None
    
    port: int = 0
    ttl: int = 0
    type: int = 0
    
    # Internal fields
    has_txt: bool = False
    sent: bool = False
    
    def complete(self) -> bool:
        """Check if this service entry is complete."""
        return (
            self.name != "" and
            self.host != "" and
            self.port > 0 and
            (self.addr_v4 is not None or self.addr_v6 is not None)
        )


@dataclass
class QueryParam:
    """QueryParam is used to customize how a Lookup is performed."""
    context: Optional[Any] = None  # Context for cancellation
    interface: Optional[str] = None  # Network interface to use
    entries: Optional[asyncio.Queue] = None  # Channel for entries
    service: str = ""
    domain: str = "local"
    timeout: float = 1.0  # Timeout in seconds
    type: int = dns.rdatatype.PTR if hasattr(dns, 'rdatatype') else 12
    want_unicast_response: bool = False


def default_params(service: str) -> QueryParam:
    """DefaultParams returns a default set of QueryParam's."""
    return QueryParam(
        service=service,
        domain="local",
        timeout=1.0,
        entries=asyncio.Queue(),
        want_unicast_response=False,
    )


async def query(params: QueryParam) -> None:
    """Query looks up a given service, in a domain, waiting at most
    for a timeout before finishing the query. The results are streamed
    to a queue.
    """
    # Create a new client
    client = await _new_client()
    try:
        # Set the multicast interface
        if params.interface is not None:
            await client.set_interface(params.interface, False)
        
        # Ensure defaults are set
        if params.domain == "":
            params.domain = "local"
        
        if params.context is None:
            if params.timeout == 0:
                params.timeout = 1.0
            # Create timeout context
            params.context = asyncio.create_task(asyncio.sleep(params.timeout))
        
        # Run the query
        await client.query(params)
    finally:
        await client.close()


async def listen(entries: asyncio.Queue, exit_event: asyncio.Event) -> None:
    """Listen listens indefinitely for multicast updates."""
    # Create a new client
    client = await _new_client()
    try:
        await client.set_interface(None, True)
        
        # Start listening for response packets
        msg_queue = asyncio.Queue(maxsize=32)
        
        # Start receiver tasks
        tasks = [
            asyncio.create_task(client.recv(client.ipv4_unicast_conn, msg_queue)),
            asyncio.create_task(client.recv(client.ipv6_unicast_conn, msg_queue)),
            asyncio.create_task(client.recv(client.ipv4_multicast_conn, msg_queue)),
            asyncio.create_task(client.recv(client.ipv6_multicast_conn, msg_queue)),
        ]
        
        in_progress = {}
        
        try:
            while True:
                done, pending = await asyncio.wait([
                    asyncio.create_task(exit_event.wait()),
                    asyncio.create_task(msg_queue.get())
                ], return_when=asyncio.FIRST_COMPLETED)
                
                for task in done:
                    if task == exit_event.wait():
                        return
                    
                    # Got a message
                    msg = task.result()
                    entry = _message_to_entry(msg, in_progress)
                    if entry is None:
                        continue
                    
                    # Check if this entry is complete
                    if entry.complete():
                        if entry.sent:
                            continue
                        entry.sent = True
                        await entries.put(entry)
                        in_progress = {}  # Reset
                    else:
                        # Fire off a node specific query
                        query_msg = _create_query_message(entry.name, dns.rdatatype.PTR if hasattr(dns, 'rdatatype') else 12)
                        try:
                            await client.send_query(query_msg)
                        except Exception as e:
                            logger.error(f"[mdns] failed to query instance {entry.name}: {e}")
                
                # Cancel pending tasks
                for task in pending:
                    task.cancel()
        finally:
            # Cancel all receiver tasks
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        await client.close()


async def lookup(service: str, entries: asyncio.Queue) -> None:
    """Lookup is the same as Query, however it uses all the default parameters."""
    params = default_params(service)
    params.entries = entries
    await query(params)


class _Client:
    """Client provides a query interface that can be used to
    search for service providers using mDNS.
    """
    
    def __init__(self):
        self.ipv4_unicast_conn: Optional[socket.socket] = None
        self.ipv6_unicast_conn: Optional[socket.socket] = None
        self.ipv4_multicast_conn: Optional[socket.socket] = None
        self.ipv6_multicast_conn: Optional[socket.socket] = None
        self.closed_event = asyncio.Event()
        self.close_lock = asyncio.Lock()
        self.closed = False
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def close(self) -> None:
        """Close is used to cleanup the client."""
        async with self.close_lock:
            if self.closed:
                return
            self.closed = True
            
            self.closed_event.set()
            
            # Close all connections
            for conn in [self.ipv4_unicast_conn, self.ipv6_unicast_conn,
                        self.ipv4_multicast_conn, self.ipv6_multicast_conn]:
                if conn is not None:
                    try:
                        conn.close()
                    except Exception:
                        pass
            
            self.executor.shutdown(wait=False)
    
    async def set_interface(self, interface: Optional[str], loopback: bool) -> None:
        """setInterface is used to set the query interface, uses system
        default if not provided.
        """
        # TODO: Implement interface-specific multicast group joining
        # This is a placeholder implementation
        pass
    
    async def query(self, params: QueryParam) -> None:
        """query is used to perform a lookup and stream results."""
        # Create the query message
        service_name = f"{params.service}.{params.domain}"
        query_msg = _create_query_message(service_name, params.type)
        
        # Send the query
        await self.send_query(query_msg)
        
        # Start listening for responses
        msg_queue = asyncio.Queue(maxsize=32)
        
        # Start receiver tasks
        recv_tasks = [
            asyncio.create_task(self.recv(self.ipv4_unicast_conn, msg_queue)),
            asyncio.create_task(self.recv(self.ipv6_unicast_conn, msg_queue)),
            asyncio.create_task(self.recv(self.ipv4_multicast_conn, msg_queue)),
            asyncio.create_task(self.recv(self.ipv6_multicast_conn, msg_queue)),
        ]
        
        in_progress = {}
        start_time = time.time()
        
        try:
            while time.time() - start_time < params.timeout:
                try:
                    # Wait for message with remaining timeout
                    remaining_timeout = params.timeout - (time.time() - start_time)
                    if remaining_timeout <= 0:
                        break
                    
                    msg = await asyncio.wait_for(msg_queue.get(), timeout=remaining_timeout)
                    entry = _message_to_entry(msg, in_progress)
                    
                    if entry is not None and entry.complete() and not entry.sent:
                        entry.sent = True
                        if params.entries is not None:
                            await params.entries.put(entry)
                
                except asyncio.TimeoutError:
                    break
                except Exception as e:
                    logger.error(f"[mdns] error during query: {e}")
                    break
        finally:
            # Cancel all receiver tasks
            for task in recv_tasks:
                task.cancel()
            await asyncio.gather(*recv_tasks, return_exceptions=True)
    
    async def send_query(self, query_msg: Any) -> None:
        """sendQuery is used to send a query packet."""
        # TODO: Implement actual DNS message sending
        # This is a placeholder implementation
        pass
    
    async def recv(self, conn: Optional[socket.socket], msg_queue: asyncio.Queue) -> None:
        """recv is used to receive until we get a shutdown."""
        if conn is None:
            return
        
        try:
            while not self.closed:
                try:
                    # Use executor to run blocking socket operations
                    data = await asyncio.get_event_loop().run_in_executor(
                        self.executor, self._recv_data, conn
                    )
                    if data:
                        # Parse DNS message
                        msg = _parse_dns_message(data)
                        if msg is not None:
                            await msg_queue.put(msg)
                except Exception as e:
                    if not self.closed:
                        logger.error(f"[mdns] recv error: {e}")
                    break
        except asyncio.CancelledError:
            pass
    
    def _recv_data(self, conn: socket.socket) -> Optional[bytes]:
        """Blocking receive operation."""
        try:
            conn.settimeout(1.0)  # 1 second timeout
            data, addr = conn.recvfrom(65536)
            return data
        except socket.timeout:
            return None
        except Exception:
            return None


async def _new_client() -> _Client:
    """newClient creates a new mdns Client that can be used to query for records."""
    client = _Client()
    
    try:
        # Create IPv4 unicast listener
        try:
            client.ipv4_unicast_conn = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            client.ipv4_unicast_conn.bind(("0.0.0.0", 0))
        except Exception as e:
            logger.error(f"[mdns] failed to bind to IPv4 unicast port: {e}")
            client.ipv4_unicast_conn = None
        
        # Create IPv6 unicast listener
        try:
            client.ipv6_unicast_conn = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
            client.ipv6_unicast_conn.bind(("", 0))
        except Exception as e:
            logger.error(f"[mdns] failed to bind to IPv6 unicast port: {e}")
            client.ipv6_unicast_conn = None
        
        if client.ipv4_unicast_conn is None and client.ipv6_unicast_conn is None:
            raise Exception("failed to bind to any unicast udp port")
        
        # Create IPv4 multicast listener
        try:
            client.ipv4_multicast_conn = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            client.ipv4_multicast_conn.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            client.ipv4_multicast_conn.bind(MDNS_WILDCARD_ADDR_IPV4)
            
            # Join multicast group
            mreq = struct.pack("4s4s", socket.inet_aton(MDNS_GROUP_IPV4), socket.inet_aton("0.0.0.0"))
            client.ipv4_multicast_conn.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            client.ipv4_multicast_conn.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        except Exception as e:
            logger.error(f"[mdns] failed to bind to IPv4 multicast port: {e}")
            client.ipv4_multicast_conn = None
        
        # Create IPv6 multicast listener
        try:
            client.ipv6_multicast_conn = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
            client.ipv6_multicast_conn.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            client.ipv6_multicast_conn.bind(MDNS_WILDCARD_ADDR_IPV6)
            
            # Join multicast group
            mreq = socket.inet_pton(socket.AF_INET6, MDNS_GROUP_IPV6) + struct.pack("@I", 0)
            client.ipv6_multicast_conn.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_JOIN_GROUP, mreq)
            client.ipv6_multicast_conn.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_LOOP, 1)
        except Exception as e:
            logger.error(f"[mdns] failed to bind to IPv6 multicast port: {e}")
            client.ipv6_multicast_conn = None
        
        if client.ipv4_multicast_conn is None and client.ipv6_multicast_conn is None:
            raise Exception("failed to bind to any multicast udp port")
        
        return client
    
    except Exception:
        await client.close()
        raise


def _ensure_name(in_progress: Dict[str, ServiceEntry], name: str, typ: int) -> ServiceEntry:
    """ensureName is used to ensure the named node is in progress."""
    if name not in in_progress:
        in_progress[name] = ServiceEntry(name=name, type=typ)
    return in_progress[name]


def _alias(in_progress: Dict[str, ServiceEntry], src: str, dst: str, typ: int) -> None:
    """alias is used to setup an alias between two entries."""
    if src in in_progress:
        in_progress[dst] = in_progress[src]


def _message_to_entry(msg: Any, in_progress: Dict[str, ServiceEntry]) -> Optional[ServiceEntry]:
    """messageToEntry converts a DNS message to a ServiceEntry."""
    # TODO: Implement actual DNS message parsing
    # This is a placeholder implementation
    return None


def _create_query_message(name: str, qtype: int) -> Any:
    """Create a DNS query message."""
    # TODO: Implement actual DNS message creation
    # This is a placeholder implementation
    return None


def _parse_dns_message(data: bytes) -> Any:
    """Parse DNS message from bytes."""
    # TODO: Implement actual DNS message parsing
    # This is a placeholder implementation
    return None