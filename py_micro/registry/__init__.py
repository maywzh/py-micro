"""Registry module for py-micro."""

# Import all types from types module
from .types import (
    # Core types
    Service, Node, Endpoint, Value, Errors,
    Registry, Watcher, Result, EventType, Event,
    # Options types
    Options, RegisterOptions, WatchOptions, DeregisterOptions, GetOptions, ListOptions,
    Option, RegisterOption, WatchOption, DeregisterOption, GetOption, ListOption,
    record, node
)

# Import convenience functions from registry
from .registry import (
    register, deregister, get_service, list_services, watch, string,
    get_default_registry, set_default_registry
)

# Import option functions
from .options import (
    # Option functions
    new_options,
    addrs as with_addrs,
    timeout as with_timeout,
    secure as with_secure,
    tls_config as with_tls_config,
    register_ttl as with_register_ttl,
    register_context as with_register_context,
    watch_service as with_watch_service,
    watch_context as with_watch_context,
    deregister_context as with_deregister_context,
    get_context as with_get_context,
    list_context as with_list_context,
    services,
    logger,
    get_service_records,
)

# Import memory registry implementation
from .memory import (
    MemoryRegistry,
    new_memory_registry,
)

from .memory_watcher import (
    MemoryWatcher,
)

from .memory import (
    service_to_record,
    record_to_service,
)


# Import additional registry implementations
from .consul import ConsulRegistry
from .mdns import MDNSRegistry, new_mdns_registry
from .cache import Cache, new_cache, WithTTL, WithLogger

def New(registry_type: str = "memory", **kwargs) -> Registry:
    """Create a new registry instance."""
    if registry_type == "memory":
        return new_memory_registry(**kwargs)
    elif registry_type == "mdns" and new_mdns_registry is not None:
        return new_mdns_registry(**kwargs)
    else:
        raise ValueError(f"Unknown registry type: {registry_type}")


# Set default registry
from .registry import DefaultRegistry
from .memory import new_memory_registry
# DefaultRegistry is normally set to MDNSRegistry, but fall back to memory for now
# Note: DefaultRegistry initialization is delayed to avoid event loop issues
if DefaultRegistry is None:
    DefaultRegistry = None  # Will be initialized when first accessed

# Export all public symbols
__all__ = [
    # Core registry interfaces and models
    "New",
    "Service",
    "Node",
    "Endpoint",
    "Value",
    "Errors",
    "Registry",
    "Watcher",
    "Result",
    "EventType",
    "Event",
    
    # Registry options
    "Options",
    "RegisterOptions",
    "DeregisterOptions",
    "GetOptions",
    "ListOptions",
    "WatchOptions",
    "with_register_context",
    "with_register_domain",
    "with_deregister_context",
    "with_deregister_domain",
    "with_get_context",
    "with_get_domain",
    "with_list_context",
    "with_list_domain",
    "with_watch_context",
    "with_watch_domain",
    "with_watch_service",
    "with_context",
    "with_timeout",
    "with_retry",
    "with_secure",
    "with_tls_config",
    "with_auth",
    "with_addrs",
    
    # Memory registry implementation
    "MemoryRegistry",
    "MemoryWatcher",
    "new_memory_registry",
    "service_to_record",
    "record_to_service",
    
    # Registry factory
    "RegistryFactory",
    "get_default_registry",
    "set_default_registry",
    "set_default_registry_type",
    "close_default_registry",
    "init",
    "options",
    "register",
    "deregister",
    "get_service",
    "list_services",
    "watch",
    "string",
    
    # Context management
    "RegistryKey",
    "from_context",
    "new_context",
    "set_registry",
    "get_registry",
    "clear_registry",
    "set_options",
    "get_options",
    "clear_options",
    "set_register_options",
    "get_register_options",
    "clear_register_options",
    "set_deregister_options",
    "get_deregister_options",
    "clear_deregister_options",
    "set_get_options",
    "get_get_options",
    "clear_get_options",
    "set_list_options",
    "get_list_options",
    "clear_list_options",
    "set_watch_options",
    "get_watch_options",
    "clear_watch_options",
    "set_service",
    "get_context_service",
    "clear_service",
    "set_services",
    "get_services",
    "clear_services",
    "set_watcher",
    "get_watcher",
    "clear_watcher",
    "set_domain",
    "get_domain",
    "clear_domain",
    "set_namespace",
    "get_namespace",
    "clear_namespace",
    "set_metadata",
    "get_metadata",
    "clear_metadata",
    "set_context",
    "get_context",
    "clear_context",
    "RegistryContext",
    "with_registry",
    "ContextualRegistry",
    "contextual_registry",
    
    # External registry implementations
    "ConsulRegistry",
    "MDNSRegistry",
    "new_mdns_registry",
    
    # Cache registry
    "Cache",
    "new_cache",
    "WithTTL",
    "WithLogger",
]