"""Subscriber implementation.

This module provides subscriber functionality that matches go-micro's server/subscriber.go
Corresponds to go-micro/server/subscriber.go
"""

import inspect
from typing import Any, Callable, List, Optional, Type

from ..registry import registry
from .handler import SubscriberOptions


# Constants
SUB_SIG = "func(context.Context, interface{}) error"


class handler:
    """Handler struct.
    
    Corresponds to go-micro handler struct.
    """
    
    def __init__(self):
        self.req_type: Optional[Type] = None
        self.ctx_type: Optional[Type] = None
        self.method: Optional[Callable] = None


class subscriber:
    """Subscriber struct.
    
    Corresponds to go-micro subscriber struct.
    """
    
    def __init__(self):
        self.opts: SubscriberOptions = None
        self.typ: Type = None
        self.subscriber: Any = None
        self.rcvr: Any = None
        self.topic: str = ""
        self.handlers: List[handler] = []
        self.endpoints: List[registry.Endpoint] = []
    
    def Topic(self) -> str:
        """Get topic.
        
        Corresponds to (s *subscriber) Topic() string
        """
        return self.topic
    
    def Subscriber(self) -> Any:
        """Get subscriber.
        
        Corresponds to (s *subscriber) Subscriber() interface{}
        """
        return self.subscriber
    
    def Endpoints(self) -> List[registry.Endpoint]:
        """Get endpoints.
        
        Corresponds to (s *subscriber) Endpoints() []*registry.Endpoint
        """
        return self.endpoints
    
    def Options(self) -> SubscriberOptions:
        """Get options.
        
        Corresponds to (s *subscriber) Options() SubscriberOptions
        """
        return self.opts


def newSubscriber(topic: str, sub: Any, *opts) -> 'subscriber':
    """Create new subscriber.
    
    Corresponds to newSubscriber(topic string, sub interface{}, opts ...SubscriberOption) Subscriber
    """
    options = SubscriberOptions()
    options.AutoAck = True
    
    for o in opts:
        if callable(o):
            o(options)
    
    endpoints = []
    handlers = []
    
    # Check if sub is a function
    if callable(sub) and not hasattr(sub, '__self__'):
        h = handler()
        h.method = sub
        
        # Get function signature
        sig = inspect.signature(sub)
        params = list(sig.parameters.values())
        
        if len(params) == 1:
            h.req_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
        elif len(params) == 2:
            h.ctx_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
            h.req_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else Any
        
        handlers.append(h)
        
        endpoints.append(registry.Endpoint(
            Name="Func",
            Request=extractSubValue(sub),
            Metadata={
                "topic": topic,
                "subscriber": "true"
            }
        ))
    else:
        # Object with methods
        name = sub.__class__.__name__
        
        # Get all public methods
        for method_name in dir(sub):
            if method_name.startswith('_'):
                continue
            
            method_attr = getattr(sub, method_name)
            if not callable(method_attr):
                continue
            
            h = handler()
            h.method = method_attr
            
            # Get method signature
            sig = inspect.signature(method_attr)
            params = list(sig.parameters.values())
            
            # Remove 'self' parameter
            if params and params[0].name == 'self':
                params = params[1:]
            
            if len(params) == 1:
                h.req_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
            elif len(params) == 2:
                h.ctx_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
                h.req_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else Any
            
            handlers.append(h)
            
            endpoints.append(registry.Endpoint(
                Name=f"{name}.{method_name}",
                Request=extractSubValue(method_attr),
                Metadata={
                    "topic": topic,
                    "subscriber": "true"
                }
            ))
    
    s = subscriber()
    s.rcvr = sub
    s.typ = type(sub)
    s.topic = topic
    s.subscriber = sub
    s.handlers = handlers
    s.endpoints = endpoints
    s.opts = options
    
    return s


def validateSubscriber(sub: 'subscriber') -> Optional[Exception]:
    """Validate subscriber.
    
    Corresponds to validateSubscriber(sub Subscriber) error
    """
    try:
        typ = type(sub.Subscriber())
        
        if callable(sub.Subscriber()) and not hasattr(sub.Subscriber(), '__self__'):
            # Function subscriber
            name = "Func"
            sig = inspect.signature(sub.Subscriber())
            params = list(sig.parameters.values())
            
            if len(params) != 2:
                return Exception(f"subscriber {name} takes wrong number of args: {len(params)} required signature {SUB_SIG}")
            
            arg_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else Any
            
            if not isExportedOrBuiltinType(arg_type):
                return Exception(f"subscriber {name} argument type not exported: {arg_type}")
            
            if sig.return_annotation not in (None, type(None), inspect.Signature.empty, Exception):
                return Exception(f"subscriber {name} returns {sig.return_annotation} not error")
        else:
            # Object subscriber
            name = sub.Subscriber().__class__.__name__
            
            for method_name in dir(sub.Subscriber()):
                if method_name.startswith('_'):
                    continue
                
                method = getattr(sub.Subscriber(), method_name)
                if not callable(method):
                    continue
                
                sig = inspect.signature(method)
                params = list(sig.parameters.values())
                
                # Remove 'self' parameter
                if params and params[0].name == 'self':
                    params = params[1:]
                
                if len(params) != 2:
                    return Exception(f"subscriber {name}.{method_name} takes wrong number of args: {len(params)} required signature {SUB_SIG}")
                
                arg_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else Any
                
                if not isExportedOrBuiltinType(arg_type):
                    return Exception(f"{name} argument type not exported: {arg_type}")
                
                if sig.return_annotation not in (None, type(None), inspect.Signature.empty, Exception):
                    return Exception(f"subscriber {name}.{method_name} returns {sig.return_annotation} not error")
        
        return None
    except Exception as e:
        return e


def isExportedOrBuiltinType(t: Type) -> bool:
    """Check if type is exported or builtin.
    
    Corresponds to isExportedOrBuiltinType(t reflect.Type) bool
    """
    # In Python, we consider all types as exportable
    return True


def extractSubValue(method: Callable) -> Any:
    """Extract subscriber value.
    
    Corresponds to extractSubValue(typ reflect.Type)
    """
    # Placeholder implementation
    # This should be implemented based on the actual extractor logic
    return None