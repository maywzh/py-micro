# Package consul implements a consul registry
# Corresponds to go-micro/registry/consul/consul.go

import asyncio
import json
import time
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass
import hashlib
import ssl
import aiohttp
import consul

from ..registry import Registry, Service, Node, Endpoint
from ..watcher import Watcher, Result
from ..options import Options, RegisterOptions, DeregisterOptions, GetOptions, ListOptions, WatchOptions
from .options import ConsulOptions
from .watcher import ConsulWatcher
from .encoding import encode_endpoints, decode_endpoints

class ConsulRegistry(Registry):
    """Corresponds to go-micro consulRegistry struct"""
    
    def __init__(self, opts: Optional[Options] = None):
        self.opts = opts or Options()
        self.address = []
        self.client = None
        self.config = {}
        self.connect = False
        self.query_options = {}
        self._lock = threading.RLock()
        self.register_map: Dict[str, int] = {}  # service_id -> hash
        self.last_checked: Dict[str, datetime] = {}  # service_id -> last_check_time
        
        # Configure consul client
        self._configure()
    
    def _configure(self):
        """Configure consul client based on options"""
        # Default consul config
        self.config = {
            'address': 'localhost:8500',
            'scheme': 'http',
            'datacenter': '',
            'token': '',
            'timeout': 30,
            'tls_config': None
        }
        
        # Extract consul-specific options from context
        if hasattr(self.opts, 'context') and self.opts.context:
            if 'consul_config' in self.opts.context:
                consul_config = self.opts.context['consul_config']
                self.config.update(consul_config)
            
            if 'consul_connect' in self.opts.context:
                self.connect = self.opts.context['consul_connect']
            
            if 'consul_query_options' in self.opts.context:
                self.query_options = self.opts.context['consul_query_options']
            
            if 'consul_allow_stale' in self.opts.context:
                self.query_options['allow_stale'] = self.opts.context['consul_allow_stale']
        
        # Set addresses from options
        if hasattr(self.opts, 'addrs') and self.opts.addrs:
            self.address = self.opts.addrs
        else:
            self.address = [self.config['address']]
        
        # Configure TLS if needed
        if hasattr(self.opts, 'secure') and self.opts.secure:
            self.config['scheme'] = 'https'
            if hasattr(self.opts, 'tlsconfig') and self.opts.tlsconfig:
                self.config['tls_config'] = self.opts.tlsconfig
    
    def init(self, **kwargs) -> None:
        """Corresponds to go-micro Init(opts ...registry.Option) error"""
        for key, value in kwargs.items():
            if hasattr(self.opts, key):
                setattr(self.opts, key, value)
        
        # Reconfigure with new options
        self._configure()
    
    def options(self) -> Dict[str, Any]:
        """Corresponds to go-micro Options() registry.Options"""
        return {
            'logger': self.opts.logger,
            'context': self.opts.context,
            'tlsconfig': self.opts.tlsconfig,
            'addrs': self.opts.addrs,
            'timeout': self.opts.timeout,
            'secure': self.opts.secure
        }
    
    def register(self, service: Service, **kwargs) -> None:
        """Corresponds to go-micro Register(s *registry.Service, opts ...registry.RegisterOption) error"""
        # Parse register options
        ro = RegisterOptions()
        for key, value in kwargs.items():
            if hasattr(ro, key):
                setattr(ro, key, value)
        
        with self._lock:
            # Create consul service registrations for each node
            for i, node in enumerate(service.nodes):
                service_id = f"{service.name}-{node.id}"
                
                # Calculate hash for change detection
                service_hash = self._calculate_service_hash(service, node)
                
                # Check if service has changed
                if service_id in self.register_map and self.register_map[service_id] == service_hash:
                    # Service hasn't changed, skip registration
                    continue
                
                # Parse node address
                host, port = self._parse_address(node.address)
                
                # Create consul service definition
                consul_service = {
                    'ID': service_id,
                    'Name': service.name,
                    'Tags': self._create_tags(service, node),
                    'Address': host,
                    'Port': port,
                    'Meta': node.metadata.copy() if node.metadata else {},
                    'Check': self._create_health_check(node, ro),
                    'Weights': {
                        'Passing': 10,
                        'Warning': 1
                    }
                }
                
                # Add service version to meta
                if service.version:
                    consul_service['Meta']['version'] = service.version
                
                # Add endpoints to meta
                if service.endpoints:
                    consul_service['Meta']['endpoints'] = json.dumps(
                        encode_endpoints(service.endpoints)
                    )
                
                # Register service with consul
                try:
                    self._register_service(consul_service)
                    self.register_map[service_id] = service_hash
                    self.last_checked[service_id] = datetime.now()
                except Exception as e:
                    raise Exception(f"Failed to register service {service_id}: {e}")
    
    def deregister(self, service: Service, **kwargs) -> None:
        """Corresponds to go-micro Deregister(s *registry.Service, opts ...registry.DeregisterOption) error"""
        with self._lock:
            for node in service.nodes:
                service_id = f"{service.name}-{node.id}"
                
                try:
                    self._deregister_service(service_id)
                    if service_id in self.register_map:
                        del self.register_map[service_id]
                    if service_id in self.last_checked:
                        del self.last_checked[service_id]
                except Exception as e:
                    raise Exception(f"Failed to deregister service {service_id}: {e}")
    
    def get_service(self, name: str, **kwargs) -> List[Service]:
        """Corresponds to go-micro GetService(name string, opts ...registry.GetOption) ([]*registry.Service, error)"""
        try:
            # Query consul for services
            consul_services = self._query_service(name)
            
            # Group services by version
            service_map = {}
            
            for consul_service in consul_services:
                version = consul_service.get('ServiceMeta', {}).get('version', '')
                
                if version not in service_map:
                    service_map[version] = Service(
                        name=name,
                        version=version,
                        endpoints=[],
                        nodes=[],
                        metadata={}
                    )
                
                # Create node
                node = Node(
                    id=consul_service['ServiceID'].replace(f"{name}-", ""),
                    address=f"{consul_service['ServiceAddress']}:{consul_service['ServicePort']}",
                    metadata=consul_service.get('ServiceMeta', {})
                )
                
                service_map[version].nodes.append(node)
                
                # Decode endpoints if present
                endpoints_json = consul_service.get('ServiceMeta', {}).get('endpoints')
                if endpoints_json and not service_map[version].endpoints:
                    try:
                        endpoints_data = json.loads(endpoints_json)
                        service_map[version].endpoints = decode_endpoints(endpoints_data)
                    except Exception:
                        pass
            
            return list(service_map.values())
            
        except Exception as e:
            raise Exception(f"Failed to get service {name}: {e}")
    
    def list_services(self, **kwargs) -> List[Service]:
        """Corresponds to go-micro ListServices(opts ...registry.ListOption) ([]*registry.Service, error)"""
        try:
            # Query consul for all services
            consul_services = self._query_all_services()
            
            services = []
            for service_name in consul_services.keys():
                services.append(Service(
                    name=service_name,
                    version="",
                    endpoints=[],
                    nodes=[],
                    metadata={}
                ))
            
            return services
            
        except Exception as e:
            raise Exception(f"Failed to list services: {e}")
    
    def watch(self, **kwargs) -> Watcher:
        """Corresponds to go-micro Watch(opts ...registry.WatchOption) (registry.Watcher, error)"""
        wo = WatchOptions()
        for key, value in kwargs.items():
            if hasattr(wo, key):
                setattr(wo, key, value)
        
        return ConsulWatcher(
            registry=self,
            opts=wo,
            client=self.client
        )
    
    def string(self) -> str:
        """Corresponds to go-micro String() string"""
        return "consul"
    
    def client(self):
        """Corresponds to go-micro Client() *consul.Client"""
        return self.client
    
    def _calculate_service_hash(self, service: Service, node: Node) -> int:
        """Calculate hash for service change detection"""
        data = {
            'name': service.name,
            'version': service.version,
            'metadata': service.metadata,
            'endpoints': [{
                'name': ep.name,
                'metadata': ep.metadata
            } for ep in service.endpoints],
            'node': {
                'id': node.id,
                'address': node.address,
                'metadata': node.metadata
            }
        }
        
        json_str = json.dumps(data, sort_keys=True)
        return hash(json_str)
    
    def _parse_address(self, address: str) -> Tuple[str, int]:
        """Parse host:port address"""
        try:
            if ':' in address:
                host, port_str = address.rsplit(':', 1)
                port = int(port_str)
            else:
                host = address
                port = 0
            return host, port
        except ValueError:
            return address, 0
    
    def _create_tags(self, service: Service, node: Node) -> List[str]:
        """Create consul tags from service and node"""
        tags = []
        
        if service.version:
            tags.append(f"version={service.version}")
        
        # Add metadata as tags
        if node.metadata:
            for key, value in node.metadata.items():
                tags.append(f"{key}={value}")
        
        return tags
    
    def _create_health_check(self, node: Node, opts: RegisterOptions) -> Dict[str, Any]:
        """Create consul health check"""
        check = {
            'CheckID': f"service:{node.id}",
            'TTL': "30s",
            'Status': "passing"
        }
        
        # Use TTL from register options if provided
        if hasattr(opts, 'ttl') and opts.ttl:
            ttl_seconds = int(opts.ttl.total_seconds())
            check['TTL'] = f"{ttl_seconds}s"
        
        return check
    
    def _register_service(self, service: Dict[str, Any]) -> None:
        """Register service with consul - placeholder for actual consul API call"""
        # This would be replaced with actual consul API call
        # For now, just simulate successful registration
        pass
    
    def _deregister_service(self, service_id: str) -> None:
        """Deregister service from consul - placeholder for actual consul API call"""
        # This would be replaced with actual consul API call
        # For now, just simulate successful deregistration
        pass
    
    def _query_service(self, name: str) -> List[Dict[str, Any]]:
        """Query consul for specific service - placeholder for actual consul API call"""
        # This would be replaced with actual consul API call
        # For now, return empty list
        return []
    
    def _query_all_services(self) -> Dict[str, Any]:
        """Query consul for all services - placeholder for actual consul API call"""
        # This would be replaced with actual consul API call
        # For now, return empty dict
        return {}
    
    def _get_deregister_ttl(self, ttl: timedelta) -> timedelta:
        """Corresponds to go-micro getDeregisterTTL function"""
        # Splay slightly for the watcher
        splay = timedelta(seconds=5)
        dereg_ttl = ttl + splay
        
        # Consul has a minimum timeout on deregistration of 1 minute
        if ttl < timedelta(minutes=1):
            dereg_ttl = timedelta(minutes=1) + splay
        
        return dereg_ttl

def NewConsulRegistry(**kwargs) -> Registry:
    """Corresponds to go-micro NewConsulRegistry function"""
    opts = Options()
    
    # Apply options
    for key, value in kwargs.items():
        if hasattr(opts, key):
            setattr(opts, key, value)
    
    return ConsulRegistry(opts)