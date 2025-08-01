"""gRPC server handler implementation."""

import inspect
from typing import Any, List, Dict, Optional

from ...registry import Endpoint
from ...server import Handler, HandlerOptions, HandlerOption
from .extractor import extract_endpoint


class RpcHandler(Handler):
    """RPC handler implementation for gRPC server."""
    
    def __init__(self, name: str, handler: Any, endpoints: List[Endpoint], opts: HandlerOptions):
        self._name = name
        self._handler = handler
        self._endpoints = endpoints
        self._opts = opts
    
    def name(self) -> str:
        """Return handler name."""
        return self._name
    
    def handler(self) -> Any:
        """Return handler instance."""
        return self._handler
    
    def endpoints(self) -> List[Endpoint]:
        """Return handler endpoints."""
        return self._endpoints
    
    def options(self) -> HandlerOptions:
        """Return handler options."""
        return self._opts


def new_rpc_handler(handler: Any, *opts: HandlerOption) -> Handler:
    """Create new RPC handler."""
    options = HandlerOptions(
        metadata={}
    )
    
    # Apply options
    for opt in opts:
        opt(options)
    
    # Get handler type and name
    handler_type = type(handler)
    name = handler_type.__name__
    
    endpoints = []
    
    # Extract endpoints from handler methods
    for method_name in dir(handler):
        if method_name.startswith('_'):
            continue
        
        method = getattr(handler, method_name)
        if not callable(method):
            continue
        
        # Extract endpoint
        endpoint = extract_endpoint(method)
        if endpoint is not None:
            endpoint.name = f"{name}.{endpoint.name}"
            
            # Apply metadata from options
            if endpoint.name in options.metadata:
                for k, v in options.metadata[endpoint.name].items():
                    if endpoint.metadata is None:
                        endpoint.metadata = {}
                    endpoint.metadata[k] = v
            
            endpoints.append(endpoint)
    
    return RpcHandler(
        name=name,
        handler=handler,
        endpoints=endpoints,
        opts=options
    )


# Go-style aliases
rpcHandler = RpcHandler
newRpcHandler = new_rpc_handler