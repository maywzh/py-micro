# Package etcd provides an etcd service registry
# This file corresponds to go-micro/registry/etcd/etcd.go

import asyncio
import json
import os
import hashlib
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import time
from contextlib import asynccontextmanager

import etcd3

from ..types import Registry, Service, Node
from ..options import Options, RegisterOptions, DeregisterOptions, GetOptions, ListOptions, WatchOptions
from ..watcher import Watcher
from .watcher import EtcdWatcher
from ...logger import info, debug, error

PREFIX = "/micro/registry/"

class EtcdRegistry(Registry):
    """Etcd implementation of Registry interface"""
    
    def __init__(self, **kwargs):
        self.client: Optional[etcd3.Etcd3Client] = None
        self.options = Options()
        self.register: Dict[str, int] = {}
        self.leases: Dict[str, int] = {}
        self._lock = asyncio.Lock()
        
        # Get credentials from environment
        username = os.getenv('ETCD_USERNAME')
        password = os.getenv('ETCD_PASSWORD')
        if username and password:
            kwargs['user'] = username
            kwargs['password'] = password
            
        address = os.getenv('MICRO_REGISTRY_ADDRESS')
        if address:
            kwargs['host'] = address.split(':')[0] if ':' in address else address
            if ':' in address:
                kwargs['port'] = int(address.split(':')[1])
                
        self._configure(**kwargs)
    
    def _configure(self, **kwargs):
        """Configure etcd client"""
        if etcd3 is None:
            raise ImportError("etcd3 package is required for etcd registry")
            
        # Default configuration
        config = {
            'host': '127.0.0.1',
            'port': 2379,
            'timeout': 5
        }
        config.update(kwargs)
        
        try:
            self.client = etcd3.client(**config)
        except Exception as e:
            error(f"Failed to create etcd client: {e}")
            raise
    
    def _service_path(self, service_name: str) -> str:
        """Get service path in etcd"""
        return f"{PREFIX}{service_name.replace('/', '-')}"
    
    def _node_path(self, service_name: str, node_id: str) -> str:
        """Get node path in etcd"""
        return f"{self._service_path(service_name)}/{node_id}"
    
    def _encode_service(self, service: Service) -> str:
        """Encode service to JSON string"""
        return json.dumps({
            'name': service.name,
            'version': service.version,
            'metadata': service.metadata,
            'endpoints': [{
                'name': ep.name,
                'request': ep.request.__dict__ if ep.request else None,
                'response': ep.response.__dict__ if ep.response else None,
                'metadata': ep.metadata
            } for ep in service.endpoints],
            'nodes': [{
                'id': node.id,
                'address': node.address,
                'metadata': node.metadata
            } for node in service.nodes]
        })
    
    def _decode_service(self, data: str) -> Optional[Service]:
        """Decode JSON string to service"""
        try:
            obj = json.loads(data)
            from ..types import Endpoint, Value
            
            endpoints = []
            for ep_data in obj.get('endpoints', []):
                request = Value(**ep_data['request']) if ep_data.get('request') else None
                response = Value(**ep_data['response']) if ep_data.get('response') else None
                endpoints.append(Endpoint(
                    name=ep_data['name'],
                    request=request,
                    response=response,
                    metadata=ep_data.get('metadata', {})
                ))
            
            nodes = []
            for node_data in obj.get('nodes', []):
                nodes.append(Node(
                    id=node_data['id'],
                    address=node_data['address'],
                    metadata=node_data.get('metadata', {})
                ))
            
            return Service(
                name=obj['name'],
                version=obj['version'],
                metadata=obj.get('metadata', {}),
                endpoints=endpoints,
                nodes=nodes
            )
        except Exception as e:
            error(f"Failed to decode service: {e}")
            return None
    
    def _hash_node(self, node: Node) -> int:
        """Create hash of node"""
        data = f"{node.id}:{node.address}:{json.dumps(node.metadata, sort_keys=True)}"
        return hash(data)
    
    async def _register_node(self, service: Service, node: Node, opts: RegisterOptions) -> None:
        """Register a single node"""
        if not service.nodes:
            raise ValueError("Require at least one node")
        
        async with self._lock:
            lease_key = f"{service.name}{node.id}"
            lease_id = self.leases.get(lease_key)
            
            # Create hash of node
            node_hash = self._hash_node(node)
            
            # Check if service unchanged
            existing_hash = self.register.get(lease_key)
            if existing_hash == node_hash and lease_id:
                debug(f"Service {service.name} node {node.id} unchanged, skipping registration")
                return
            
            # Create service with single node
            single_node_service = Service(
                name=service.name,
                version=service.version,
                metadata=service.metadata,
                endpoints=service.endpoints,
                nodes=[node]
            )
            
            node_path = self._node_path(service.name, node.id)
            service_data = self._encode_service(single_node_service)
            
            try:
                if opts.ttl and opts.ttl.total_seconds() > 0:
                    # Create lease with TTL
                    lease = self.client.lease(int(opts.ttl.total_seconds()))
                    self.client.put(node_path, service_data, lease=lease)
                    self.leases[lease_key] = lease.id
                    debug(f"Registered {service.name} node {node.id} with TTL {opts.ttl}")
                else:
                    # Register without TTL
                    self.client.put(node_path, service_data)
                    debug(f"Registered {service.name} node {node.id} without TTL")
                
                # Save hash
                self.register[lease_key] = node_hash
                
            except Exception as e:
                error(f"Failed to register node {node.id}: {e}")
                raise
    
    async def init(self, **opts) -> None:
        """Initialize registry"""
        self._configure(**opts)
    
    async def options(self) -> Options:
        """Get registry options"""
        return self.options
    
    async def register(self, service: Service, **opts) -> None:
        """Register service"""
        if not service.nodes:
            raise ValueError("Require at least one node")
        
        register_opts = RegisterOptions(**opts)
        
        # Register each node individually
        errors = []
        for node in service.nodes:
            try:
                await self._register_node(service, node, register_opts)
            except Exception as e:
                errors.append(e)
        
        if errors:
            raise errors[0]  # Raise first error
    
    async def deregister(self, service: Service, **opts) -> None:
        """Deregister service"""
        if not service.nodes:
            raise ValueError("Require at least one node")
        
        async with self._lock:
            for node in service.nodes:
                lease_key = f"{service.name}{node.id}"
                node_path = self._node_path(service.name, node.id)
                
                try:
                    # Delete the key
                    self.client.delete(node_path)
                    
                    # Clean up local state
                    self.register.pop(lease_key, None)
                    lease_id = self.leases.pop(lease_key, None)
                    
                    if lease_id:
                        try:
                            self.client.revoke_lease(lease_id)
                        except Exception:
                            pass  # Ignore lease revocation errors
                    
                    debug(f"Deregistered {service.name} node {node.id}")
                    
                except Exception as e:
                    error(f"Failed to deregister node {node.id}: {e}")
                    raise
    
    async def get_service(self, name: str, **opts) -> tuple[List[Service], Optional[Exception]]:
        """Get service by name"""
        try:
            service_path = self._service_path(name)
            
            # Get all keys with the service prefix
            values = self.client.get_prefix(service_path)
            
            services = []
            nodes_by_service = {}
            
            for value, metadata in values:
                if value:
                    service = self._decode_service(value.decode('utf-8'))
                    if service and service.nodes:
                        # Group nodes by service version
                        key = f"{service.name}:{service.version}"
                        if key not in nodes_by_service:
                            nodes_by_service[key] = {
                                'service': service,
                                'nodes': []
                            }
                        nodes_by_service[key]['nodes'].extend(service.nodes)
            
            # Create services with all nodes
            for key, data in nodes_by_service.items():
                service = data['service']
                service.nodes = data['nodes']
                services.append(service)
            
            if not services:
                from ..types import Errors
                return [], Errors.ErrNotFound
            
            debug(f"Found {len(services)} services for {name}")
            return services, None
            
        except Exception as e:
            error(f"Failed to get service {name}: {e}")
            return [], e
    
    async def list_services(self, **opts) -> tuple[List[Service], Optional[Exception]]:
        """List all services"""
        try:
            # Get all keys with the registry prefix
            values = self.client.get_prefix(PREFIX)
            
            services_map = {}
            
            for value, metadata in values:
                if value:
                    service = self._decode_service(value.decode('utf-8'))
                    if service:
                        key = f"{service.name}:{service.version}"
                        if key not in services_map:
                            services_map[key] = service
                        else:
                            # Merge nodes
                            services_map[key].nodes.extend(service.nodes)
            
            services = list(services_map.values())
            debug(f"Listed {len(services)} services")
            return services, None
            
        except Exception as e:
            error(f"Failed to list services: {e}")
            return [], e
    
    async def watch(self, **opts) -> Watcher:
        """Watch for service changes"""
        watch_opts = WatchOptions(**opts)
        return EtcdWatcher(self, watch_opts)
    
    async def string(self) -> str:
        """String representation"""
        return "etcd"

def new_etcd_registry(**opts) -> Registry:
    """Create new etcd registry"""
    return EtcdRegistry(**opts)