"""MDNS registry module for py-micro.

This module provides multicast DNS-based service discovery functionality.
"""

from .mdns_registry import (
    MDNSRegistry,
    new_mdns_registry,
    NewMDNSRegistry,
    MDNSTxt,
    MDNSEntry,
    MDNSServiceEntry,
    MDNSWatcher,
    encode_txt,
    decode_txt,
    MDNS_DOMAIN
)

__all__ = [
    'MDNSRegistry',
    'new_mdns_registry', 
    'NewMDNSRegistry',
    'MDNSTxt',
    'MDNSEntry',
    'MDNSServiceEntry',
    'MDNSWatcher',
    'encode_txt',
    'decode_txt',
    'MDNS_DOMAIN'
]