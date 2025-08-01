# Package etcd watcher
# This file corresponds to go-micro/registry/etcd/watcher.go

import asyncio
import json
from typing import Optional, TYPE_CHECKING

import etcd3

from ..types import Watcher, Result, EventType
from ..options import WatchOptions
from ...logger import debug, error

if TYPE_CHECKING:
    from .etcd import EtcdRegistry

class EtcdWatcher(Watcher):
    """Etcd implementation of Watcher interface"""
    
    def __init__(self, registry: 'EtcdRegistry', opts: WatchOptions):
        self.registry = registry
        self.opts = opts
        self.stop_event = asyncio.Event()
        self.watch_task: Optional[asyncio.Task] = None
        self.result_queue: asyncio.Queue = asyncio.Queue()
        
        # Start watching
        self._start_watch()
    
    def _start_watch(self):
        """Start the watch task"""
        self.watch_task = asyncio.create_task(self._watch_loop())
    
    async def _watch_loop(self):
        """Main watch loop"""
        try:
            watch_path = "/micro/registry/"
            if self.opts.service:
                watch_path = f"/micro/registry/{self.opts.service.replace('/', '-')}/"
            
            debug(f"Starting etcd watch on path: {watch_path}")
            
            # Create watch iterator
            events_iterator, cancel = self.registry.client.watch_prefix(watch_path)
            
            try:
                while not self.stop_event.is_set():
                    try:
                        # Wait for next event with timeout
                        event = await asyncio.wait_for(
                            self._get_next_event(events_iterator),
                            timeout=1.0
                        )
                        
                        if event:
                            await self.result_queue.put(event)
                            
                    except asyncio.TimeoutError:
                        # Continue loop to check stop_event
                        continue
                    except Exception as e:
                        error(f"Error in watch loop: {e}")
                        break
            finally:
                cancel()
                
        except Exception as e:
            error(f"Failed to start etcd watch: {e}")
    
    async def _get_next_event(self, events_iterator) -> Optional[Result]:
        """Get next event from etcd watch"""
        try:
            for event in events_iterator:
                if event.type == etcd3.events.PutEvent:
                    action = EventType.Create
                    if hasattr(event, 'prev_kv') and event.prev_kv:
                        action = EventType.Update
                elif event.type == etcd3.events.DeleteEvent:
                    action = EventType.Delete
                else:
                    continue
                
                # Decode service from event value
                if event.value:
                    service = self.registry._decode_service(event.value.decode('utf-8'))
                    if service:
                        # Filter by service name if specified
                        if self.opts.service and service.name != self.opts.service:
                            continue
                        
                        return Result(service=service, action=action)
                
        except Exception as e:
            error(f"Error getting next event: {e}")
            return None
    
    async def next(self) -> Optional[Result]:
        """Get next result"""
        try:
            while not self.stop_event.is_set():
                try:
                    # Wait for result with timeout
                    result = await asyncio.wait_for(
                        self.result_queue.get(),
                        timeout=1.0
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
        debug("Stopping etcd watcher")
        self.stop_event.set()
        
        if self.watch_task and not self.watch_task.done():
            self.watch_task.cancel()
            try:
                await self.watch_task
            except asyncio.CancelledError:
                pass