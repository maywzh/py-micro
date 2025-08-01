"""RPC Handler implementation for py-micro server.

This module provides RPC handler capabilities that align with
go-micro/server/rpc_handler.go for 1:1 compatibility.
"""

import inspect
from typing import Any, Dict, List, Optional

from ..registry import Endpoint
from .handler import Handler, HandlerOptions, HandlerOption
from .extractor import extract_endpoint


class RpcHandler(Handler):
    """RPC handler implementation that mirrors go-micro's RpcHandler."""
    
    def __init__(self, handler: Any, opts: HandlerOptions, name: str, endpoints: List[Endpoint]):
        """Initialize RPC handler.
        
        Args:
            handler: The handler instance
            opts: Handler options
            name: Handler name
            endpoints: List of endpoints
        """
        self._handler = handler
        self._opts = opts
        self._name = name
        self._endpoints = endpoints
    
    def name(self) -> str:
        """Get handler name.
        
        Returns:
            Handler name
        """
        return self._name
    
    def handler(self) -> Any:
        """Get handler instance.
        
        Returns:
            Handler instance
        """
        return self._handler
    
    def endpoints(self) -> List[Endpoint]:
        """Get handler endpoints.
        
        Returns:
            List of endpoints
        """
        return self._endpoints
    
    def options(self) -> HandlerOptions:
        """Get handler options.
        
        Returns:
            Handler options
        """
        return self._opts


def new_rpc_handler(handler: Any, *opts: HandlerOption) -> Handler:
    """Create a new RPC handler.
    
    Args:
        handler: The handler instance
        *opts: Handler options
        
    Returns:
        New RPC handler instance
    """
    options = HandlerOptions(
        metadata={}
    )
    
    for opt in opts:
        opt(options)
    
    # Get handler type and value
    handler_type = type(handler)
    name = handler_type.__name__
    
    endpoints = []
    
    # Extract endpoints from handler methods
    for method_name in dir(handler):
        if not method_name.startswith('_'):
            method = getattr(handler, method_name)
            if callable(method):
                endpoint = extract_endpoint(method)
                if endpoint:
                    endpoint.name = f"{name}.{endpoint.name}"
                    
                    # Apply metadata from options
                    if endpoint.name in options.metadata:
                        for k, v in options.metadata[endpoint.name].items():
                            endpoint.metadata[k] = v
                    
                    endpoints.append(endpoint)
    
    return RpcHandler(
        handler=handler,
        opts=options,
        name=name,
        endpoints=endpoints
    )