import os
import socket
import threading
from abc import ABC, abstractmethod
from typing import List, Optional, Any
from dataclasses import dataclass, field
import ipaddress

import dns.message
import dns.rdatatype
import dns.rdataclass
import dns.rrset
import dns.rdata
import dns.name

from ...logger import logger

# Constants
DEFAULT_TTL = 120  # Default TTL value in returned DNS records in seconds


class Zone(ABC):
    """Zone is the interface used to integrate with the server and
    to serve records dynamically.
    """
    
    @abstractmethod
    def records(self, question: Any) -> List[Any]:
        """Records returns DNS records in response to a DNS question."""
        pass


@dataclass
class MDNSService(Zone):
    """MDNSService is used to export a named service by implementing a Zone."""
    instance: str  # Instance name (e.g. "hostService name")
    service: str   # Service name (e.g. "_http._tcp.")
    domain: str    # If blank, assumes "local"
    host_name: str # Host machine DNS name (e.g. "mymachine.net.")
    ips: List[str] = field(default_factory=list)  # IP addresses for the service's host
    txt: List[str] = field(default_factory=list)  # Service TXT records
    port: int = 0  # Service Port
    ttl: int = DEFAULT_TTL
    
    # Internal computed addresses
    service_addr: str = field(init=False)
    instance_addr: str = field(init=False)
    enum_addr: str = field(init=False)
    
    def __post_init__(self):
        """Initialize computed addresses after object creation."""
        self.service_addr = f"{trim_dot(self.service)}.{trim_dot(self.domain)}."
        self.instance_addr = f"{self.instance}.{trim_dot(self.service)}.{trim_dot(self.domain)}."
        self.enum_addr = f"_services._dns-sd._udp.{trim_dot(self.domain)}."


def validate_fqdn(s: str) -> None:
    """validateFQDN returns an error if the passed string is not a fully qualified
    domain name (more specifically, a hostname).
    """
    if len(s) == 0:
        raise ValueError("FQDN must not be blank")
    if s[-1] != '.':
        raise ValueError(f"FQDN must end in period: {s}")
    # TODO: Perform full validation


def new_mdns_service(
    instance: str,
    service: str,
    domain: str = "",
    host_name: str = "",
    port: int = 0,
    ips: Optional[List[str]] = None,
    txt: Optional[List[str]] = None
) -> MDNSService:
    """NewMDNSService returns a new instance of MDNSService.
    
    If domain, hostName, or ips is set to the zero value, then a default value
    will be inferred from the operating system.
    
    TODO: This interface may need to change to account for "unique
    record" conflict rules of the mDNS protocol. Upon startup, the server should
    check to ensure that the instance name does not conflict with other instance
    names, and, if required, select a new name. There may also be conflicting
    hostName A/AAAA records.
    """
    # Sanity check inputs
    if not instance:
        raise ValueError("missing service instance name")
    if not service:
        raise ValueError("missing service name")
    if port == 0:
        raise ValueError("missing service port")
    
    # Set default domain
    if not domain:
        domain = "local."
    validate_fqdn(domain)
    
    # Get host information if no host is specified
    if not host_name:
        try:
            host_name = socket.gethostname()
            host_name = f"{host_name}."
        except Exception as e:
            raise ValueError(f"could not determine host: {e}")
    validate_fqdn(host_name)
    
    # Get IPs if not provided
    if not ips:
        try:
            # Try to resolve the hostname
            hostname_to_resolve = trim_dot(host_name)
            try:
                # First try direct resolution
                addr_info = socket.getaddrinfo(hostname_to_resolve, None)
                ips = [info[4][0] for info in addr_info]
            except socket.gaierror:
                # Try appending the host domain suffix and lookup again
                # (required for Linux-based hosts)
                tmp_host_name = f"{host_name}{domain}"
                hostname_to_resolve = trim_dot(tmp_host_name)
                addr_info = socket.getaddrinfo(hostname_to_resolve, None)
                ips = [info[4][0] for info in addr_info]
        except Exception as e:
            raise ValueError(f"could not determine host IP addresses for {host_name}: {e}")
    
    # Validate IP addresses
    for ip in ips:
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            raise ValueError(f"invalid IP address in IPs list: {ip}")
    
    if txt is None:
        txt = []
    
    service_obj = MDNSService(
        instance=instance,
        service=service,
        domain=domain,
        host_name=host_name,
        port=port,
        ips=ips,
        txt=txt,
        ttl=DEFAULT_TTL
    )
    
    return service_obj


def trim_dot(s: str) -> str:
    """trimDot is used to trim the dots from the start or end of a string."""
    return s.strip('.')


# Implement the records method for MDNSService
def _mdns_service_records(self, question: Any) -> List[Any]:
    """Records returns DNS records in response to a DNS question."""
    if not hasattr(question, 'name') or not hasattr(question, 'qtype'):
        return []
    
    q_name = question.name if hasattr(question, 'name') else str(question.name)
    q_type = question.qtype if hasattr(question, 'qtype') else question.rdtype
    
    if q_name == self.enum_addr:
        return self._service_enum(question)
    elif q_name == self.service_addr:
        return self._service_records(question)
    elif q_name == self.instance_addr:
        return self._instance_records(question)
    elif q_name == self.host_name:
        if q_type == dns.rdatatype.A or q_type == dns.rdatatype.AAAA:
            return self._instance_records(question)
        return []
    else:
        return []


def _mdns_service_service_enum(self, question: Any) -> List[Any]:
    """serviceEnum handles service enumeration queries."""
    q_type = question.qtype if hasattr(question, 'qtype') else question.rdtype
    
    if q_type == dns.rdatatype.ANY or q_type == dns.rdatatype.PTR:
        # TODO: Create actual DNS PTR record
        # This is a placeholder implementation
        if hasattr(dns, 'rrset') and hasattr(dns.rrset, 'from_rdata'):
            # Create PTR record pointing to service address
            rr = {
                'name': question.name,
                'type': dns.rdatatype.PTR,
                'class': dns.rdataclass.INET,
                'ttl': self.ttl,
                'ptr': self.service_addr
            }
            return [rr]
        else:
            # Placeholder record
            return [{
                'name': question.name,
                'type': 'PTR',
                'class': 'IN',
                'ttl': self.ttl,
                'ptr': self.service_addr
            }]
    
    return []


def _mdns_service_service_records(self, question: Any) -> List[Any]:
    """serviceRecords is called when the query matches the service name."""
    q_type = question.qtype if hasattr(question, 'qtype') else question.rdtype
    
    if q_type == dns.rdatatype.ANY or q_type == dns.rdatatype.PTR:
        # Build a PTR response for the service
        if hasattr(dns, 'rrset') and hasattr(dns.rrset, 'from_rdata'):
            # Create PTR record pointing to instance address
            rr = {
                'name': question.name,
                'type': dns.rdatatype.PTR,
                'class': dns.rdataclass.INET,
                'ttl': self.ttl,
                'ptr': self.instance_addr
            }
            serv_rec = [rr]
        else:
            # Placeholder record
            serv_rec = [{
                'name': question.name,
                'type': 'PTR',
                'class': 'IN',
                'ttl': self.ttl,
                'ptr': self.instance_addr
            }]
        
        # Get the instance records
        inst_question = type('Question', (), {
            'name': self.instance_addr,
            'qtype': dns.rdatatype.ANY if hasattr(dns, 'rdatatype') else 'ANY'
        })()
        inst_recs = self._instance_records(inst_question)
        
        # Append the instance records
        serv_rec.extend(inst_recs)
        return serv_rec
    
    return []


def _mdns_service_instance_records(self, question: Any) -> List[Any]:
    """instanceRecords is called when the query matches the instance name."""
    q_type = question.qtype if hasattr(question, 'qtype') else question.rdtype
    records = []
    
    # Handle SRV record
    if q_type == dns.rdatatype.ANY or q_type == dns.rdatatype.SRV:
        if hasattr(dns, 'rrset') and hasattr(dns.rrset, 'from_rdata'):
            srv_rr = {
                'name': question.name,
                'type': dns.rdatatype.SRV,
                'class': dns.rdataclass.INET,
                'ttl': self.ttl,
                'priority': 10,
                'weight': 1,
                'port': self.port,
                'target': self.host_name
            }
            records.append(srv_rr)
        else:
            # Placeholder SRV record
            records.append({
                'name': question.name,
                'type': 'SRV',
                'class': 'IN',
                'ttl': self.ttl,
                'priority': 10,
                'weight': 1,
                'port': self.port,
                'target': self.host_name
            })
    
    # Handle TXT record
    if (q_type == dns.rdatatype.ANY or q_type == dns.rdatatype.TXT) and self.txt:
        if hasattr(dns, 'rrset') and hasattr(dns.rrset, 'from_rdata'):
            txt_rr = {
                'name': question.name,
                'type': dns.rdatatype.TXT,
                'class': dns.rdataclass.INET,
                'ttl': self.ttl,
                'strings': self.txt
            }
            records.append(txt_rr)
        else:
            # Placeholder TXT record
            records.append({
                'name': question.name,
                'type': 'TXT',
                'class': 'IN',
                'ttl': self.ttl,
                'strings': self.txt
            })
    
    # Handle A/AAAA records for the host
    if q_type == dns.rdatatype.ANY or q_type == dns.rdatatype.A or q_type == dns.rdatatype.AAAA:
        for ip in self.ips:
            try:
                ip_obj = ipaddress.ip_address(ip)
                if isinstance(ip_obj, ipaddress.IPv4Address) and (q_type == dns.rdatatype.ANY or q_type == dns.rdatatype.A):
                    if hasattr(dns, 'rrset') and hasattr(dns.rrset, 'from_rdata'):
                        a_rr = {
                            'name': self.host_name,
                            'type': dns.rdatatype.A,
                            'class': dns.rdataclass.INET,
                            'ttl': self.ttl,
                            'address': str(ip_obj)
                        }
                        records.append(a_rr)
                    else:
                        # Placeholder A record
                        records.append({
                            'name': self.host_name,
                            'type': 'A',
                            'class': 'IN',
                            'ttl': self.ttl,
                            'address': str(ip_obj)
                        })
                elif isinstance(ip_obj, ipaddress.IPv6Address) and (q_type == dns.rdatatype.ANY or q_type == dns.rdatatype.AAAA):
                    if hasattr(dns, 'rrset') and hasattr(dns.rrset, 'from_rdata'):
                        aaaa_rr = {
                            'name': self.host_name,
                            'type': dns.rdatatype.AAAA,
                            'class': dns.rdataclass.INET,
                            'ttl': self.ttl,
                            'address': str(ip_obj)
                        }
                        records.append(aaaa_rr)
                    else:
                        # Placeholder AAAA record
                        records.append({
                            'name': self.host_name,
                            'type': 'AAAA',
                            'class': 'IN',
                            'ttl': self.ttl,
                            'address': str(ip_obj)
                        })
            except ValueError:
                logger.error(f"Invalid IP address: {ip}")
                continue
    
    return records


# Monkey patch the methods to MDNSService class
MDNSService.records = _mdns_service_records
MDNSService._service_enum = _mdns_service_service_enum
MDNSService._service_records = _mdns_service_service_records
MDNSService._instance_records = _mdns_service_instance_records