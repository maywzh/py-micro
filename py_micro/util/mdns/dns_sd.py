from typing import List, Any, Optional
from dataclasses import dataclass

import dns.message
import dns.rdatatype
import dns.rdataclass
import dns.rrset
import dns.rdata
import dns.name

from .zone import MDNSService, Zone, DEFAULT_TTL


@dataclass
class DNSSDService(Zone):
    """DNSSDService is a service that complies with the DNS-SD (RFC 6762) and MDNS
    (RFC 6762) specs for local, multicast-DNS-based discovery.
    
    DNSSDService implements the Zone interface and wraps an MDNSService instance.
    To deploy an mDNS service that is compliant with DNS-SD, it's recommended to
    register only the wrapped instance with the server.
    
    Example usage:
    
        service = DNSSDService(
            mdns_service=MDNSService(
                instance="My Foobar Service",
                service="_foobar._tcp",
                domain="local.",
                host_name="myhost.local.",
                port=8000,
                ips=["192.168.1.100"]
            )
        )
        server = Server.new_server(Config(zone=service))
        # ... use server
        server.shutdown()
    """
    mdns_service: MDNSService
    
    def records(self, question: Any) -> List[Any]:
        """Records returns DNS records in response to a DNS question.
        
        This function returns the DNS response of the underlying MDNSService
        instance. It also returns a PTR record for a request for
        "_services._dns-sd._udp.<Domain>", as described in section 9 of RFC 6763
        ("Service Type Enumeration"), to allow browsing of the underlying MDNSService
        instance.
        """
        recs = []
        
        # Check if this is a meta-query for service type enumeration
        q_name = question.name if hasattr(question, 'name') else str(question.name)
        meta_query_name = f"_services._dns-sd._udp.{self.mdns_service.domain}."
        
        if q_name == meta_query_name:
            recs = self._dnssd_meta_query_records(question)
        
        # Append the records from the underlying MDNSService
        mdns_recs = self.mdns_service.records(question)
        recs.extend(mdns_recs)
        
        return recs
    
    def _dnssd_meta_query_records(self, question: Any) -> List[Any]:
        """dnssdMetaQueryRecords returns the DNS records in response to a "meta-query"
        issued to browse for DNS-SD services, as per section 9. of RFC6763.
        
        A meta-query has a name of the form "_services._dns-sd._udp.<Domain>" where
        Domain is a fully-qualified domain, such as "local.".
        """
        # Intended behavior, as described in the RFC:
        #     ...it may be useful for network administrators to find the list of
        #     advertised service types on the network, even if those Service Names
        #     are just opaque identifiers and not particularly informative in
        #     isolation.
        #
        #     For this purpose, a special meta-query is defined. A DNS query for PTR
        #     records with the name "_services._dns-sd._udp.<Domain>" yields a set of
        #     PTR records, where the rdata of each PTR record is the two-label
        #     <Service> name, plus the same domain, e.g., "_http._tcp.<Domain>".
        #     Including the domain in the PTR rdata allows for slightly better name
        #     compression in Unicast DNS responses, but only the first two labels are
        #     relevant for the purposes of service type enumeration. These two-label
        #     service types can then be used to construct subsequent Service Instance
        #     Enumeration PTR queries, in this <Domain> or others, to discover
        #     instances of that service type.
        
        if hasattr(dns, 'rrset') and hasattr(dns.rrset, 'from_rdata'):
            # Create PTR record pointing to service address
            ptr_record = {
                'name': question.name,
                'type': dns.rdatatype.PTR,
                'class': dns.rdataclass.INET,
                'ttl': DEFAULT_TTL,
                'ptr': self.mdns_service.service_addr
            }
            return [ptr_record]
        else:
            # Placeholder PTR record
            return [{
                'name': question.name,
                'type': 'PTR',
                'class': 'IN',
                'ttl': DEFAULT_TTL,
                'ptr': self.mdns_service.service_addr
            }]
    
    # TODO: Add announcement method when it's added to the Zone interface
    # def announcement(self) -> List[Any]:
    #     """Announcement returns DNS records that should be broadcast during the initial
    #     availability of the service, as described in section 8.3 of RFC 6762.
    #     """
    #     return self.mdns_service.announcement()