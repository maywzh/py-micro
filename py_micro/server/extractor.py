import inspect
from typing import Optional, Any, get_type_hints, get_origin, get_args
from ..registry import Value, Endpoint

def extractValue(v: type, d: int) -> Optional[Value]:
    """Extract value from type."""
    if d == 3:
        return None
    if v is None:
        return None
    
    # Handle Optional/Union types (equivalent to Go pointers)
    origin = get_origin(v)
    if origin is not None:
        args = get_args(v)
        if origin is type(None) or (hasattr(origin, '__name__') and 'Union' in origin.__name__):
            # Get the non-None type
            for arg in args:
                if arg is not type(None):
                    v = arg
                    break
    
    arg = Value(
        name=getattr(v, '__name__', ''),
        type=getattr(v, '__name__', '')
    )
    
    # Handle different types
    if hasattr(v, '__annotations__'):  # Struct-like (dataclass, etc.)
        annotations = getattr(v, '__annotations__', {})
        for field_name, field_type in annotations.items():
            if field_name.startswith('_'):
                continue
            
            val = extractValue(field_type, d + 1)
            if val is None:
                continue
            
            # Check for field metadata (similar to JSON tags)
            field_info = getattr(v, '__dataclass_fields__', {}).get(field_name)
            if field_info and hasattr(field_info, 'metadata'):
                json_tag = field_info.metadata.get('json')
                if json_tag:
                    parts = json_tag.split(',')
                    if parts[0] == '-' or parts[0] == 'omitempty':
                        continue
                    val.name = parts[0]
                else:
                    val.name = field_name
            else:
                val.name = field_name
            
            # If there's no name default it
            if not val.name:
                val.name = field_name
            
            # Still no name then continue
            if not val.name:
                continue
            
            if arg.values is None:
                arg.values = []
            arg.values.append(val)
    
    elif origin is list:  # Slice equivalent
        args = get_args(v)
        if args:
            elem_type = args[0]
            # Handle pointer to element
            elem_origin = get_origin(elem_type)
            if elem_origin is not None:
                elem_args = get_args(elem_type)
                if elem_args and elem_args[0] is not type(None):
                    elem_type = elem_args[0]
            arg.type = f"[]{getattr(elem_type, '__name__', '')}"
    
    return arg

def extractEndpoint(method) -> Optional[Endpoint]:
    """Extract endpoint from method."""
    if not callable(method):
        return None
    
    # Skip private methods (equivalent to PkgPath check)
    if getattr(method, '__name__', '').startswith('_'):
        return None
    
    # Get method signature
    sig = inspect.signature(method)
    params = list(sig.parameters.values())
    
    req_type = None
    rsp_type = None
    stream = False
    
    # Determine request and response types based on parameter count
    num_params = len(params)
    if num_params == 3:
        req_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else None
        rsp_type = params[2].annotation if params[2].annotation != inspect.Parameter.empty else None
    elif num_params == 4:
        req_type = params[2].annotation if params[2].annotation != inspect.Parameter.empty else None
        rsp_type = params[3].annotation if params[3].annotation != inspect.Parameter.empty else None
    else:
        return None
    
    # Check if we're dealing with a stream
    if rsp_type:
        rsp_origin = get_origin(rsp_type)
        if callable(rsp_type) or rsp_origin is not None:
            stream = True
    
    request = extractValue(req_type, 0) if req_type else None
    response = extractValue(rsp_type, 0) if rsp_type else None
    
    ep = Endpoint(
        name=getattr(method, '__name__', ''),
        request=request,
        response=response,
        metadata={}
    )
    
    # Set endpoint metadata for stream
    if stream:
        ep.metadata = {
            "stream": str(stream)
        }
    
    return ep

def extractSubValue(typ) -> Optional[Value]:
    """Extract subscriber value from type."""
    if not callable(typ):
        return None
    
    sig = inspect.signature(typ)
    params = list(sig.parameters.values())
    
    req_type = None
    num_params = len(params)
    
    if num_params == 1:
        req_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else None
    elif num_params == 2:
        req_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else None
    elif num_params == 3:
        req_type = params[2].annotation if params[2].annotation != inspect.Parameter.empty else None
    else:
        return None
    
    return extractValue(req_type, 0) if req_type else None