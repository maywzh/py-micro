"""MDNS registry implementation for py-micro.

This module provides a multicast DNS-based service registry implementation
that corresponds to the go-micro mdns_registry.go functionality.
"""

import asyncio
import json
import zlib
import binascii
import threading
import time
import uuid
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor

from ...logger import Logger, get_default_logger
from ..registry import Registry, Service, Node, Endpoint, Errors
from ..watcher import Watcher, Result
from ..options import (
    Options, RegisterOptions, DeregisterOptions, GetOptions, 
    ListOptions, WatchOptions
)

# Default MDNS domain
MDNS_DOMAIN = "micro"


@dataclass
class MDNSTxt:
    """MDNS TXT record data structure."""
    metadata: Dict[str, str] = field(default_factory=dict)
    service: str = ""
    version: str = ""
    endpoints: List[Endpoint] = field(default_factory=list)


@dataclass
class MDNSEntry:
    """MDNS service entry."""
    node: Any = None  # mdns.Server equivalent
    id: str = ""


@dataclass
class MDNSServiceEntry:
    """MDNS service entry from discovery."""
    name: str = ""
    service: str = ""
    domain: str = ""
    addr_v4: Optional[str] = None
    addr_v6: Optional[str] = None
    port: int = 0
    info_fields: List[str] = field(default_factory=list)
    ttl: int = 0

    @property
    def addr(self) -> str:
        """Get the address string."""
        if self.addr_v4:
            return f"{self.addr_v4}:{self.port}"
        elif self.addr_v6:
            return f"[{self.addr_v6}]:{self.port}"
        return ""


class MDNSServer:
    """Mock MDNS server for Python implementation."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.running = False
        
    def shutdown(self):
        """Shutdown the MDNS server."""
        self.running = False


class MDNSClient:
    """Mock MDNS client for Python implementation."""
    
    @staticmethod
    def query(params: Dict[str, Any]) -> List[MDNSServiceEntry]:
        """Query MDNS services."""
        # In a real implementation, this would perform actual MDNS queries
        # For now, return empty list as this is a mock implementation
        return []
    
    @staticmethod
    def listen(entries_channel, exit_channel):
        """Listen for MDNS service announcements."""
        # In a real implementation, this would listen for MDNS announcements
        # For now, this is a mock implementation
        pass


def encode_txt(txt: MDNSTxt) -> List[str]:
    """Encode MDNS TXT record data."""
    try:
        # Convert to JSON
        data = {
            "metadata": txt.metadata,
            "service": txt.service,
            "version": txt.version,
            "endpoints": [{
                "name": ep.name,
                "request": ep.request.__dict__ if ep.request else None,
                "response": ep.response.__dict__ if ep.response else None,
                "metadata": ep.metadata
            } for ep in txt.endpoints]
        }
        
        json_data = json.dumps(data).encode('utf-8')
        
        # Compress with zlib
        compressed = zlib.compress(json_data)
        
        # Encode as hex
        encoded = binascii.hexlify(compressed).decode('ascii')
        
        # Split into 255-byte chunks if needed
        if len(encoded) <= 255:
            return [encoded]
        
        chunks = []
        while len(encoded) > 255:
            chunks.append(encoded[:255])
            encoded = encoded[255:]
        
        if encoded:
            chunks.append(encoded)
            
        return chunks
        
    except Exception as e:
        raise Exception(f"Failed to encode TXT record: {e}")


def decode_txt(record: List[str]) -> MDNSTxt:
    """Decode MDNS TXT record data."""
    try:
        # Join all chunks
        encoded = ''.join(record)
        
        # Decode from hex
        compressed = binascii.unhexlify(encoded)
        
        # Decompress
        json_data = zlib.decompress(compressed)
        
        # Parse JSON
        data = json.loads(json_data.decode('utf-8'))
        
        # Convert endpoints back
        endpoints = []
        for ep_data in data.get('endpoints', []):
            endpoint = Endpoint(
                name=ep_data.get('name', ''),
                metadata=ep_data.get('metadata', {})
            )
            endpoints.append(endpoint)
        
        return MDNSTxt(
            metadata=data.get('metadata', {}),
            service=data.get('service', ''),
            version=data.get('version', ''),
            endpoints=endpoints
        )
        
    except Exception as e:
        raise Exception(f"Failed to decode TXT record: {e}")


class MDNSWatcher(Watcher):
    """MDNS watcher implementation."""
    
    def __init__(self, registry: 'MDNSRegistry', options: WatchOptions):
        self.registry = registry
        self.options = options
        self.id = str(uuid.uuid4())
        self.channel = asyncio.Queue(maxsize=32)
        self.exit_event = asyncio.Event()
        self.domain = registry.domain
        
    async def next(self) -> Result:
        """Get the next service change event."""
        while True:
            try:
                # Wait for either a service entry or exit signal
                entry_task = asyncio.create_task(self.channel.get())
                exit_task = asyncio.create_task(self.exit_event.wait())
                
                done, pending = await asyncio.wait(
                    [entry_task, exit_task],
                    return_when=asyncio.FIRST_COMPLETED
                )
                
                # Cancel pending tasks
                for task in pending:
                    task.cancel()
                
                if exit_task in done:
                    raise Errors.ErrWatcherStopped
                
                if entry_task in done:
                    entry = entry_task.result()
                    
                    # Decode TXT record
                    try:
                        txt = decode_txt(entry.info_fields)
                    except Exception:
                        continue
                    
                    if not txt.service or not txt.version:
                        continue
                    
                    # Filter by service if specified
                    if self.options.service and txt.service != self.options.service:
                        continue
                    
                    # Determine action
                    action = "delete" if entry.ttl == 0 else "create"
                    
                    # Create service
                    service = Service(
                        name=txt.service,
                        version=txt.version,
                        endpoints=txt.endpoints
                    )
                    
                    # Check domain suffix
                    suffix = f".{service.name}.{self.domain}."
                    if not entry.name.endswith(suffix):
                        continue
                    
                    # Create node
                    node_id = entry.name[:-len(suffix)]
                    service.nodes = [Node(
                        id=node_id,
                        address=entry.addr,
                        metadata=txt.metadata
                    )]
                    
                    return Result(
                        action=action,
                        service=service
                    )
                    
            except asyncio.CancelledError:
                raise Errors.ErrWatcherStopped
    
    def stop(self):
        """Stop the watcher."""
        self.exit_event.set()
        
        # Remove from registry
        with self.registry.lock:
            if self.id in self.registry.watchers:
                del self.registry.watchers[self.id]


class MDNSRegistry(Registry):
    """MDNS registry implementation."""
    
    def __init__(self, options: Optional[Options] = None):
        self.options = options or Options()
        self.domain = MDNS_DOMAIN
        
        # Check for custom domain in context
        if hasattr(self.options, 'context') and self.options.context:
            custom_domain = self.options.context.get('mdns.domain')
            if custom_domain:
                self.domain = custom_domain
        
        self.services: Dict[str, List[MDNSEntry]] = {}
        self.watchers: Dict[str, MDNSWatcher] = {}
        self.listener: Optional[asyncio.Queue] = None
        self.lock = threading.RLock()
        self.logger = self.options.logger or get_default_logger()
        
    def init(self, *options) -> None:
        """Initialize the registry with options."""
        for opt in options:
            opt(self.options)
    
    async def options(self) -> Dict[str, Any]:
        """Returns the registry options."""
        return {
            'domain': self.options.domain,
            'service': self.options.service,
            'timeout': self.options.timeout,
            'interval': self.options.interval,
            'context': self.options.context,
            'logger': self.options.logger
        }
    
    def get_options(self) -> Options:
        """Get registry options."""
        return self.options
    
    def register(self, service: Service, *options) -> None:
        """Register a service."""
        with self.lock:
            entries = self.services.get(service.name, [])
            
            # First entry, create wildcard for list queries
            if not entries:
                wildcard_server = MDNSServer({
                    'service': service.name,
                    'type': '_services',
                    'domain': f"{self.domain}.",
                    'port': 9999
                })
                entries.append(MDNSEntry(node=wildcard_server, id="*"))
            
            for node in service.nodes:
                # Check if already registered
                existing_entry = None
                for entry in entries:
                    if entry.id == node.id:
                        existing_entry = entry
                        break
                
                if existing_entry:
                    continue
                
                # Create TXT record
                txt = MDNSTxt(
                    service=service.name,
                    version=service.version,
                    endpoints=service.endpoints,
                    metadata=node.metadata
                )
                
                try:
                    txt_records = encode_txt(txt)
                except Exception as e:
                    self.logger.error(f"Failed to encode TXT record: {e}")
                    continue
                
                # Parse address
                try:
                    if ':' in node.address:
                        host, port_str = node.address.rsplit(':', 1)
                        port = int(port_str)
                    else:
                        host = node.address
                        port = 80
                except Exception as e:
                    self.logger.error(f"Failed to parse address {node.address}: {e}")
                    continue
                
                # Create MDNS server
                server = MDNSServer({
                    'instance': node.id,
                    'service': service.name,
                    'domain': f"{self.domain}.",
                    'host': host,
                    'port': port,
                    'txt': txt_records
                })
                
                entry = MDNSEntry(node=server, id=node.id)
                entries.append(entry)
            
            self.services[service.name] = entries
    
    def deregister(self, service: Service, *options) -> None:
        """Deregister a service."""
        with self.lock:
            entries = self.services.get(service.name, [])
            new_entries = []
            
            for entry in entries:
                should_remove = False
                
                for node in service.nodes:
                    if node.id == entry.id:
                        entry.node.shutdown()
                        should_remove = True
                        break
                
                if not should_remove:
                    new_entries.append(entry)
            
            # Remove wildcard if this was the last service
            if len(new_entries) == 1 and new_entries[0].id == "*":
                new_entries[0].node.shutdown()
                del self.services[service.name]
            else:
                self.services[service.name] = new_entries
    
    def get_service(self, name: str, *options) -> Tuple[List[Service], Optional[Exception]]:
        """Get services by name."""
        service_map = {}
        
        try:
            # In a real implementation, this would query MDNS
            # For now, return empty list as this is a mock
            entries = MDNSClient.query({
                'service': name,
                'domain': self.domain,
                'timeout': self.options.timeout or 1.0
            })
            
            for entry in entries:
                if entry.ttl == 0:
                    continue
                
                try:
                    txt = decode_txt(entry.info_fields)
                except Exception:
                    continue
                
                if txt.service != name:
                    continue
                
                service = service_map.get(txt.version)
                if not service:
                    service = Service(
                        name=txt.service,
                        version=txt.version,
                        endpoints=txt.endpoints
                    )
                    service_map[txt.version] = service
                
                # Add node
                node_id = entry.name.replace(f".{name}.{self.domain}.", "")
                service.nodes.append(Node(
                    id=node_id,
                    address=entry.addr,
                    metadata=txt.metadata
                ))
            
            services = list(service_map.values())
            return services, None
            
        except Exception as e:
            return [], e
    
    def list_services(self, *options) -> Tuple[List[Service], Optional[Exception]]:
        """List all services."""
        try:
            # In a real implementation, this would query MDNS for _services
            # For now, return empty list as this is a mock
            entries = MDNSClient.query({
                'service': '_services',
                'domain': self.domain,
                'timeout': self.options.timeout or 1.0
            })
            
            service_names = set()
            for entry in entries:
                if entry.ttl == 0:
                    continue
                
                # Extract service name from entry name
                suffix = f".{self.domain}."
                if entry.name.endswith(suffix):
                    name = entry.name[:-len(suffix)]
                    if name not in service_names:
                        service_names.add(name)
            
            services = [Service(name=name) for name in service_names]
            return services, None
            
        except Exception as e:
            return [], e
    
    def watch(self, *options) -> Tuple[Watcher, Optional[Exception]]:
        """Watch for service changes."""
        try:
            # Parse options
            watch_options = WatchOptions()
            for option in options:
                option(watch_options)
            
            watcher = MDNSWatcher(self, watch_options)
            
            with self.lock:
                self.watchers[watcher.id] = watcher
                
                # Start listener if not already running
                if not self.listener:
                    self._start_listener()
            
            return watcher, None
            
        except Exception as e:
            return None, e
    
    def _start_listener(self):
        """Start the MDNS listener."""
        def listener_thread():
            while True:
                with self.lock:
                    if not self.watchers:
                        self.listener = None
                        return
                
                # In a real implementation, this would listen for MDNS announcements
                # For now, this is a mock implementation
                time.sleep(1)
        
        thread = threading.Thread(target=listener_thread, daemon=True)
        thread.start()
    
    def string(self) -> str:
        """Get registry name."""
        return "mdns"


def new_mdns_registry(*options) -> MDNSRegistry:
    """Create a new MDNS registry."""
    opts = Options()
    for option in options:
        option(opts)
    return MDNSRegistry(opts)


# Go-style naming aliases
NewMDNSRegistry = new_mdns_registry