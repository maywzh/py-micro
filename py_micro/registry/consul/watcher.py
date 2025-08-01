# Package consul watcher
# Corresponds to go-micro/registry/consul/watcher.go

import asyncio
import threading
import time
from typing import Dict, List, Optional, Any, Tuple
from queue import Queue, Empty
from dataclasses import dataclass
import logging

from ..registry import Service, Node
from ..watcher import Watcher, Result
from ..options import WatchOptions
from .encoding import decode_version, decode_endpoints, decode_metadata
from ...util.registry import copy_service

@dataclass
class ConsulServiceEntry:
    """Corresponds to consul api.ServiceEntry"""
    node: Dict[str, Any]
    service: Dict[str, Any]
    checks: List[Dict[str, Any]]

@dataclass
class ConsulWatchPlan:
    """Corresponds to consul watch.Plan"""
    service: str
    watch_type: str
    handler: callable
    logger: Optional[logging.Logger] = None
    running: bool = False
    stop_event: Optional[threading.Event] = None
    
    def run_with_client_and_logger(self, client, logger):
        """Simulate consul watch plan execution"""
        self.logger = logger
        self.running = True
        self.stop_event = threading.Event()
        
        # Start background thread to simulate consul watching
        thread = threading.Thread(target=self._watch_loop, args=(client,))
        thread.daemon = True
        thread.start()
    
    def _watch_loop(self, client):
        """Background loop to simulate consul service watching"""
        while self.running and not self.stop_event.is_set():
            try:
                # Simulate consul service query
                # In real implementation, this would query consul API
                data = self._query_consul_service(client)
                if data and self.handler:
                    self.handler(0, data)  # idx=0 for simplicity
                
                # Wait before next poll
                if self.stop_event.wait(5.0):  # 5 second polling interval
                    break
            except Exception as e:
                if self.logger:
                    self.logger.error(f"Consul watch error: {e}")
                time.sleep(1)
    
    def _query_consul_service(self, client) -> List[ConsulServiceEntry]:
        """Query consul for service entries - placeholder"""
        # This would be replaced with actual consul API call
        return []
    
    def stop(self):
        """Stop the watch plan"""
        self.running = False
        if self.stop_event:
            self.stop_event.set()

class ConsulWatcher(Watcher):
    """Corresponds to go-micro consulWatcher struct"""
    
    def __init__(self, registry, opts: WatchOptions, client=None):
        self.registry = registry
        self.opts = opts
        self.client = client
        self.watch_plan: Optional[ConsulWatchPlan] = None
        self.watchers: Dict[str, ConsulWatchPlan] = {}
        
        self.next_queue: Queue = Queue(maxsize=10)
        self.exit_event = threading.Event()
        self.lock = threading.RLock()
        self.services: Dict[str, List[Service]] = {}
        
        # Initialize main watch plan
        self._init_watch_plan()
    
    def _init_watch_plan(self):
        """Initialize the main watch plan"""
        try:
            self.watch_plan = ConsulWatchPlan(
                service=self.opts.service or "",
                watch_type="service",
                handler=self.service_handler
            )
            
            if self.client:
                self.watch_plan.run_with_client_and_logger(self.client, None)
        except Exception as e:
            raise Exception(f"Failed to create consul watcher: {e}")
    
    def service_handler(self, idx: int, data: Any):
        """Corresponds to go-micro serviceHandler method"""
        if not isinstance(data, list):
            return
        
        entries = data
        service_map: Dict[str, Service] = {}
        service_name = ""
        
        for entry_data in entries:
            if not isinstance(entry_data, dict):
                continue
            
            entry = ConsulServiceEntry(
                node=entry_data.get('Node', {}),
                service=entry_data.get('Service', {}),
                checks=entry_data.get('Checks', [])
            )
            
            service_name = entry.service.get('Service', '')
            # Version is now a tag
            version, _ = decode_version(entry.service.get('Tags', []))
            # Service ID is now the node id
            node_id = entry.service.get('ID', '')
            # Key is always the version
            key = version
            # Address is service address
            address = entry.service.get('Address', '')
            
            # Use node address if service address is empty
            if not address:
                address = entry.node.get('Address', '')
            
            service = service_map.get(key)
            if not service:
                service = Service(
                    name=service_name,
                    version=version,
                    endpoints=decode_endpoints(entry.service.get('Tags', [])),
                    nodes=[],
                    metadata={}
                )
                service_map[key] = service
            
            # Check if node should be deleted (critical status)
            should_delete = False
            for check in entry.checks:
                if check.get('Status') == 'critical':
                    should_delete = True
                    break
            
            # Skip node if it should be deleted
            if should_delete:
                continue
            
            # Create node
            port = entry.service.get('Port', 0)
            node_address = f"{address}:{port}" if port else address
            
            node = Node(
                id=node_id,
                address=node_address,
                metadata=decode_metadata(entry.service.get('Tags', []))
            )
            
            service.nodes.append(node)
        
        # Process service changes
        self._process_service_changes(service_name, service_map)
    
    def _process_service_changes(self, service_name: str, service_map: Dict[str, Service]):
        """Process service changes and generate events"""
        with self.lock:
            # Make a copy of current services
            current_services = self.services.copy()
        
        new_services = list(service_map.values())
        
        # Process each new service
        for new_service in new_services:
            # Check if service exists in cache
            old_services = current_services.get(service_name, [])
            
            if not old_services:
                # New service - create event
                self._send_result(Result(action="create", service=new_service))
                continue
            
            # Service exists - determine action
            action = "create"
            
            for old_service in old_services:
                # Check if this version exists
                if old_service.version != new_service.version:
                    continue
                
                # Version exists - it's an update
                action = "update"
                
                # Check for deleted nodes
                deleted_nodes = []
                for old_node in old_service.nodes:
                    found = False
                    for new_node in new_service.nodes:
                        if new_node.id == old_node.id:
                            found = True
                            break
                    
                    if not found:
                        deleted_nodes.append(old_node)
                
                # Send delete events for removed nodes
                if deleted_nodes:
                    delete_service = copy_service(old_service)
                    delete_service.nodes = deleted_nodes
                    self._send_result(Result(action="delete", service=delete_service))
            
            # Send create/update event
            self._send_result(Result(action=action, service=new_service))
        
        # Check for deleted services (old versions not in new map)
        for old_service in current_services.get(service_name, []):
            if old_service.version not in service_map:
                self._send_result(Result(action="delete", service=old_service))
        
        # Handle empty service list
        if current_services and not service_name:
            for services in current_services.values():
                for service in services:
                    self._send_result(Result(action="delete", service=service))
        
        # Update cached services
        with self.lock:
            self.services[service_name] = new_services
    
    def handle(self, idx: int, data: Any):
        """Corresponds to go-micro handle method"""
        if not isinstance(data, dict):
            return
        
        services = data
        
        # Add new watchers
        for service_name in services.keys():
            # Filter on watch options
            if self.opts.service and service_name != self.opts.service:
                continue
            
            if service_name in self.watchers:
                continue
            
            # Create new watcher for this service
            try:
                watch_plan = ConsulWatchPlan(
                    service=service_name,
                    watch_type="service",
                    handler=self.service_handler
                )
                
                if self.client:
                    watch_plan.run_with_client_and_logger(self.client, None)
                
                self.watchers[service_name] = watch_plan
                
                # Send create event
                self._send_result(Result(
                    action="create",
                    service=Service(name=service_name, version="", endpoints=[], nodes=[], metadata={})
                ))
            except Exception:
                continue
        
        # Remove unknown services
        with self.lock:
            current_services = self.services.copy()
        
        deleted_services = {}
        for service_name in current_services.keys():
            if service_name not in services:
                with self.lock:
                    deleted_services[service_name] = self.services.pop(service_name, [])
        
        # Remove watchers for deleted services
        for service_name, watch_plan in list(self.watchers.items()):
            if service_name not in services:
                watch_plan.stop()
                del self.watchers[service_name]
                
                # Send delete events
                for old_service in deleted_services.get(service_name, []):
                    self._send_result(Result(action="delete", service=old_service))
                
                # Send final delete event for the service
                self._send_result(Result(
                    action="delete",
                    service=Service(name=service_name, version="", endpoints=[], nodes=[], metadata={})
                ))
    
    def _send_result(self, result: Result):
        """Send result to next queue"""
        try:
            self.next_queue.put_nowait(result)
        except:
            # Queue is full, skip this result
            pass
    
    def next(self) -> Optional[Result]:
        """Corresponds to go-micro Next() (*registry.Result, error)"""
        while not self.exit_event.is_set():
            try:
                # Wait for result with timeout
                result = self.next_queue.get(timeout=1.0)
                return result
            except Empty:
                continue
        
        return None
    
    def stop(self):
        """Corresponds to go-micro Stop()"""
        if self.exit_event.is_set():
            return
        
        self.exit_event.set()
        
        # Stop main watch plan
        if self.watch_plan:
            self.watch_plan.stop()
        
        # Stop all service watchers
        for watch_plan in self.watchers.values():
            watch_plan.stop()
        
        # Drain the queue
        while True:
            try:
                self.next_queue.get_nowait()
            except Empty:
                break

def new_consul_watcher(registry, client=None, **kwargs) -> Watcher:
    """Corresponds to go-micro newConsulWatcher function"""
    opts = WatchOptions()
    
    # Apply options
    for key, value in kwargs.items():
        if hasattr(opts, key):
            setattr(opts, key, value)
    
    return ConsulWatcher(registry=registry, opts=opts, client=client)