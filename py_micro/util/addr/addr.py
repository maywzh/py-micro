
import ipaddress
import netifaces as ni
from typing import List, Tuple, Optional

class ErrIPNotFound(Exception):
    """no IP address found, and explicit IP not provided"""
    pass

def split_host_port(addr: str) -> Tuple[str, Optional[str]]:
    if addr.startswith('['):
        end = addr.rfind(']')
        if end == -1:
            return addr, None
        host = addr[1:end]
        if len(addr) > end + 1 and addr[end + 1] == ':':
            port = addr[end + 2:]
        else:
            port = None
    else:
        parts = addr.rsplit(':', 1)
        if len(parts) == 2:
            host, port = parts
        else:
            host = addr
            port = None
    return host, port

def is_local(addr: str) -> bool:
    host, _ = split_host_port(addr)
    if host == "localhost":
        return True
    for ip in ips():
        if host == ip:
            return True
    return False

def extract(addr: str) -> Tuple[str, Optional[Exception]]:
    """Extract returns a valid IP address. If the address provided is a valid
    address, it will be returned directly. Otherwise, the available interfaces
    will be iterated over to find an IP address, preferably private.
    
    Returns:
        Tuple[str, Optional[Exception]]: (ip_address, error)
    """
    if addr and addr not in ("0.0.0.0", "[::]" , "::"):
        return addr, None

    addrs = []
    lo_addrs = []

    try:
        ifaces = ni.interfaces()
    except Exception as e:
        return "", Exception(f"failed to get interfaces: {e}")

    for iface in ifaces:
        try:
            iface_addrs = ni.ifaddresses(iface).get(ni.AF_INET, []) + ni.ifaddresses(iface).get(ni.AF_INET6, [])
            is_loopback = 'lo' in iface.lower()
            if is_loopback:
                lo_addrs.extend(iface_addrs)
                continue
            addrs.extend(iface_addrs)
        except Exception:
            # ignore error, interface can disappear from system
            continue

    addrs.extend(lo_addrs)

    ip = find_ip(addrs)
    if not ip:
        return "", ErrIPNotFound()
    return ip, None

def ips() -> List[str]:
    """IPs returns all available interface IP addresses."""
    try:
        ifaces = ni.interfaces()
    except Exception:
        return []
    
    ip_addrs = []
    for i in ifaces:
        try:
            for family in (ni.AF_INET, ni.AF_INET6):
                for a in ni.ifaddresses(i).get(family, []):
                    ip = a['addr'].split('%')[0]
                    ip_addrs.append(ip)
        except Exception:
            continue
    return ip_addrs

def find_ip(addresses: List[dict]) -> Optional[str]:
    public_ip = None
    local_ip = None
    for raw_addr in addresses:
        ip_str = raw_addr['addr'].split('%')[0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if ip.is_loopback:
            if not local_ip:
                local_ip = ip_str
            continue
        if not ip.is_private:
            if not public_ip:
                public_ip = ip_str
            continue
        return ip_str
    if public_ip:
        return public_ip
    if local_ip:
        return local_ip
    return None

