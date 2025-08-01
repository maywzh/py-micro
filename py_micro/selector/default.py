"""Default selector implementation using registry and cache."""

import threading
import time
from typing import List, Optional, Any

from ..registry import Registry, Service, Node
from ..registry.cache import Cache, new_cache, with_ttl
from ..logger import Logger, get_default_logger
from .selector import (
    Selector, Options, SelectOptions, Option, SelectOption, Next, Strategy,
    ErrNotFound, ErrNoneAvailable
)
from .strategy import random_strategy


class RegistrySelector(Selector):
    """RegistrySelector is the default selector implementation using registry and cache."""
    
    def __init__(self, opts: Options):
        self.so = opts
        self.rc: Optional[Cache] = None
        self.mu = threading.RLock()
        
        # Initialize cache if registry is provided
        if self.so.registry:
            self.rc = self._new_cache()
    
    def _new_cache(self) -> Cache:
        """Create a new cache instance."""
        opts = []
        
        if self.so.context:
            # Check for selector_ttl in context
            ttl = getattr(self.so.context, 'selector_ttl', None)
            if ttl:
                opts.append(with_ttl(ttl))
        
        return new_cache(self.so.registry, *opts)
    
    def init(self, *opts: Option) -> Optional[Exception]:
        """Initialize the selector with options."""
        try:
            for opt in opts:
                opt(self.so)
            
            # Reinitialize cache if registry changed
            if self.so.registry:
                self.rc = self._new_cache()
            
            return None
        except Exception as e:
            return e
    
    def options(self) -> Options:
        """Return the selector options."""
        return self.so
    
    def select(self, service: str, *opts: SelectOption) -> tuple[Optional[Next], Optional[Exception]]:
        """Select a route from the pool using the strategy."""
        try:
            # Build select options
            so_opts = SelectOptions()
            for opt in opts:
                opt(so_opts)
            
            # Get services from cache/registry
            if self.rc:
                services, err = self.rc.get_service(service)
                if err:
                    return None, err
            else:
                return None, Exception("no registry configured")
            
            if not services:
                return None, ErrNotFound(f"service {service} not found")
            
            # Apply filters
            if so_opts.filters:
                for f in so_opts.filters:
                    services = f(services)
            
            if not services:
                return None, ErrNoneAvailable(f"no services available for {service}")
            
            # Apply strategy
            strategy = so_opts.strategy or self.so.strategy or random_strategy
            next_func = strategy(services)
            
            return next_func, None
            
        except Exception as e:
            return None, e
    
    def mark(self, service: str, node: Node, err: Optional[Exception]) -> None:
        """Mark sets the success/error against a node.
        
        Note: This is a placeholder implementation.
        In a full implementation, this would track node health/performance.
        """
        # TODO: Implement node marking logic
        # This could involve:
        # - Tracking error rates per node
        # - Implementing circuit breaker patterns
        # - Adjusting node weights based on performance
        pass
    
    def reset(self, service: str) -> None:
        """Reset the cache for a service."""
        if self.rc:
            # TODO: Implement cache reset for specific service
            # This would involve clearing cached data for the service
            pass
    
    def close(self) -> Optional[Exception]:
        """Close the selector and cleanup resources."""
        try:
            if self.rc:
                self.rc.stop()
            return None
        except Exception as e:
            return e
    
    def string(self) -> str:
        """String returns the name of the selector."""
        return "registry"


def new_selector(*opts: Option) -> Selector:
    """NewSelector returns a new default selector.
    
    Args:
        opts: Options to configure the selector
        
    Returns:
        New selector instance
    """
    options = Options(
        logger=get_default_logger()
    )
    
    for opt in opts:
        opt(options)
    
    return RegistrySelector(options)


# Aliases for Go-style naming
NewSelector = new_selector