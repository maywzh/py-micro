import asyncio
import socket
import struct
import threading
import time
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor
import ipaddress
import random

import dns.message
import dns.query
import dns.rdatatype
import dns.rdataclass
import dns.name
import dns.rcode
import dns.opcode

from ...logger import logger
from .zone import Zone

# mDNS constants
MDNS_GROUP_IPV4 = "224.0.0.251"
MDNS_GROUP_IPV6 = "ff02::fb"
MDNS_PORT = 5353

# Wildcard addresses for binding
MDNS_WILDCARD_ADDR_IPV4 = ("224.0.0.0", MDNS_PORT)
MDNS_WILDCARD_ADDR_IPV6 = ("ff02::", MDNS_PORT)

# Multicast addresses
IPV4_ADDR = (MDNS_GROUP_IPV4, MDNS_PORT)
IPV6_ADDR = (MDNS_GROUP_IPV6, MDNS_PORT)

# Global port override
_custom_port = MDNS_PORT


# Type alias for GetMachineIP function
GetMachineIP = Callable[[], str]


@dataclass
class Config:
    """Config is used to configure the mDNS server."""
    zone: Zone
    iface: Optional[str] = None  # Network interface name
    get_machine_ip: Optional[GetMachineIP] = None
    port: int = 0  # If not 0, replace port 5353 with this port
    localhost_checking: bool = False  # Send responses to 0.0.0.0 if target IP is this host


class Server:
    """Server is an mDNS server used to listen for mDNS queries and respond if we
    have a matching local record.
    """
    
    def __init__(self, config: Config):
        self.config = config
        self.ipv4_list: Optional[socket.socket] = None
        self.ipv6_list: Optional[socket.socket] = None
        self.shutdown_event = asyncio.Event()
        self.outbound_ip: Optional[str] = None
        self.shutdown_lock = asyncio.Lock()
        self.shutdown = False
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.recv_tasks: List[asyncio.Task] = []
    
    @classmethod
    async def new_server(cls, config: Config) -> 'Server':
        """NewServer is used to create a new mDNS server from a config."""
        set_custom_port(config.port)
        
        server = cls(config)
        
        # Create the listeners
        # Create wildcard connections (because :5353 can be already taken by other apps)
        try:
            server.ipv4_list = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            server.ipv4_list.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.ipv4_list.bind(MDNS_WILDCARD_ADDR_IPV4)
        except Exception as e:
            logger.error(f"[mdns] failed to bind to IPv4: {e}")
            server.ipv4_list = None
        
        try:
            server.ipv6_list = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
            server.ipv6_list.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.ipv6_list.bind(MDNS_WILDCARD_ADDR_IPV6)
        except Exception as e:
            logger.error(f"[mdns] failed to bind to IPv6: {e}")
            server.ipv6_list = None
        
        if server.ipv4_list is None and server.ipv6_list is None:
            raise Exception("[ERR] mdns: Failed to bind to any udp port!")
        
        # Join multicast groups to receive announcements
        if server.ipv4_list is not None:
            try:
                # Set multicast loopback
                server.ipv4_list.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
                
                # Join multicast group
                if config.iface is not None:
                    # TODO: Implement interface-specific joining
                    mreq = struct.pack("4s4s", socket.inet_aton(MDNS_GROUP_IPV4), socket.inet_aton("0.0.0.0"))
                    server.ipv4_list.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
                else:
                    # Join on all interfaces
                    mreq = struct.pack("4s4s", socket.inet_aton(MDNS_GROUP_IPV4), socket.inet_aton("0.0.0.0"))
                    server.ipv4_list.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            except Exception as e:
                logger.error(f"[mdns] failed to join IPv4 multicast group: {e}")
        
        if server.ipv6_list is not None:
            try:
                # Set multicast loopback
                server.ipv6_list.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_LOOP, 1)
                
                # Join multicast group
                if config.iface is not None:
                    # TODO: Implement interface-specific joining
                    mreq = socket.inet_pton(socket.AF_INET6, MDNS_GROUP_IPV6) + struct.pack("@I", 0)
                    server.ipv6_list.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_JOIN_GROUP, mreq)
                else:
                    # Join on all interfaces
                    mreq = socket.inet_pton(socket.AF_INET6, MDNS_GROUP_IPV6) + struct.pack("@I", 0)
                    server.ipv6_list.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_JOIN_GROUP, mreq)
            except Exception as e:
                logger.error(f"[mdns] failed to join IPv6 multicast group: {e}")
        
        # Get outbound IP
        ip_func = config.get_machine_ip if config.get_machine_ip is not None else get_outbound_ip
        server.outbound_ip = ip_func()
        
        # Start receiver tasks
        if server.ipv4_list is not None:
            task = asyncio.create_task(server.recv(server.ipv4_list))
            server.recv_tasks.append(task)
        
        if server.ipv6_list is not None:
            task = asyncio.create_task(server.recv(server.ipv6_list))
            server.recv_tasks.append(task)
        
        return server
    
    async def shutdown(self) -> None:
        """Shutdown is used to shutdown the mDNS server."""
        async with self.shutdown_lock:
            if self.shutdown:
                return
            
            self.shutdown = True
            self.shutdown_event.set()
            
            # Unregister services
            await self.unregister()
            
            # Close connections
            if self.ipv4_list is not None:
                self.ipv4_list.close()
            if self.ipv6_list is not None:
                self.ipv6_list.close()
            
            # Cancel and wait for receiver tasks
            for task in self.recv_tasks:
                task.cancel()
            
            if self.recv_tasks:
                await asyncio.gather(*self.recv_tasks, return_exceptions=True)
            
            self.executor.shutdown(wait=False)
    
    async def recv(self, conn: socket.socket) -> None:
        """recv is a long running routine to receive packets from an interface."""
        if conn is None:
            return
        
        buf_size = 65536
        
        try:
            while True:
                async with self.shutdown_lock:
                    if self.shutdown:
                        return
                
                try:
                    # Use executor to run blocking socket operations
                    data, addr = await asyncio.get_event_loop().run_in_executor(
                        self.executor, self._recv_from, conn, buf_size
                    )
                    
                    if data is not None:
                        await self.parse_packet(data, addr)
                
                except Exception as e:
                    if not self.shutdown:
                        logger.error(f"[mdns] recv error: {e}")
                    break
        except asyncio.CancelledError:
            pass
    
    def _recv_from(self, conn: socket.socket, buf_size: int) -> tuple[Optional[bytes], Optional[tuple]]:
        """Blocking receive operation."""
        try:
            conn.settimeout(1.0)  # 1 second timeout
            data, addr = conn.recvfrom(buf_size)
            return data, addr
        except socket.timeout:
            return None, None
        except Exception:
            return None, None
    
    async def parse_packet(self, packet: bytes, from_addr: tuple) -> None:
        """parsePacket is used to parse an incoming packet."""
        try:
            # TODO: Implement actual DNS message parsing
            # This is a placeholder implementation
            if hasattr(dns, 'message') and hasattr(dns.message, 'from_wire'):
                msg = dns.message.from_wire(packet)
                # TODO: Handle truncated bit as mentioned in Go version
                msg.flags &= ~dns.flags.TC  # Clear truncated bit
                await self.handle_query(msg, from_addr)
            else:
                # Placeholder parsing
                logger.debug(f"[mdns] received packet from {from_addr}, size: {len(packet)}")
        except Exception as e:
            logger.error(f"[ERR] mdns: Failed to unpack packet: {e}")
    
    async def handle_query(self, query: Any, from_addr: tuple) -> None:
        """handleQuery is used to handle an incoming query."""
        try:
            # TODO: Implement actual query handling based on Go version
            # This is a placeholder implementation
            
            # Check opcode (must be 0 for standard query)
            if hasattr(query, 'opcode') and query.opcode() != dns.opcode.QUERY:
                logger.debug(f"[mdns] received query with non-zero Opcode {query.opcode()}: ignoring")
                return
            
            # Check rcode (must be 0)
            if hasattr(query, 'rcode') and query.rcode() != dns.rcode.NOERROR:
                logger.debug(f"[mdns] received query with non-zero Rcode {query.rcode()}: ignoring")
                return
            
            # Check truncated bit
            if hasattr(query, 'flags') and (query.flags & dns.flags.TC):
                logger.error(f"[ERR] mdns: support for DNS requests with high truncated bit not implemented")
                return
            
            unicast_answer = []
            multicast_answer = []
            
            # Handle each question
            if hasattr(query, 'question'):
                for q in query.question:
                    mrecs, urecs = await self.handle_question(q)
                    multicast_answer.extend(mrecs)
                    unicast_answer.extend(urecs)
            
            # Send responses if we have any
            if multicast_answer or unicast_answer:
                await self.send_response(multicast_answer, unicast_answer, from_addr)
        
        except Exception as e:
            logger.error(f"[ERR] mdns: Failed to handle query: {e}")
    
    async def handle_question(self, question: Any) -> tuple[List[Any], List[Any]]:
        """handleQuestion is used to handle an incoming question."""
        # TODO: Implement actual question handling based on zone records
        # This is a placeholder implementation
        multicast_recs = []
        unicast_recs = []
        
        # Query the zone for matching records
        if hasattr(self.config.zone, 'records'):
            # This would need to be implemented based on the Zone interface
            pass
        
        return multicast_recs, unicast_recs
    
    async def probe(self) -> None:
        """probe is used to probe for conflicts before announcing."""
        # TODO: Implement probing logic based on Go version
        # This is a placeholder implementation
        pass
    
    async def send_multicast(self, msg: Any) -> None:
        """SendMulticast is used to send a multicast response packet."""
        try:
            # TODO: Implement actual multicast sending
            # This is a placeholder implementation
            if hasattr(msg, 'to_wire'):
                data = msg.to_wire()
                
                # Send to IPv4 multicast
                if self.ipv4_list is not None:
                    try:
                        self.ipv4_list.sendto(data, IPV4_ADDR)
                    except Exception as e:
                        logger.error(f"[mdns] failed to send IPv4 multicast: {e}")
                
                # Send to IPv6 multicast
                if self.ipv6_list is not None:
                    try:
                        self.ipv6_list.sendto(data, IPV6_ADDR)
                    except Exception as e:
                        logger.error(f"[mdns] failed to send IPv6 multicast: {e}")
        except Exception as e:
            logger.error(f"[mdns] failed to send multicast: {e}")
    
    async def send_response(self, multicast_recs: List[Any], unicast_recs: List[Any], from_addr: tuple) -> None:
        """sendResponse is used to send a response packet."""
        try:
            # TODO: Implement actual response sending based on Go version
            # This is a placeholder implementation
            
            # Create response message
            # This would need proper DNS message construction
            
            # Send multicast response if we have multicast records
            if multicast_recs:
                # TODO: Create and send multicast response
                pass
            
            # Send unicast response if we have unicast records
            if unicast_recs:
                # TODO: Create and send unicast response to from_addr
                pass
        
        except Exception as e:
            logger.error(f"[mdns] failed to send response: {e}")
    
    async def unregister(self) -> None:
        """unregister is used to unregister the mDNS server."""
        try:
            # TODO: Implement service unregistration
            # This is a placeholder implementation
            pass
        except Exception as e:
            logger.error(f"[mdns] failed to unregister: {e}")


def set_custom_port(port: int) -> None:
    """setCustomPort is used to set a custom port for mDNS."""
    global _custom_port
    if port != 0:
        _custom_port = port
        # Update global addresses
        global MDNS_WILDCARD_ADDR_IPV4, MDNS_WILDCARD_ADDR_IPV6
        global IPV4_ADDR, IPV6_ADDR
        MDNS_WILDCARD_ADDR_IPV4 = ("224.0.0.0", port)
        MDNS_WILDCARD_ADDR_IPV6 = ("ff02::", port)
        IPV4_ADDR = (MDNS_GROUP_IPV4, port)
        IPV6_ADDR = (MDNS_GROUP_IPV6, port)


def get_outbound_ip() -> str:
    """getOutboundIP returns the local outbound IP address."""
    try:
        # Create a socket and connect to a remote address to determine local IP
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            # Connect to Google's DNS server (doesn't actually send data)
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"