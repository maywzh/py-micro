# Package consul options
# Corresponds to go-micro/registry/consul/options.go

from datetime import timedelta
from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass

from ..options import Options

# Define context keys to avoid collisions
CONSUL_CONNECT_KEY = "consul_connect"
CONSUL_CONFIG_KEY = "consul_config"
CONSUL_ALLOW_STALE_KEY = "consul_allow_stale"
CONSUL_QUERY_OPTIONS_KEY = "consul_query_options"
CONSUL_TCP_CHECK_KEY = "consul_tcp_check"
CONSUL_HTTP_CHECK_CONFIG_KEY = "consul_http_check_config"

@dataclass
class ConsulConfig:
    """Corresponds to consul.Config from hashicorp/consul/api"""
    address: str = "localhost:8500"
    scheme: str = "http"
    datacenter: str = ""
    token: str = ""
    timeout: int = 30
    tls_config: Optional[Dict[str, Any]] = None

@dataclass
class ConsulQueryOptions:
    """Corresponds to consul.QueryOptions from hashicorp/consul/api"""
    datacenter: str = ""
    allow_stale: bool = True
    require_consistent: bool = False
    use_cache: bool = False
    max_age: Optional[timedelta] = None
    stale_if_error: Optional[timedelta] = None
    wait_index: int = 0
    wait_time: Optional[timedelta] = None
    token: str = ""
    near: str = ""
    node_meta: Optional[Dict[str, str]] = None
    relay_factor: int = 0
    local_only: bool = False
    connect: bool = False
    filter: str = ""

@dataclass
class ConsulAgentServiceCheck:
    """Corresponds to consul.AgentServiceCheck from hashicorp/consul/api"""
    check_id: str = ""
    name: str = ""
    args: Optional[list] = None
    docker_container_id: str = ""
    shell: str = ""
    http: str = ""
    header: Optional[Dict[str, list]] = None
    method: str = ""
    body: str = ""
    tcp: str = ""
    interval: str = ""
    timeout: str = ""
    ttl: str = ""
    grpc: str = ""
    grpc_use_tls: bool = False
    alias_node: str = ""
    alias_service: str = ""
    notes: str = ""
    status: str = ""
    success_before_passing: int = 0
    failures_before_critical: int = 0
    deregister_critical_service_after: str = ""
    output_max_size: int = 0

class ConsulOptions:
    """Consul-specific options for registry"""
    
    @staticmethod
    def connect() -> Callable[[Options], None]:
        """Corresponds to go-micro Connect() registry.Option
        
        Connect specifies services should be registered as Consul Connect services.
        """
        def option_func(opts: Options) -> None:
            if opts.context is None:
                opts.context = {}
            opts.context[CONSUL_CONNECT_KEY] = True
        
        return option_func
    
    @staticmethod
    def config(config: ConsulConfig) -> Callable[[Options], None]:
        """Corresponds to go-micro Config(c *consul.Config) registry.Option"""
        def option_func(opts: Options) -> None:
            if opts.context is None:
                opts.context = {}
            opts.context[CONSUL_CONFIG_KEY] = config
        
        return option_func
    
    @staticmethod
    def allow_stale(allow: bool) -> Callable[[Options], None]:
        """Corresponds to go-micro AllowStale(v bool) registry.Option
        
        AllowStale sets whether any Consul server (non-leader) can service
        a read. This allows for lower latency and higher throughput
        at the cost of potentially stale data.
        Works similar to Consul DNS Config option.
        Defaults to true.
        """
        def option_func(opts: Options) -> None:
            if opts.context is None:
                opts.context = {}
            opts.context[CONSUL_ALLOW_STALE_KEY] = allow
        
        return option_func
    
    @staticmethod
    def query_options(query_opts: ConsulQueryOptions) -> Callable[[Options], None]:
        """Corresponds to go-micro QueryOptions(q *consul.QueryOptions) registry.Option
        
        QueryOptions specifies the QueryOptions to be used when calling Consul.
        """
        def option_func(opts: Options) -> None:
            if query_opts is None:
                return
            if opts.context is None:
                opts.context = {}
            opts.context[CONSUL_QUERY_OPTIONS_KEY] = query_opts
        
        return option_func
    
    @staticmethod
    def tcp_check(interval: timedelta) -> Callable[[Options], None]:
        """Corresponds to go-micro TCPCheck(t time.Duration) registry.Option
        
        TCPCheck will tell the service provider to check the service address
        and port every `interval`. It will enabled only if `interval` is greater than 0.
        See `TCP + Interval` for more information.
        """
        def option_func(opts: Options) -> None:
            if interval <= timedelta(0):
                return
            if opts.context is None:
                opts.context = {}
            opts.context[CONSUL_TCP_CHECK_KEY] = interval
        
        return option_func
    
    @staticmethod
    def http_check(protocol: str, port: str, http_endpoint: str, 
                   interval: timedelta, timeout: timedelta) -> Callable[[Options], None]:
        """Corresponds to go-micro HTTPCheck function
        
        HTTPCheck will tell the service provider to invoke the health check endpoint
        with an interval and timeout. It will be enabled only if interval and
        timeout are greater than 0.
        See `HTTP + Interval` for more information.
        """
        def option_func(opts: Options) -> None:
            if interval <= timedelta(0) or timeout <= timedelta(0):
                return
            if opts.context is None:
                opts.context = {}
            
            check = ConsulAgentServiceCheck(
                http=f"{protocol}://{{host}}:{port}{http_endpoint}",
                interval=f"{int(interval.total_seconds())}s",
                timeout=f"{int(timeout.total_seconds())}s"
            )
            opts.context[CONSUL_HTTP_CHECK_CONFIG_KEY] = check
        
        return option_func

# Convenience functions that match go-micro naming
def Connect() -> Callable[[Options], None]:
    """Connect specifies services should be registered as Consul Connect services."""
    return ConsulOptions.connect()

def Config(config: ConsulConfig) -> Callable[[Options], None]:
    """Config sets the consul configuration."""
    return ConsulOptions.config(config)

def AllowStale(allow: bool) -> Callable[[Options], None]:
    """AllowStale sets whether any Consul server (non-leader) can service a read."""
    return ConsulOptions.allow_stale(allow)

def QueryOptions(query_opts: ConsulQueryOptions) -> Callable[[Options], None]:
    """QueryOptions specifies the QueryOptions to be used when calling Consul."""
    return ConsulOptions.query_options(query_opts)

def TCPCheck(interval: timedelta) -> Callable[[Options], None]:
    """TCPCheck will tell the service provider to check the service address and port."""
    return ConsulOptions.tcp_check(interval)

def HTTPCheck(protocol: str, port: str, http_endpoint: str, 
              interval: timedelta, timeout: timedelta) -> Callable[[Options], None]:
    """HTTPCheck will tell the service provider to invoke the health check endpoint."""
    return ConsulOptions.http_check(protocol, port, http_endpoint, interval, timeout)