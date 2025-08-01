"""
Registry option types and functions.

This file corresponds to the go-micro registry/options.go implementation.
"""

from datetime import timedelta
from typing import Dict, List, Any, Optional, Callable, TypeVar, cast

# Import types from types module
from .types import (
    Node, Endpoint, record, node,
    Options, RegisterOptions, WatchOptions, DeregisterOptions, GetOptions, ListOptions,
    Option, RegisterOption, WatchOption, DeregisterOption, GetOption, ListOption
)

# Will be imported from registry.go.py - avoiding circular imports
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .registry import Service
else:
    Service = object  # Placeholder


T = TypeVar('T')


def new_options(*opts: Option) -> Options:
    """Create new options with defaults and apply provided options."""
    from ..logger.logger import _default_logger as default_logger
    
    options = Options(
        context={},
        logger=default_logger,
    )

    for o in opts:
        o(options)

    return options


# Addrs is the registry addresses to use.
def addrs(*addrs_list: str) -> Option:
    """Set registry addresses."""
    def apply_addrs(o: Options) -> None:
        o.addrs = list(addrs_list)
    return apply_addrs


def timeout(t: timedelta) -> Option:
    """Set registry timeout."""
    def apply_timeout(o: Options) -> None:
        o.timeout = t
    return apply_timeout


# Secure communication with the registry.
def secure(b: bool = True) -> Option:
    """Set secure communication with the registry."""
    def apply_secure(o: Options) -> None:
        o.secure = b
    return apply_secure


# Specify TLS Config.
def tls_config(t: Dict[str, Any]) -> Option:
    """Set TLS configuration."""
    def apply_tls_config(o: Options) -> None:
        o.tls_config = t
    return apply_tls_config


def register_ttl(t: timedelta) -> RegisterOption:
    """Set registration TTL."""
    def apply_ttl(o: RegisterOptions) -> None:
        o.ttl = t
    return apply_ttl


def register_context(ctx: Dict[str, Any]) -> RegisterOption:
    """Set register context."""
    def apply_ctx(o: RegisterOptions) -> None:
        o.context.update(ctx)
    return apply_ctx


# Watch a service.
def watch_service(name: str) -> WatchOption:
    """Set service to watch."""
    def apply_service(o: WatchOptions) -> None:
        o.service = name
    return apply_service


def watch_context(ctx: Dict[str, Any]) -> WatchOption:
    """Set watch context."""
    def apply_ctx(o: WatchOptions) -> None:
        o.context.update(ctx)
    return apply_ctx


def deregister_context(ctx: Dict[str, Any]) -> DeregisterOption:
    """Set deregister context."""
    def apply_ctx(o: DeregisterOptions) -> None:
        o.context.update(ctx)
    return apply_ctx


def get_context(ctx: Dict[str, Any]) -> GetOption:
    """Set get context."""
    def apply_ctx(o: GetOptions) -> None:
        o.context.update(ctx)
    return apply_ctx


def list_context(ctx: Dict[str, Any]) -> ListOption:
    """Set list context."""
    def apply_ctx(o: ListOptions) -> None:
        o.context.update(ctx)
    return apply_ctx


class servicesKey:
    """Key for services in context."""
    pass


def get_service_records(ctx: Dict[str, Any]) -> Dict[str, Dict[str, record]]:
    """
    Get service records from context.
    
    This corresponds to getServiceRecords in go-micro.
    """
    # Import serviceToRecord here to avoid circular import
    from .memory import service_to_record
    
    # Get services from context
    mem_services = ctx.get(servicesKey(), {})
    if not mem_services:
        return {}
    
    # Handle type conversion from Any to Dict[str, List[Service]]
    mem_services = cast(Dict[str, List['Service']], mem_services)
    
    # Create record map
    services: Dict[str, Dict[str, record]] = {}
    
    for name, svc_list in mem_services.items():
        if name not in services:
            services[name] = {}
        
        # Go through every version of the service
        for s in svc_list:
            services[s.name][s.version] = service_to_record(s, timedelta(seconds=0))
    
    return services


# Services is an option that preloads service data.
def services(s: Dict[str, List['Service']]) -> Option:
    """Preload service data in options context."""
    def apply_services(o: Options) -> None:
        o.context[servicesKey()] = s
    return apply_services


# Logger sets the underline logger.
def logger(l: Any) -> Option:
    """Set logger."""
    def apply_logger(o: Options) -> None:
        o.logger = l
    return apply_logger