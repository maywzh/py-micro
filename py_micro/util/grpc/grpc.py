
from typing import Tuple, Optional
import grpc

def service_method(m: str) -> Tuple[str, str, Optional[Exception]]:
    """ServiceMethod converts a gRPC method to a Go method.
    
    Input:
    Foo.Bar, /Foo/Bar, /package.Foo/Bar, /a.package.Foo/Bar
    Output:
    [Foo, Bar].
    
    Args:
        m: Method name string
        
    Returns:
        Tuple[str, str, Optional[Exception]]: (service, method, error)
    """
    if not m:
        return "", "", ValueError(f"malformed method name: '{m}'")
    
    # grpc method
    if m[0] == '/':
        # [ , Foo, Bar]
        # [ , package.Foo, Bar]
        # [ , a.package.Foo, Bar]
        parts = m.split('/')
        if len(parts) != 3 or not parts[1] or not parts[2]:
            return "", "", ValueError(f"malformed method name: '{m}'")
        service_parts = parts[1].split('.')
        return service_parts[-1], parts[2], None
    
    # non grpc method
    parts = m.split('.')
    
    # expect [Foo, Bar]
    if len(parts) != 2:
        return "", "", ValueError(f"malformed method name: '{m}'")
    
    return parts[0], parts[1], None

def service_from_method(m: str) -> str:
    """ServiceFromMethod returns the service.
    
    /service.Foo/Bar => service.
    
    Args:
        m: Method name string
        
    Returns:
        str: Service name
    """
    if not m or m[0] != '/':
        return m
    parts = m.split('/')
    if len(parts) < 3:
        return m
    service_parts = parts[1].split('.')
    return '.'.join(service_parts[:-1])


