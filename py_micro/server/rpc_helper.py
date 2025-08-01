"""RPC Helper utilities for py-micro server.

This module provides helper methods for rpcServer that align with
go-micro/server/rpc_helper.go for 1:1 compatibility.
"""

import threading
from typing import Optional, Dict, Any

from ..codec import NewCodec
from ..registry import Service
from .options import Options


# Default codecs mapping (placeholder - should be populated from actual codec implementations)
DefaultCodecs: Dict[str, NewCodec] = {}


class RpcServerHelper:
    """Helper methods for rpcServer that mirror go-micro's rpc_helper.go."""
    
    def __init__(self):
        """Initialize helper with thread locks."""
        self._lock = threading.RLock()
        self._registered = False
        self._started = False
        self._wg: Optional[threading.Event] = None
        self._opts: Optional[Options] = None
        self._rsvc: Optional[Service] = None
    
    def set_registered(self, b: bool) -> None:
        """Set the service as registered safely.
        
        Args:
            b: Registration status
        """
        with self._lock:
            self._registered = b
    
    def is_registered(self) -> bool:
        """Check if the service has already been registered.
        
        Returns:
            True if registered, False otherwise
        """
        with self._lock:
            return self._registered
    
    def set_started(self, b: bool) -> None:
        """Set started state safely.
        
        Args:
            b: Started status
        """
        with self._lock:
            self._started = b
    
    def is_started(self) -> bool:
        """Check if the service has already been started.
        
        Returns:
            True if started, False otherwise
        """
        with self._lock:
            return self._started
    
    def set_wg(self, wg: Optional[threading.Event]) -> None:
        """Set the wait group safely.
        
        Args:
            wg: Wait group (using threading.Event as Python equivalent)
        """
        with self._lock:
            self._wg = wg
    
    def get_wg(self) -> Optional[threading.Event]:
        """Get the global wait group safely.
        
        Returns:
            Wait group
        """
        with self._lock:
            return self._wg
    
    def set_opts_addr(self, addr: str) -> None:
        """Set the address in the service options safely.
        
        Args:
            addr: Address to set
        """
        with self._lock:
            if self._opts:
                self._opts.address = addr
    
    def get_cached_service(self) -> Optional[Service]:
        """Get cached service safely.
        
        Returns:
            Cached service
        """
        with self._lock:
            return self._rsvc
    
    def set_cached_service(self, service: Service) -> None:
        """Set cached service safely.
        
        Args:
            service: Service to cache
        """
        with self._lock:
            self._rsvc = service
    
    def options(self) -> Optional[Options]:
        """Get server options safely.
        
        Returns:
            Server options
        """
        with self._lock:
            return self._opts
    
    def set_options(self, opts: Options) -> None:
        """Set server options safely.
        
        Args:
            opts: Server options
        """
        with self._lock:
            self._opts = opts
    
    def swap_addr(self, config: Options, addr: str) -> str:
        """Swap the address found in the config and the transport address.
        
        Args:
            config: Configuration options
            addr: New address
            
        Returns:
            Previous address
        """
        with self._lock:
            if self._opts:
                old_addr = self._opts.address
                self._opts.address = addr
                return old_addr
            return ""
    
    def new_codec(self, content_type: str) -> Optional[NewCodec]:
        """Create a new codec for the given content type.
        
        Args:
            content_type: Content type string
            
        Returns:
            New codec function or None if unsupported
            
        Raises:
            ValueError: If content type is unsupported
        """
        # Check server-specific codecs first
        if self._opts and hasattr(self._opts, 'codecs'):
            if content_type in self._opts.codecs:
                return self._opts.codecs[content_type]
        
        # Check default codecs
        if content_type in DefaultCodecs:
            return DefaultCodecs[content_type]
        
        raise ValueError(f"unsupported Content-Type: {content_type}")