# Package nats watcher
# This file corresponds to go-micro/registry/nats/nats_watcher.go

import asyncio
import json
from typing import Optional, TYPE_CHECKING

from nats.aio.client import Client as NATS

from ..watcher import Watcher, Result, EventType
from ..options import WatchOptions
from ..registry import Service, Node, Endpoint, Value
from ...logger import debug, error

if TYPE_CHECKING:
    from .nats import NatsRegistry

class NatsWatcher(Watcher):
    """NATS implementation of Watcher interface"""
    
    def __init__(self, registry: 'NatsRegistry', opts: WatchOptions):
        self.registry = registry
        self.opts = opts
        self.sub = None
        self.result_queue: asyncio.Queue = asyncio.Queue()
        self.stop_event = asyncio.Event()
        
        # Start watching
        asyncio.create_task(self._start_watch())
    
    async def _start_watch(self):
        """Start watching for service changes"""
        try:
            conn = await self.registry._get_conn()
            
            async def message_handler(msg):
                try:
                    await self._handle_message(msg)
                except Exception as e:
                    error(f"Error handling watch message: {e}")
            
            # Subscribe to watch topic
            self.sub = await conn.subscribe(self.registry.watch_topic, cb=message_handler)
            debug(f"Started NATS watcher on topic: {self.registry.watch_topic}")
            
        except Exception as e:
            error(f"Failed to start NATS watcher: {e}")
    
    async def _handle_message(self, msg):
        """Handle incoming watch message"""
        try:
            data = json.loads(msg.data.decode())
            
            if 'service' not in data or 'action' not in data:
                return
            
            service_data = data['service']
            action_str = data['action']
            
            # Convert action string to EventType
            if action_str == 'create':
                action = EventType.Create
            elif action_str == 'delete':
                action = EventType.Delete
            elif action_str == 'update':
                action = EventType.Update
            else:
                action = EventType.Create  # Default
            
            # Convert service data to Service object
            service = self._decode_service(service_data)
            if not service:
                return
            
            # Filter by service name if specified
            if self.opts.service and service.name != self.opts.service:
                return
            
            # Create result and add to queue
            result = Result(service=service, action=action)
            await self.result_queue.put(result)
            
        except Exception as e:
            error(f"Error processing watch message: {e}")
    
    def _decode_service(self, service_data: dict):
        """Decode service data to Service object"""
        try:
            
            endpoints = []
            for ep_data in service_data.get('endpoints', []):
                request = Value(**ep_data['request']) if ep_data.get('request') else None
                response = Value(**ep_data['response']) if ep_data.get('response') else None
                endpoints.append(Endpoint(
                    name=ep_data['name'],
                    request=request,
                    response=response,
                    metadata=ep_data.get('metadata', {})
                ))
            
            nodes = []
            for node_data in service_data.get('nodes', []):
                nodes.append(Node(
                    id=node_data['id'],
                    address=node_data['address'],
                    metadata=node_data.get('metadata', {})
                ))
            
            return Service(
                name=service_data['name'],
                version=service_data['version'],
                metadata=service_data.get('metadata', {}),
                endpoints=endpoints,
                nodes=nodes
            )
            
        except Exception as e:
            error(f"Error decoding service: {e}")
            return None
    
    async def next(self) -> Optional[Result]:
        """Get next result"""
        try:
            while not self.stop_event.is_set():
                try:
                    # Wait for result with timeout
                    result = await asyncio.wait_for(
                        self.result_queue.get(),
                        timeout=60.0  # 1 minute timeout like Go version
                    )
                    return result
                    
                except asyncio.TimeoutError:
                    # Continue loop to check stop_event
                    continue
            
            return None
            
        except Exception as e:
            error(f"Error getting next result: {e}")
            return None
    
    async def stop(self):
        """Stop watching"""
        debug("Stopping NATS watcher")
        self.stop_event.set()
        
        if self.sub:
            try:
                await self.sub.unsubscribe()
            except Exception as e:
                error(f"Error unsubscribing from NATS: {e}")