"""gRPC server reflection extractor utilities."""

import inspect
from typing import Any, Dict, List, Optional, Type, get_type_hints, get_origin, get_args
from dataclasses import fields, is_dataclass

from ...registry import Value, Endpoint


def extract_value(v: Type, d: int = 0) -> Optional[Value]:
    """Extract registry value from type."""
    if d == 3:  # Prevent infinite recursion
        return None
    if v is None:
        return None
    
    # Handle Optional types (Union[T, None])
    origin = get_origin(v)
    if origin is not None:
        args = get_args(v)
        if origin is type(Optional[int]):
            # Handle Optional[T] -> T
            non_none_args = [arg for arg in args if arg is not type(None)]
            if non_none_args:
                v = non_none_args[0]
        elif origin is list:
            # Handle List[T]
            if args:
                elem_type = args[0]
                arg = Value(
                    name=getattr(v, '__name__', str(v)),
                    type=f"[]{getattr(elem_type, '__name__', str(elem_type))}"
                )
                return arg
        elif origin is dict:
            # Handle Dict[K, V]
            arg = Value(
                name=getattr(v, '__name__', str(v)),
                type="map"
            )
            return arg
    
    # Get type name
    type_name = getattr(v, '__name__', str(v))
    
    arg = Value(
        name=type_name,
        type=type_name
    )
    
    # Handle dataclass
    if is_dataclass(v):
        for field in fields(v):
            if field.name.startswith('_'):
                continue
            
            val = extract_value(field.type, d + 1)
            if val is None:
                continue
            
            # Use field name
            val.name = field.name
            
            if arg.values is None:
                arg.values = []
            arg.values.append(val)
    
    # Handle regular class with annotations
    elif hasattr(v, '__annotations__'):
        try:
            type_hints = get_type_hints(v)
            for field_name, field_type in type_hints.items():
                if field_name.startswith('_'):
                    continue
                
                val = extract_value(field_type, d + 1)
                if val is None:
                    continue
                
                val.name = field_name
                
                if arg.values is None:
                    arg.values = []
                arg.values.append(val)
        except (NameError, AttributeError):
            # Skip if type hints can't be resolved
            pass
    
    return arg


def extract_endpoint(method: Any) -> Optional[Endpoint]:
    """Extract registry endpoint from method."""
    if not callable(method):
        return None
    
    # Skip private methods
    if hasattr(method, '__name__') and method.__name__.startswith('_'):
        return None
    
    try:
        sig = inspect.signature(method)
        params = list(sig.parameters.values())
        
        # Skip 'self' parameter
        if params and params[0].name == 'self':
            params = params[1:]
        
        req_type = None
        rsp_type = None
        stream = False
        
        # Determine request and response types based on parameter count
        if len(params) == 2:
            # method(request, response)
            req_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else None
            rsp_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else None
        elif len(params) == 3:
            # method(context, request, response)
            req_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else None
            rsp_type = params[2].annotation if params[2].annotation != inspect.Parameter.empty else None
        else:
            return None
        
        # Check if it's a streaming method
        if rsp_type and hasattr(rsp_type, '__origin__'):
            origin = get_origin(rsp_type)
            if origin and 'Iterator' in str(origin) or 'Generator' in str(origin):
                stream = True
        
        # Extract request and response values
        request = extract_value(req_type) if req_type else None
        response = extract_value(rsp_type) if rsp_type else None
        
        metadata = {}
        if stream:
            metadata["stream"] = str(stream).lower()
        
        ep = Endpoint(
            name=getattr(method, '__name__', 'unknown'),
            request=request,
            response=response,
            metadata=metadata
        )
        
        return ep
    
    except (ValueError, TypeError):
        return None


def extract_sub_value(typ: Type) -> Optional[Value]:
    """Extract sub value from type."""
    if not callable(typ):
        return None
    
    try:
        sig = inspect.signature(typ)
        params = list(sig.parameters.values())
        
        req_type = None
        
        if len(params) == 1:
            req_type = params[0].annotation
        elif len(params) == 2:
            req_type = params[1].annotation
        elif len(params) == 3:
            req_type = params[2].annotation
        else:
            return None
        
        if req_type == inspect.Parameter.empty:
            return None
        
        return extract_value(req_type, 0)
    
    except (ValueError, TypeError):
        return None


# Go-style aliases
extractValue = extract_value
extractEndpoint = extract_endpoint
extractSubValue = extract_sub_value