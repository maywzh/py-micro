
import os
import socket
from typing import Union, Callable, List, Tuple, Optional

def host_port(addr: str, port: Union[str, int]) -> str:
    """HostPort format addr and port suitable for dial.
    
    Args:
        addr: Host address
        port: Port number or string
        
    Returns:
        str: Formatted host:port string
    """
    host = addr
    if addr.count(':') > 0:
        host = f"[{addr}]"
    # when port is blank or 0, host is a queue name
    if isinstance(port, str) and not port:
        return host
    if isinstance(port, int) and port == 0 and not _is_ip(host):
        return host
    return f"{host}:{port}"

def _is_ip(host: str) -> bool:
    """Check if host is an IP address.
    
    Args:
        host: Host string to check
        
    Returns:
        bool: True if host is an IP address
    """
    try:
        # Remove brackets for IPv6
        clean_host = host.replace('[', '').replace(']', '')
        socket.inet_pton(socket.AF_INET, clean_host)
        return True
    except socket.error:
        try:
            socket.inet_pton(socket.AF_INET6, clean_host)
            return True
        except socket.error:
            return False

def listen(addr: str, fn: Callable[[str], socket.socket]) -> socket.socket:
    """Listen takes addr:portmin-portmax and binds to the first available port.
    
    Example: Listen("localhost:5000-6000", fn).
    
    Args:
        addr: Address string, may include port range
        fn: Function to create socket listener
        
    Returns:
        socket.socket: Created socket
        
    Raises:
        Exception: If unable to bind to any port in range
    """
    if addr.count(':') == 1 and '-' not in addr:
        return fn(addr)
    
    # host:port || host:min-max
    try:
        host, ports = addr.rsplit(':', 1)
    except ValueError:
        return fn(addr)
    
    # try to extract port range
    if '-' not in ports:
        return fn(addr)
    
    try:
        min_p, max_p = map(int, ports.split('-'))
    except ValueError:
        raise Exception("unable to extract port range")
    
    # range the ports
    last_err = None
    for port in range(min_p, max_p + 1):
        try:
            # try bind to host:port
            return fn(host_port(host, port))
        except Exception as e:
            last_err = e
            # hit max port
            if port == max_p:
                break
    
    # why are we here?
    raise Exception(f"unable to bind to {addr}") from last_err

def proxy(service: str, address: List[str]) -> Tuple[str, List[str], bool]:
    """Proxy returns the proxy and the address if it exists.
    
    Args:
        service: Service name
        address: List of addresses
        
    Returns:
        Tuple[str, List[str], bool]: (service, address, has_proxy)
    """
    has_proxy = False
    
    # get proxy. we parse out address if present
    prx = os.getenv("MICRO_PROXY")
    if prx:
        # default name
        if prx == "service":
            prx = "go.micro.proxy"
            address = []
        
        # check if its an address
        if ':' in prx:
            address = [prx]
        
        service = prx
        has_proxy = True
        return service, address, has_proxy
    
    prx = os.getenv("MICRO_NETWORK")
    if prx:
        # default name
        if prx == "service":
            prx = "go.micro.network"
        service = prx
        has_proxy = True
    
    prx = os.getenv("MICRO_NETWORK_ADDRESS")
    if prx:
        address = [prx]
        has_proxy = True
    
    return service, address, has_proxy


