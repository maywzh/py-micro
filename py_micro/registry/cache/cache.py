import asyncio
import math
import random
import time
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from threading import RLock, Event
from concurrent.futures import ThreadPoolExecutor

from ...logger import Logger, get_default_logger
from ..registry import Registry, Service, Node
from ..watcher import Watcher, Result
from ..options import GetOption, WatchOption, RegisterOption, DeregisterOption
from ..registry import Errors


@dataclass
class Options:
    """Cache options."""
    logger: Logger = field(default_factory=get_default_logger)
    ttl: float = 60.0  # Default TTL in seconds


Option = Callable[[Options], None]


class Cache(Registry):
    """Cache interface extending Registry with stop functionality."""
    
    def stop(self) -> None:
        """Stop the cache."""
        pass


class SingleFlightGroup:
    """Simple implementation of singleflight pattern."""
    
    def __init__(self):
        self._calls: Dict[str, Any] = {}
        self._lock = RLock()
    
    async def do(self, key: str, fn: Callable[[], Any]) -> Any:
        """Execute function with singleflight pattern."""
        with self._lock:
            if key in self._calls:
                # Wait for existing call
                return self._calls[key]
            
            try:
                result = await fn()
                self._calls[key] = result
                return result
            finally:
                if key in self._calls:
                    del self._calls[key]


class CacheImpl(Cache):
    """Cache implementation."""
    
    def __init__(self, registry: Registry, opts: Options):
        self.opts = opts
        self.registry = registry
        self._status: Optional[Exception] = None
        self._status_lock = RLock()
        
        # Singleflight group
        self.sg = SingleFlightGroup()
        
        # Cache storage
        self.cache: Dict[str, List[Service]] = {}
        self.ttls: Dict[str, float] = {}
        self.nttls: Dict[str, Dict[str, float]] = {}  # node ttls
        self.watched: Dict[str, bool] = {}
        
        # Control channels
        self.exit = Event()
        
        # Running state
        self.watched_running: Dict[str, bool] = {}
        
        # Thread safety
        self._lock = RLock()
    
    def backoff(self, attempts: int) -> float:
        """Calculate backoff duration."""
        if attempts > 6:
            return 30.0
        return math.pow(10, attempts) / 1000.0
    
    def get_status(self) -> Optional[Exception]:
        """Get current status."""
        with self._status_lock:
            return self._status
    
    def set_status(self, err: Optional[Exception]) -> None:
        """Set current status."""
        with self._status_lock:
            self._status = err
    
    def is_valid(self, services: List[Service], ttl: float) -> bool:
        """Check if cached services are valid."""
        # Check TTL
        if time.time() > ttl:
            return False
        
        # Check if we have services
        if not services:
            return False
        
        # Check node TTLs
        for service in services:
            service_name = service.name
            if service_name not in self.nttls:
                continue
            
            node_ttls = self.nttls[service_name]
            valid_nodes = []
            
            for node in service.nodes:
                if node.id in node_ttls:
                    if time.time() <= node_ttls[node.id]:
                        valid_nodes.append(node)
                else:
                    valid_nodes.append(node)
            
            # Update service nodes
            service.nodes = valid_nodes
        
        # Filter out services with no valid nodes
        valid_services = [s for s in services if s.nodes]
        
        return len(valid_services) > 0
    
    def quit(self) -> bool:
        """Check if cache should quit."""
        return self.exit.is_set()
    
    def del_service(self, service: str) -> None:
        """Delete service from cache."""
        with self._lock:
            if service in self.cache:
                del self.cache[service]
            if service in self.ttls:
                del self.ttls[service]
            if service in self.nttls:
                del self.nttls[service]
    
    async def get(self, service: str) -> tuple[List[Service], Optional[Exception]]:
        """Get service from cache or registry."""
        async def get_from_cache_or_registry(service_name: str) -> tuple[List[Service], Optional[Exception]]:
            with self._lock:
                # Check cache first
                if service_name in self.cache and service_name in self.ttls:
                    services = self.cache[service_name]
                    ttl = self.ttls[service_name]
                    
                    if self.is_valid(services, ttl):
                        return services.copy(), None
                
                # Mark as watched
                self.watched[service_name] = True
                
                # Start watcher if not running
                if service_name not in self.watched_running or not self.watched_running[service_name]:
                    # Start watcher in background
                    executor = ThreadPoolExecutor(max_workers=1)
                    executor.submit(self.run, service_name)
            
            # Get from registry
            try:
                services, err = await self.registry.get_service(service_name)
                if err:
                    # Return stale cache if available
                    with self._lock:
                        if service_name in self.cache:
                            return self.cache[service_name].copy(), None
                    return [], err
                
                # Update cache
                with self._lock:
                    self.set_cache(service_name, services)
                
                return services, None
            except Exception as e:
                # Return stale cache if available
                with self._lock:
                    if service_name in self.cache:
                        return self.cache[service_name].copy(), None
                return [], e
        
        # Use singleflight to avoid duplicate requests
        return await self.sg.do(service, lambda: get_from_cache_or_registry(service))
    
    def set_cache(self, service: str, services: List[Service]) -> None:
        """Set service in cache."""
        self.cache[service] = services
        self.ttls[service] = time.time() + self.opts.ttl
    
    def update_node_ttls(self, name: str, nodes: List[Node]) -> None:
        """Update node TTLs."""
        if name not in self.nttls:
            self.nttls[name] = {}
        
        current_time = time.time()
        for node in nodes:
            self.nttls[name][node.id] = current_time + self.opts.ttl
        
        # Clean up expired nodes
        expired_nodes = []
        for node_id, nttl in self.nttls[name].items():
            if current_time > nttl:
                expired_nodes.append(node_id)
        
        for node_id in expired_nodes:
            del self.nttls[name][node_id]
    
    def update(self, res: Result) -> None:
        """Update cache with registry result."""
        if not res or not res.service:
            return
        
        with self._lock:
            # Only save watched services
            if res.service.name not in self.watched:
                return
            
            services = self.cache.get(res.service.name, [])
            if not services and res.service.name not in self.cache:
                # We're not going to cache anything unless there was already a lookup
                return
            
            if not res.service.nodes:
                if res.action == "delete":
                    self.del_service(res.service.name)
                return
            
            # Find existing service
            service = None
            index = -1
            for i, s in enumerate(services):
                if s.version == res.service.version:
                    service = s
                    index = i
                    break
            
            if res.action in ["create", "update"]:
                self.update_node_ttls(res.service.name, res.service.nodes)
                
                if service is None:
                    self.set_cache(res.service.name, services + [res.service])
                    return
                
                # Append old nodes to new service
                for cur_node in service.nodes:
                    seen = False
                    for new_node in res.service.nodes:
                        if cur_node.id == new_node.id:
                            seen = True
                            break
                    if not seen:
                        res.service.nodes.append(cur_node)
                
                services[index] = res.service
                self.set_cache(res.service.name, services)
            
            elif res.action == "delete":
                if service is None:
                    return
                
                # Filter out deleted nodes
                nodes = []
                for cur_node in service.nodes:
                    seen = False
                    for del_node in res.service.nodes:
                        if del_node.id == cur_node.id:
                            seen = True
                            break
                    if not seen:
                        nodes.append(cur_node)
                
                # Still got nodes, save and return
                if nodes:
                    service.nodes = nodes
                    services[index] = service
                    self.set_cache(service.name, services)
                    return
                
                # Zero nodes left
                if len(services) == 1:
                    self.del_service(service.name)
                    return
                
                # Still have more than 1 service
                srvs = [s for s in services if s.version != service.version]
                self.set_cache(service.name, srvs)
            
            elif res.action == "override":
                if service is not None:
                    self.del_service(service.name)
    
    def run(self, service: str) -> None:
        """Run cache watcher loop."""
        with self._lock:
            self.watched_running[service] = True
        
        logger = self.opts.logger
        
        # Reset watcher on exit
        def cleanup():
            with self._lock:
                self.watched = {}
                self.watched_running[service] = False
        
        try:
            a, b = 0, 0
            
            while not self.quit():
                # Jitter before starting
                j = random.randint(0, 99)
                time.sleep(j / 1000.0)
                
                # Create new watcher
                try:
                    w = self.registry.watch(WatchOption(service=service))
                    if not w:
                        if self.quit():
                            return
                        
                        d = self.backoff(a)
                        self.set_status(Exception("Failed to create watcher"))
                        
                        if a > 3:
                            logger.log_debug(f"rcache: Failed to create watcher, backing off {d}")
                            a = 0
                        
                        time.sleep(d)
                        a += 1
                        continue
                    
                    # Reset a
                    a = 0
                    
                    # Watch for events
                    err = self.watch(w)
                    if err:
                        if self.quit():
                            return
                        
                        d = self.backoff(b)
                        self.set_status(err)
                        
                        if b > 3:
                            logger.log_debug(f"rcache: {err}, backing off {d}")
                            b = 0
                        
                        time.sleep(d)
                        b += 1
                        continue
                    
                    # Reset b
                    b = 0
                
                except Exception as e:
                    if self.quit():
                        return
                    
                    d = self.backoff(a)
                    self.set_status(e)
                    
                    if a > 3:
                        logger.log_debug(f"rcache: {e}, backing off {d}")
                        a = 0
                    
                    time.sleep(d)
                    a += 1
        
        finally:
            cleanup()
    
    def watch(self, w: Watcher) -> Optional[Exception]:
        """Watch for registry events."""
        stop = Event()
        
        # Manage watcher lifecycle
        def manage_watcher():
            try:
                # Wait for exit or stop
                while not self.exit.is_set() and not stop.is_set():
                    time.sleep(0.1)
            finally:
                w.stop()
        
        # Start management thread
        executor = ThreadPoolExecutor(max_workers=1)
        executor.submit(manage_watcher)
        
        try:
            while not stop.is_set():
                res, err = w.next()
                if err:
                    stop.set()
                    return err
                
                # Reset error status since we succeeded
                if self.get_status():
                    self.set_status(None)
                
                self.update(res)
        
        except Exception as e:
            stop.set()
            return e
        
        return None
    
    # Registry interface implementation
    def init(self, *opts) -> Exception:
        """Initialize the cache."""
        return self.registry.init(*opts)
    
    def options(self):
        """Get registry options."""
        return self.registry.options()
    
    def register(self, service: Service, *opts) -> Exception:
        """Register a service."""
        return self.registry.register(service, *opts)
    
    def deregister(self, service: Service, *opts) -> Exception:
        """Deregister a service."""
        return self.registry.deregister(service, *opts)
    
    async def get_service(self, service: str, *opts) -> tuple[List[Service], Exception]:
        """Get service from cache."""
        services, err = await self.get(service)
        if err:
            return [], err
        
        if not services:
            return [], Errors.ErrNotFound
        
        return services, None
    
    def list_services(self, *opts) -> tuple[List[Service], Exception]:
        """List services from registry."""
        return self.registry.list_services(*opts)
    
    def watch(self, *opts) -> Watcher:
        """Watch registry for changes."""
        return self.registry.watch(*opts)
    
    def string(self) -> str:
        """String representation."""
        return "cache"
    
    def stop(self) -> None:
        """Stop the cache."""
        with self._lock:
            if not self.exit.is_set():
                self.exit.set()


# Default TTL
DefaultTTL = 60.0  # 1 minute in seconds


def New(r: Registry, *opts: Option) -> Cache:
    """Create a new cache."""
    random.seed(int(time.time() * 1000000) % (2**32))
    
    options = Options(
        ttl=DefaultTTL,
        logger=get_default_logger()
    )
    
    for opt in opts:
        opt(options)
    
    return CacheImpl(r, options)


# Convenience function with Go-style naming
def new_cache(r: Registry, *opts: Option) -> Cache:
    """Create a new cache (Go-style naming)."""
    return New(r, *opts)