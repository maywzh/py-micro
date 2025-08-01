# Service module - matches go-micro/service
# Provides the main service interface and implementation

from .options import (
    Options,
    Option,
    new_options,
    # Core component options
    broker,
    cache,
    cmd,
    client,
    context,
    handle,
    handle_signal,
    profile,
    server,
    store,
    registry,
    tracer,
    auth,
    config,
    selector,
    transport,
    # Convenience options
    address,
    name,
    version,
    metadata,
    flags,
    action,
    register_ttl,
    register_interval,
    wrap_client,
    wrap_call,
    wrap_handler,
    wrap_subscriber,
    add_listen_option,
    # Before and After functions
    before_start,
    before_stop,
    after_start,
    after_stop,
    logger,
)

from .service import (
    Service,
    new,
    # Legacy compatibility
    RpcService,
    new_service,
)

# Main exports - matches go-micro/service exports
__all__ = [
    # Core interfaces and functions
    "Service",
    "new",
    "Options",
    "Option",
    "new_options",
    
    # Core component options
    "broker",
    "cache",
    "cmd",
    "client",
    "context",
    "handle",
    "handle_signal",
    "profile",
    "server",
    "store",
    "registry",
    "tracer",
    "auth",
    "config",
    "selector",
    "transport",
    
    # Convenience options
    "address",
    "name",
    "version",
    "metadata",
    "flags",
    "action",
    "register_ttl",
    "register_interval",
    "wrap_client",
    "wrap_call",
    "wrap_handler",
    "wrap_subscriber",
    "add_listen_option",
    
    # Before and After functions
    "before_start",
    "before_stop",
    "after_start",
    "after_stop",
    "logger",
    
    # Legacy compatibility
    "RpcService",
    "new_service",
]
