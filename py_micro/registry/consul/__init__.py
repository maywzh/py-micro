"""
Consul registry package for py-micro.
Provides an implementation of the Registry interface using Consul.
"""

from .consul import ConsulRegistry, NewConsulRegistry
from .options import (
    ConsulOptions,
    ConsulConfig,
    ConsulQueryOptions,
    ConsulAgentServiceCheck,
    Connect,
    Config,
    AllowStale,
    QueryOptions,
    TCPCheck,
    HTTPCheck,
    CONSUL_CONNECT_KEY,
    CONSUL_CONFIG_KEY,
    CONSUL_ALLOW_STALE_KEY,
    CONSUL_QUERY_OPTIONS_KEY,
    CONSUL_TCP_CHECK_KEY,
    CONSUL_HTTP_CHECK_CONFIG_KEY
)
from .encoding import (
    encode,
    decode,
    encode_endpoints,
    decode_endpoints,
    encode_metadata,
    decode_metadata,
    encode_version,
    decode_version
)
from .watcher import ConsulWatcher, new_consul_watcher

__all__ = [
    # Main registry class
    'ConsulRegistry',
    'NewConsulRegistry',
    
    # Options
    'ConsulOptions',
    'ConsulConfig',
    'ConsulQueryOptions',
    'ConsulAgentServiceCheck',
    'Connect',
    'Config',
    'AllowStale',
    'QueryOptions',
    'TCPCheck',
    'HTTPCheck',
    
    # Context keys
    'CONSUL_CONNECT_KEY',
    'CONSUL_CONFIG_KEY',
    'CONSUL_ALLOW_STALE_KEY',
    'CONSUL_QUERY_OPTIONS_KEY',
    'CONSUL_TCP_CHECK_KEY',
    'CONSUL_HTTP_CHECK_CONFIG_KEY',
    
    # Encoding functions
    'encode',
    'decode',
    'encode_endpoints',
    'decode_endpoints',
    'encode_metadata',
    'decode_metadata',
    'encode_version',
    'decode_version',
    
    # Watcher
    'ConsulWatcher',
    'new_consul_watcher'
]