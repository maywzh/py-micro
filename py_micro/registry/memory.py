"""
Memory registry implementation.

This file corresponds to the go-micro registry/memory.go implementation.
"""

import asyncio
import time
import uuid
import threading
from typing import Dict, List, Any, Optional, cast
from datetime import timedelta

# Import logger functions
from ..logger import debug, info, error

# Import without circular imports
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .types import Service, Registry
    from .options import Options, RegisterOptions, DeregisterOptions, GetOptions, ListOptions, WatchOptions
    from .watcher import Result, Watcher
    from .memory_watcher import MemoryWatcher
else:
    Service = object
    Registry = object
    Options = Dict[str, Any]
    RegisterOptions = Dict[str, Any]
    DeregisterOptions = Dict[str, Any]
    GetOptions = Dict[str, Any]
    ListOptions = Dict[str, Any]
    WatchOptions = Dict[str, Any]
    Result = object
    Watcher = object
    MemoryWatcher = object

# Import node and record types
from .options import record, node

# Constants
SEND_EVENT_TIME = 0.01  # 10ms in seconds
TTL_PRUNE_TIME = 1.0  # 1 second


class MemoryRegistry:
    """
    Memory registry implementation.
    
    This corresponds to memRegistry in go-micro.
    """
    
    def __init__(self, options: Optional['Options'] = None):
        """Initialize a memory registry with options."""
        from .options import new_options
        
        # Import MemoryWatcher here to avoid circular imports
        from .memory_watcher import MemoryWatcher
        from .options import get_service_records
        
        # Process options
        self.options = options if options is not None else new_options()
        
        # Get records from context
        records = get_service_records(self.options.context)
        if not records:
            records = {}
        
        # Initialize records and watchers
        self.records: Dict[str, Dict[str, record]] = records
        self.watchers: Dict[str, 'MemoryWatcher'] = {}
        self._lock = threading.RLock()
        
        # Start TTL pruning
        self._stop_event = asyncio.Event()
        asyncio.create_task(self._ttl_prune())
    
    async def _ttl_prune(self):
        """
        Periodically prune expired nodes.
        
        This corresponds to ttlPrune() in go-micro.
        """
        logger = self.options.logger
        
        while not self._stop_event.is_set():
            with self._lock:
                for name, service_versions in list(self.records.items()):
                    for version, rec in list(service_versions.items()):
                        for node_id, n in list(rec.nodes.items()):
                            if n.ttl != timedelta(seconds=0) and (time.time() - n.last_seen) > n.ttl.total_seconds():
                                if logger:
                                    logger.debug(f"Registry TTL expired for node {n.node.id} of service {name}")
                                del self.records[name][version].nodes[node_id]
                        
                        # Clean up empty versions
                        if not rec.nodes:
                            del self.records[name][version]
                    
                    # Clean up empty services
                    if not self.records[name]:
                        del self.records[name]
            
            # Wait for next prune cycle
            try:
                await asyncio.wait_for(self._stop_event.wait(), TTL_PRUNE_TIME)
            except asyncio.TimeoutError:
                pass
    
    async def _send_event(self, r: 'Result'):
        """
        Send event to all watchers.
        
        This corresponds to sendEvent() in go-micro.
        """
        # Copy watchers list to avoid modification during iteration
        with self._lock:
            watchers = list(self.watchers.values())
        
        for w in watchers:
            # Check if watcher is stopped
            if w.exit.is_set():
                with self._lock:
                    if w.id in self.watchers:
                        del self.watchers[w.id]
                continue
            
            # Try to send event with timeout
            try:
                # Put with short timeout
                try:
                    w.res.put_nowait(r)
                except asyncio.QueueFull:
                    # Skip this watcher if queue is full
                    pass
            except Exception:
                # Skip any errors
                pass
    
    async def init(self, **kwargs) -> None:
        """
        Initialize the registry with options.
        
        This corresponds to Init() in go-micro.
        """
        from .options import get_service_records
        
        # Apply options
        for key, value in kwargs.items():
            if hasattr(self.options, key):
                setattr(self.options, key, value)
        
        # Add services from options context
        with self._lock:
            records = get_service_records(self.options.context)
            for name, record_versions in records.items():
                # Add new service if it doesn't exist
                if name not in self.records:
                    self.records[name] = record_versions
                    continue
                
                # Add new versions of existing service
                for version, rec in record_versions.items():
                    if version not in self.records[name]:
                        self.records[name][version] = rec
    
    async def options(self) -> Dict[str, Any]:
        """
        Get registry options.
        
        This corresponds to Options() in go-micro.
        """
        return {
            'logger': self.options.logger,
            'context': self.options.context,
            'tls_config': self.options.tls_config,
            'addrs': self.options.addrs,
            'timeout': self.options.timeout,
            'secure': self.options.secure,
        }
    
    async def register(self, service: 'Service', **kwargs) -> None:
        """
        Register a service.
        
        This corresponds to Register() in go-micro.
        """
        from .options import RegisterOptions
        from .watcher import Result
        
        # Process register options
        reg_options = RegisterOptions()
        for k, v in kwargs.items():
            if hasattr(reg_options, k):
                setattr(reg_options, k, v)
        
        logger = self.options.logger
        
        # Convert service to record
        r = service_to_record(service, reg_options.ttl or timedelta())
        
        with self._lock:
            # Create service map if it doesn't exist
            if service.name not in self.records:
                self.records[service.name] = {}
            
            # Create new service version if it doesn't exist
            if service.version not in self.records[service.name]:
                self.records[service.name][service.version] = r
                if logger:
                    debug(f"Registry added new service: {service.name}, version: {service.version}")
                
                # Send event
                asyncio.create_task(self._send_event(Result(
                    service=service,
                    action="update"
                )))
                return
            
            # Check for new nodes
            added_nodes = False
            for n in service.nodes:
                if n.id not in self.records[service.name][service.version].nodes:
                    added_nodes = True
                    
                    # Copy metadata
                    metadata = {}
                    if hasattr(n, 'metadata') and n.metadata:
                        for k, v in n.metadata.items():
                            metadata[k] = v
                    
                    # Add node
                    self.records[service.name][service.version].nodes[n.id] = node(
                        node=n,
                        ttl=reg_options.ttl or timedelta(),
                        last_seen=time.time()
                    )
            
            if added_nodes:
                if logger:
                    logger.debug(f"Registry added new node to service: {service.name}, version: {service.version}")
                
                # Send event
                asyncio.create_task(self._send_event(Result(
                    service=service,
                    action="update"
                )))
                return
            
            # Refresh TTL and timestamp for existing nodes
            for n in service.nodes:
                if logger:
                    logger.debug(f"Updated registration for service: {service.name}, version: {service.version}")
                
                if n.id in self.records[service.name][service.version].nodes:
                    self.records[service.name][service.version].nodes[n.id].ttl = reg_options.ttl or timedelta()
                    self.records[service.name][service.version].nodes[n.id].last_seen = time.time()
    
    async def deregister(self, service: 'Service', **kwargs) -> None:
        """
        Deregister a service.
        
        This corresponds to Deregister() in go-micro.
        """
        from .watcher import Result
        
        logger = self.options.logger
        
        with self._lock:
            if service.name in self.records:
                if service.version in self.records[service.name]:
                    # Remove specified nodes
                    for n in service.nodes:
                        if n.id in self.records[service.name][service.version].nodes:
                            debug(f"Registry removed node from service: {service.name}, version: {service.version}")
                            del self.records[service.name][service.version].nodes[n.id]
                    
                    # Remove version if no nodes left
                    if not self.records[service.name][service.version].nodes:
                        del self.records[service.name][service.version]
                        debug(f"Registry removed service: {service.name}, version: {service.version}")
                
                # Remove service if no versions left
                if service.name in self.records and not self.records[service.name]:
                    del self.records[service.name]
                    debug(f"Registry removed service: {service.name}")
                
                # Send event
                asyncio.create_task(self._send_event(Result(
                    service=service,
                    action="delete"
                )))
    
    async def get_service(self, name: str, **kwargs) -> List['Service']:
        """
        Get services by name.
        
        This corresponds to GetService() in go-micro.
        """
        from .types import Errors
        
        with self._lock:
            # Check if service exists
            if name not in self.records:
                raise Errors.ErrNotFound
            
            # Convert records to services
            services = []
            for record in self.records[name].values():
                services.append(record_to_service(record))
            
            return services
    
    async def list_services(self, **kwargs) -> List['Service']:
        """
        List all services.
        
        This corresponds to ListServices() in go-micro.
        """
        with self._lock:
            # Convert all records to services
            services = []
            for service_versions in self.records.values():
                for record in service_versions.values():
                    services.append(record_to_service(record))
            
            return services
    
    async def watch(self, **kwargs) -> 'Watcher':
        """
        Watch for service changes.
        
        This corresponds to Watch() in go-micro.
        """
        from .options import WatchOptions
        from .memory_watcher import MemoryWatcher
        
        # Process watch options
        watch_options = WatchOptions()
        for k, v in kwargs.items():
            if hasattr(watch_options, k):
                setattr(watch_options, k, v)
        
        # Create watcher
        res_queue = asyncio.Queue(maxsize=100)  # Limit queue size
        exit_event = asyncio.Event()
        watcher_id = str(uuid.uuid4())
        
        w = MemoryWatcher(
            wo=watch_options,
            res=res_queue,
            exit_event=exit_event,
            id=watcher_id
        )
        
        # Register watcher
        with self._lock:
            self.watchers[watcher_id] = w
        
        return w
    
    def string(self) -> str:
        """
        Return the name of the registry.
        
        This corresponds to String() in go-micro.
        """
        return "memory"
    
    async def close(self) -> None:
        """Clean up resources when registry is no longer needed."""
        # Signal TTL prune to stop
        self._stop_event.set()
        
        # Stop all watchers
        with self._lock:
            for watcher in self.watchers.values():
                await watcher.stop()
            self.watchers.clear()


def service_to_record(s: 'Service', ttl: timedelta) -> 'record':
    """
    Convert a Service to a record.
    
    This corresponds to serviceToRecord in go-micro.
    """
    # Copy metadata
    metadata = {}
    if hasattr(s, 'metadata') and s.metadata:
        for k, v in s.metadata.items():
            metadata[k] = v
    
    # Create nodes map
    nodes = {}
    if hasattr(s, 'nodes') and s.nodes:
        for n in s.nodes:
            nodes[n.id] = node(
                node=n,
                ttl=ttl,
                last_seen=time.time()
            )
    
    # Copy endpoints
    endpoints = []
    if hasattr(s, 'endpoints') and s.endpoints:
        for e in s.endpoints:
            endpoints.append(e)
    
    # Create record
    return record(
        name=s.name,
        version=s.version,
        metadata=metadata,
        nodes=nodes,
        endpoints=endpoints
    )


def record_to_service(r: 'record') -> 'Service':
    """
    Convert a record to a Service.
    
    This corresponds to recordToService in go-micro.
    """
    # Import Service, Endpoint, Node, Value here to avoid circular imports
    from .types import Service, Node, Endpoint, Value
    import copy
    
    # Copy metadata
    metadata = {}
    for k, v in r.metadata.items():
        metadata[k] = v
    
    # Copy endpoints with deep copying of request and response values
    endpoints = []
    for e in r.endpoints:
        request = None
        if hasattr(e, 'request') and e.request:
            request = copy.deepcopy(e.request)
        
        response = None
        if hasattr(e, 'response') and e.response:
            response = copy.deepcopy(e.response)
        
        # Copy metadata
        ep_metadata = {}
        if hasattr(e, 'metadata') and e.metadata:
            for k, v in e.metadata.items():
                ep_metadata[k] = v
        
        endpoints.append(Endpoint(
            name=e.name,
            request=request,
            response=response,
            metadata=ep_metadata
        ))
    
    # Copy nodes
    nodes = []
    for _, n in r.nodes.items():
        node_metadata = {}
        if hasattr(n.node, 'metadata') and n.node.metadata:
            for k, v in n.node.metadata.items():
                node_metadata[k] = v
        
        nodes.append(Node(
            id=n.node.id,
            address=n.node.address,
            metadata=node_metadata
        ))
    
    # Create service
    return Service(
        name=r.name,
        version=r.version,
        metadata=metadata,
        endpoints=endpoints,
        nodes=nodes
    )


def new_memory_registry(*args, **kwargs) -> MemoryRegistry:
    """
    Create a new memory registry.
    
    This corresponds to NewMemoryRegistry() in go-micro.
    """
    return MemoryRegistry(*args, **kwargs)