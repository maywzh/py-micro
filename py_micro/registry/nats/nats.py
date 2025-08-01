# Package nats provides a NATS registry using broadcast queries
# This file corresponds to go-micro/registry/nats/nats.go

import asyncio
import json
import uuid
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import time

import nats
from nats.aio.client import Client as NATS

from ..registry import Registry, Service, Node, Endpoint, Value
from ..options import Options, RegisterOptions, DeregisterOptions, GetOptions, ListOptions, WatchOptions
from ..watcher import Watcher
from .nats_watcher import NatsWatcher
from .nats_options import get_quorum, OptionsKey, QueryTopicKey, WatchTopicKey, RegisterActionKey
from ...logger import info, debug, error

# Default configuration
DEFAULT_QUERY_TOPIC = "micro.nats.query"
DEFAULT_WATCH_TOPIC = "micro.nats.watch"
DEFAULT_REGISTER_ACTION = "create"

class NatsRegistry(Registry):
    """NATS implementation of Registry interface using broadcast queries"""
    
    def __init__(self, **kwargs):
        self.addrs: List[str] = []
        self.opts = Options()
        self.nopts: Dict[str, Any] = {}
        self.query_topic = DEFAULT_QUERY_TOPIC
        self.watch_topic = DEFAULT_WATCH_TOPIC
        self.register_action = DEFAULT_REGISTER_ACTION
        
        self.conn: Optional[NATS] = None
        self.services: Dict[str, List[Service]] = {}
        self.listeners: Dict[str, asyncio.Event] = {}
        self._lock = asyncio.RLock()
        
        self._configure(**kwargs)
    
    def _configure(self, **kwargs):
        """Configure NATS registry"""
        if nats is None:
            raise ImportError("nats-py package is required for NATS registry")
        
        # Apply options
        for key, value in kwargs.items():
            if hasattr(self.opts, key):
                setattr(self.opts, key, value)
        
        # Get NATS options from context
        nats_options = {}
        if hasattr(self.opts, 'context') and self.opts.context:
            if OptionsKey in self.opts.context:
                nats_options = self.opts.context[OptionsKey]
            
            if QueryTopicKey in self.opts.context:
                self.query_topic = self.opts.context[QueryTopicKey]
            
            if WatchTopicKey in self.opts.context:
                self.watch_topic = self.opts.context[WatchTopicKey]
            
            if RegisterActionKey in self.opts.context:
                self.register_action = self.opts.context[RegisterActionKey]
        
        # Set addresses
        if not self.opts.addrs:
            self.opts.addrs = nats_options.get('servers', ['nats://127.0.0.1:4222'])
        
        # Ensure nats:// prefix
        self.addrs = self._set_addrs(self.opts.addrs)
        self.opts.addrs = self.addrs
        self.nopts = nats_options
    
    def _set_addrs(self, addrs: List[str]) -> List[str]:
        """Ensure addresses have nats:// prefix"""
        result = []
        for addr in addrs:
            if not addr:
                continue
            if not addr.startswith('nats://'):
                addr = f'nats://{addr}'
            result.append(addr)
        
        if not result:
            result = ['nats://127.0.0.1:4222']
        
        return result
    
    async def _new_conn(self) -> NATS:
        """Create new NATS connection"""
        nc = NATS()
        await nc.connect(servers=self.addrs)
        return nc
    
    async def _get_conn(self) -> NATS:
        """Get or create NATS connection"""
        if self.conn is None or self.conn.is_closed:
            self.conn = await self._new_conn()
        return self.conn
    
    async def _register(self, service: Service) -> None:
        """Register service internally"""
        async with self._lock:
            # Store service in local cache
            if service.name not in self.services:
                self.services[service.name] = []
            
            # Remove existing service with same version
            self.services[service.name] = [
                s for s in self.services[service.name] 
                if s.version != service.version
            ]
            
            # Add new service
            self.services[service.name].append(service)
            
            # Broadcast registration
            conn = await self._get_conn()
            
            # Create registration message
            msg = {
                'action': self.register_action,
                'service': {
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
                }
            }
            
            # Publish to watch topic
            await conn.publish(self.watch_topic, json.dumps(msg).encode())
            debug(f"Registered service {service.name} version {service.version}")
    
    async def _deregister(self, service: Service) -> None:
        """Deregister service internally"""
        async with self._lock:
            if service.name in self.services:
                # Remove service with matching version
                self.services[service.name] = [
                    s for s in self.services[service.name]
                    if s.version != service.version
                ]
                
                # Remove empty service list
                if not self.services[service.name]:
                    del self.services[service.name]
            
            # Broadcast deregistration
            conn = await self._get_conn()
            
            msg = {
                'action': 'delete',
                'service': {
                    'name': service.name,
                    'version': service.version,
                    'metadata': service.metadata,
                    'endpoints': [],
                    'nodes': []
                }
            }
            
            await conn.publish(self.watch_topic, json.dumps(msg).encode())
            debug(f"Deregistered service {service.name} version {service.version}")
    
    async def _query(self, service_name: str, quorum: int) -> List[Service]:
        """Query for services using broadcast"""
        conn = await self._get_conn()
        
        # Create unique reply subject
        reply_subject = f"_INBOX.{uuid.uuid4().hex}"
        
        # Subscribe to replies
        replies = []
        reply_event = asyncio.Event()
        
        async def reply_handler(msg):
            try:
                data = json.loads(msg.data.decode())
                if 'services' in data:
                    replies.extend(data['services'])
                if len(replies) >= quorum:
                    reply_event.set()
            except Exception as e:
                error(f"Error handling reply: {e}")
        
        sub = await conn.subscribe(reply_subject, cb=reply_handler)
        
        try:
            # Send query
            query_msg = {
                'service': service_name,
                'reply': reply_subject
            }
            
            await conn.publish(self.query_topic, json.dumps(query_msg).encode())
            
            # Wait for replies or timeout
            try:
                await asyncio.wait_for(reply_event.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                pass
            
            # Convert reply data to Service objects
            services = []
            for reply_data in replies:
                try:
                    endpoints = []
                    for ep_data in reply_data.get('endpoints', []):
                        request = Value(**ep_data['request']) if ep_data.get('request') else None
                        response = Value(**ep_data['response']) if ep_data.get('response') else None
                        endpoints.append(Endpoint(
                            name=ep_data['name'],
                            request=request,
                            response=response,
                            metadata=ep_data.get('metadata', {})
                        ))
                    
                    nodes = []
                    for node_data in reply_data.get('nodes', []):
                        nodes.append(Node(
                            id=node_data['id'],
                            address=node_data['address'],
                            metadata=node_data.get('metadata', {})
                        ))
                    
                    service = Service(
                        name=reply_data['name'],
                        version=reply_data['version'],
                        metadata=reply_data.get('metadata', {}),
                        endpoints=endpoints,
                        nodes=nodes
                    )
                    services.append(service)
                    
                except Exception as e:
                    error(f"Error parsing service data: {e}")
            
            return services
            
        finally:
            await sub.unsubscribe()
    
    async def init(self, **opts) -> None:
        """Initialize registry"""
        self._configure(**opts)
        
        # Set up query handler
        conn = await self._get_conn()
        
        async def query_handler(msg):
            try:
                data = json.loads(msg.data.decode())
                service_name = data.get('service')
                reply_subject = data.get('reply')
                
                if service_name and reply_subject:
                    async with self._lock:
                        services = self.services.get(service_name, [])
                        
                        # Convert services to dict format
                        service_data = []
                        for service in services:
                            service_data.append({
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
                        
                        reply_msg = {'services': service_data}
                        await conn.publish(reply_subject, json.dumps(reply_msg).encode())
                        
            except Exception as e:
                error(f"Error handling query: {e}")
        
        await conn.subscribe(self.query_topic, cb=query_handler)
    
    async def options(self) -> Options:
        """Get registry options"""
        return self.opts
    
    async def register(self, service: Service, **opts) -> None:
        """Register service"""
        await self._register(service)
    
    async def deregister(self, service: Service, **opts) -> None:
        """Deregister service"""
        await self._deregister(service)
    
    async def get_service(self, name: str, **opts) -> tuple[List[Service], Optional[Exception]]:
        """Get service by name"""
        try:
            get_opts = GetOptions(**opts)
            quorum = get_quorum(self.opts)
            
            services = await self._query(name, quorum)
            
            if not services:
                from ..registry import Errors
                return [], Errors.ErrNotFound
            
            return services, None
            
        except Exception as e:
            error(f"Failed to get service {name}: {e}")
            return [], e
    
    async def list_services(self, **opts) -> tuple[List[Service], Optional[Exception]]:
        """List all services"""
        try:
            # Query for all services (empty name means all)
            quorum = get_quorum(self.opts)
            services = await self._query("", quorum)
            
            # Also include local services
            async with self._lock:
                for service_list in self.services.values():
                    services.extend(service_list)
            
            # Remove duplicates
            unique_services = {}
            for service in services:
                key = f"{service.name}:{service.version}"
                if key not in unique_services:
                    unique_services[key] = service
                else:
                    # Merge nodes
                    unique_services[key].nodes.extend(service.nodes)
            
            return list(unique_services.values()), None
            
        except Exception as e:
            error(f"Failed to list services: {e}")
            return [], e
    
    async def watch(self, **opts) -> Watcher:
        """Watch for service changes"""
        watch_opts = WatchOptions(**opts)
        return NatsWatcher(self, watch_opts)
    
    async def string(self) -> str:
        """String representation"""
        return "nats"

def new_nats_registry(**opts) -> Registry:
    """Create new NATS registry"""
    return NatsRegistry(**opts)