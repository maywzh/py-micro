# Package mdns is a multicast dns registry
# This file corresponds to go-micro/registry/mdns_registry.go

import asyncio
import json
import zlib
import uuid
import threading
from typing import List, Dict, Optional, Any
from dataclasses import dataclass

import zeroconf

from .types import (
    Registry, Service, Node, Endpoint, Value,
    Options, RegisterOption, DeregisterOption, GetOption, ListOption, WatchOption,
    Watcher, Result, EventType
)
from ..logger import debug, error

# Use a .micro domain rather than .local
MDNS_DOMAIN = "micro"

@dataclass
class MDNSTxt:
    """MDNS TXT record data"""
    metadata: Dict[str, str]
    service: str
    version: str
    endpoints: List[Endpoint]

@dataclass
class MDNSEntry:
    """MDNS service entry"""
    node: Any  # mdns.Server equivalent
    id: str

class MDNSWatcher(Watcher):
    """MDNS implementation of Watcher interface"""
    
    def __init__(self, registry: 'MDNSRegistry', opts: WatchOption):
        self.registry = registry
        self.opts = opts
        self.result_queue: asyncio.Queue = asyncio.Queue()
        self.stop_event = asyncio.Event()
        self.id = str(uuid.uuid4())
        self.domain = MDNS_DOMAIN
        
        # Register this watcher
        self.registry.watchers[self.id] = self
    
    async def next(self) -> Optional[Result]:
        """Get next result"""
        try:
            while not self.stop_event.is_set():
                try:
                    result = await asyncio.wait_for(
                        self.result_queue.get(),
                        timeout=60.0
                    )
                    return result
                except asyncio.TimeoutError:
                    continue
            return None
        except Exception as e:
            error(f"Error getting next result: {e}")
            return None
    
    async def stop(self):
        """Stop watching"""
        debug(f"Stopping MDNS watcher {self.id}")
        self.stop_event.set()
        
        # Unregister this watcher
        if self.id in self.registry.watchers:
            del self.registry.watchers[self.id]

class MDNSRegistry(Registry):
    """MDNS implementation of Registry interface"""
    
    def __init__(self, opts: Options):
        self.opts = opts
        self.services: Dict[str, List[MDNSEntry]] = {}
        self.watchers: Dict[str, MDNSWatcher] = {}
        self.domain = MDNS_DOMAIN
        self.listener = None  # Channel for service entries
        self.lock = threading.RLock()
        
        # Set domain from context if available
        if hasattr(opts, 'context') and opts.context:
            domain = opts.context.get('mdns.domain')
            if domain:
                self.domain = domain
    
    def _encode(self, txt: MDNSTxt) -> List[str]:
        """Encode MDNS TXT record"""
        try:
            # Convert to dict for JSON serialization
            data = {
                'Metadata': txt.metadata,
                'Service': txt.service,
                'Version': txt.version,
                'Endpoints': [{
                    'name': ep.name,
                    'request': ep.request.__dict__ if ep.request else None,
                    'response': ep.response.__dict__ if ep.response else None,
                    'metadata': ep.metadata
                } for ep in txt.endpoints]
            }
            
            # JSON encode
            json_data = json.dumps(data).encode('utf-8')
            
            # Compress with zlib
            compressed = zlib.compress(json_data)
            
            # Hex encode
            encoded = compressed.hex()
            
            # Individual txt limit is 255 characters
            if len(encoded) <= 255:
                return [encoded]
            
            # Split encoded string into chunks
            record = []
            while len(encoded) > 255:
                record.append(encoded[:255])
                encoded = encoded[255:]
            
            record.append(encoded)
            return record
            
        except Exception as e:
            error(f"Error encoding MDNS TXT: {e}")
            return []
    
    def _decode(self, record: List[str]) -> Optional[MDNSTxt]:
        """Decode MDNS TXT record"""
        try:
            # Join all chunks
            encoded = ''.join(record)
            
            # Hex decode
            compressed = bytes.fromhex(encoded)
            
            # Decompress with zlib
            json_data = zlib.decompress(compressed)
            
            # JSON decode
            data = json.loads(json_data.decode('utf-8'))
            
            # Convert endpoints
            endpoints = []
            for ep_data in data.get('Endpoints', []):
                request = Value(**ep_data['request']) if ep_data.get('request') else None
                response = Value(**ep_data['response']) if ep_data.get('response') else None
                endpoints.append(Endpoint(
                    name=ep_data['name'],
                    request=request,
                    response=response,
                    metadata=ep_data.get('metadata', {})
                ))
            
            return MDNSTxt(
                metadata=data.get('Metadata', {}),
                service=data.get('Service', ''),
                version=data.get('Version', ''),
                endpoints=endpoints
            )
            
        except Exception as e:
            error(f"Error decoding MDNS TXT: {e}")
            return None
    
    async def init(self, *opts: Options) -> None:
        """Initialize registry"""
        for opt in opts:
            if opt:
                self.opts = opt
    
    def options(self) -> Options:
        """Get registry options"""
        return self.opts
    
    async def register(self, service: Service, *opts: RegisterOption) -> None:
        """Register service"""
        with self.lock:
            logger = self.opts.logger if hasattr(self.opts, 'logger') else None
            entries = self.services.get(service.name, [])
            
            # First entry, create wildcard used for list queries
            if not entries:
                # Create wildcard service entry
                try:
                    # In a real implementation, this would create an MDNS service
                    # with name="*", service_type="_services", domain=self.domain
                    # For now, we'll create a placeholder
                    wildcard_entry = MDNSEntry(id="*", node=None)
                    entries.append(wildcard_entry)
                except Exception as e:
                    error(f"Error creating wildcard entry: {e}")
                    return
            
            gerr = None
            
            for node in service.nodes:
                seen = False
                entry = None
                
                # Check if node already registered
                for e in entries:
                    if node.id == e.id:
                        seen = True
                        entry = e
                        break
                
                # Already registered, continue
                if seen:
                    continue
                else:
                    entry = MDNSEntry(id="", node=None)
                
                # Create TXT record
                txt = MDNSTxt(
                    metadata=node.metadata,
                    service=service.name,
                    version=service.version,
                    endpoints=service.endpoints
                )
                
                txt_records = self._encode(txt)
                if not txt_records:
                    gerr = Exception("Failed to encode TXT record")
                    continue
                
                # Parse host and port
                try:
                    if ':' in node.address:
                        host, port_str = node.address.rsplit(':', 1)
                        port = int(port_str)
                    else:
                        host = node.address
                        port = 80
                except Exception as e:
                    gerr = e
                    continue
                
                if logger:
                    logger.debug(f"[mdns] registry create new service with ip: {host} for: {host}")
                
                # Create MDNS service
                try:
                    # In a real implementation, this would create an MDNS service
                    # using mdns.NewMDNSService and mdns.NewServer
                    # For now, we'll create a placeholder
                    entry.id = node.id
                    entry.node = f"mdns_server_{node.id}"  # Placeholder
                    entries.append(entry)
                except Exception as e:
                    gerr = e
                    continue
            
            # Save entries
            self.services[service.name] = entries
            
            if gerr:
                error(f"Error registering MDNS service: {gerr}")
            else:
                debug(f"Registered MDNS service: {service.name}")
                # Notify watchers
                await self._notify_watchers(service, EventType.Create)
    
    async def deregister(self, service: Service, *opts: DeregisterOption) -> None:
        """Deregister service"""
        with self.lock:
            new_entries = []
            
            # Loop existing entries, check if any match, shutdown those that do
            for entry in self.services.get(service.name, []):
                remove = False
                
                for node in service.nodes:
                    if node.id == entry.id:
                        # Shutdown the MDNS server
                        if entry.node:
                            # In a real implementation, this would call entry.node.Shutdown()
                            pass
                        remove = True
                        break
                
                # Keep entries that don't match
                if not remove:
                    new_entries.append(entry)
            
            # Update or remove service entries
            if new_entries:
                self.services[service.name] = new_entries
            else:
                if service.name in self.services:
                    del self.services[service.name]
            
            debug(f"Deregistered MDNS service: {service.name}")
            
            # Notify watchers
            await self._notify_watchers(service, EventType.Delete)
    
    async def get_service(self, name: str, *opts: GetOption) -> List[Service]:
        """Get service by name"""
        logger = self.opts.logger if hasattr(self.opts, 'logger') else None
        service_map = {}
        entries = asyncio.Queue(maxsize=10)
        done = asyncio.Event()
        
        # Set timeout from options
        timeout = self.opts.timeout if hasattr(self.opts, 'timeout') else 1.0
        
        async def process_entries():
            """Process MDNS service entries"""
            try:
                while not done.is_set():
                    try:
                        entry = await asyncio.wait_for(entries.get(), timeout=0.1)
                        
                        # Skip list records
                        if entry.get('service') == '_services':
                            continue
                        
                        if entry.get('domain') != self.domain:
                            continue
                        
                        if entry.get('ttl', 0) == 0:
                            continue
                        
                        # Decode TXT record
                        txt = self._decode(entry.get('info_fields', []))
                        if not txt:
                            continue
                        
                        if txt.service != name:
                            continue
                        
                        # Get or create service
                        service = service_map.get(txt.version)
                        if not service:
                            service = Service(
                                name=txt.service,
                                version=txt.version,
                                endpoints=txt.endpoints,
                                metadata={},
                                nodes=[]
                            )
                        
                        # Determine address
                        addr = ""
                        # Prefer IPv4 addresses
                        if entry.get('addr_v4'):
                            addr = f"{entry['addr_v4']}:{entry.get('port', 80)}"
                        elif entry.get('addr_v6'):
                            addr = f"[{entry['addr_v6']}]:{entry.get('port', 80)}"
                        else:
                            if logger:
                                logger.info(f"[mdns]: invalid endpoint received: {entry}")
                            continue
                        
                        # Extract node ID from name
                        node_id = entry.get('name', '').replace(f".{name}.{self.domain}.", "")
                        
                        # Add node to service
                        service.nodes.append(Node(
                            id=node_id,
                            address=addr,
                            metadata=txt.metadata
                        ))
                        
                        service_map[txt.version] = service
                        
                    except asyncio.TimeoutError:
                        continue
                    except Exception as e:
                        error(f"Error processing MDNS entry: {e}")
                        continue
            except Exception as e:
                error(f"Error in process_entries: {e}")
        
        # Start processing task
        process_task = asyncio.create_task(process_entries())
        
        try:
            # Execute MDNS query (placeholder implementation)
            # In a real implementation, this would use mdns.Query
            await asyncio.sleep(timeout)
            
            # Signal completion
            done.set()
            
            # Wait for processing to complete
            await asyncio.wait_for(process_task, timeout=1.0)
            
        except Exception as e:
            error(f"Error executing MDNS query: {e}")
            done.set()
        
        # Create list and return
        services = list(service_map.values())
        return services
    
    async def list_services(self, *opts: ListOption) -> List[Service]:
        """List all services"""
        services = []
        
        try:
            for service_name in self.services:
                service_list = await self.get_service(service_name)
                services.extend(service_list)
                
        except Exception as e:
            error(f"Error listing MDNS services: {e}")
        
        return services
    
    async def watch(self, *opts: WatchOption) -> Watcher:
        """Watch for service changes"""
        watch_opts = WatchOption() if not opts else opts[0]
        return MDNSWatcher(self, watch_opts)
    
    def string(self) -> str:
        """String representation"""
        return "mdns"
    
    def _decode_service_from_entry(self, entry: MDNSEntry) -> Optional[Service]:
        """Decode service from MDNS entry"""
        try:
            # This is a simplified implementation
            # In a real implementation, you would decode the TXT records
            # from the zeroconf ServiceInfo
            return Service(
                name="unknown",
                version="unknown",
                metadata={},
                endpoints=[],
                nodes=[Node(
                    id=entry.id,
                    address="unknown",
                    metadata={}
                )]
            )
            
        except Exception as e:
            error(f"Error decoding service from entry: {e}")
            return None
    
    async def _notify_watchers(self, service: Service, action: EventType):
        """Notify all watchers of service change"""
        result = Result(service=service, action=action)
        
        for watcher in self.watchers.values():
            try:
                await watcher.result_queue.put(result)
            except Exception as e:
                error(f"Error notifying watcher: {e}")

def new_mdns_registry(*opts) -> Registry:
    """Create new MDNS registry"""
    # Merge options with default timeout
    from .options import timeout
    merged_opts = [timeout(0.1)] + list(opts)  # 100ms timeout like Go version
    
    # Create options
    from .options import new_options
    options = new_options(*merged_opts)
    
    # Set the domain
    domain = MDNS_DOMAIN
    
    if hasattr(options, 'context') and options.context:
        d = options.context.get('mdns.domain')
        if d:
            domain = d
    
    registry = MDNSRegistry(options)
    registry.domain = domain
    
    return registry

# Alias for compatibility
NewMDNSRegistry = new_mdns_registry