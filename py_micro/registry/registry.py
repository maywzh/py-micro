"""
Package registry is an interface for service discovery.

This file corresponds to the go-micro registry/registry.go implementation.
"""

from typing import List

# Import all types from types module
from .types import (
    Service, Node, Endpoint, Value,
    Registry, Watcher, Errors,
    Options, RegisterOptions, WatchOptions, DeregisterOptions, GetOptions, ListOptions,
    Option, RegisterOption, WatchOption, DeregisterOption, GetOption, ListOption
)


# Convenience functions that use the default registry

async def register(service: Service, **kwargs) -> None:
    """Register a service node. Additionally supply options such as TTL."""
    return await get_default_registry().register(service, **kwargs)


async def deregister(service: Service, **kwargs) -> None:
    """Deregister a service node."""
    return await get_default_registry().deregister(service, **kwargs)


async def get_service(name: str, **kwargs) -> List[Service]:
    """Retrieve a service. A list is returned since we separate Name/Version."""
    return await get_default_registry().get_service(name, **kwargs)


async def list_services(**kwargs) -> List[Service]:
    """List the services."""
    return await get_default_registry().list_services(**kwargs)


async def watch(**kwargs) -> Watcher:
    """Watch returns a watcher which allows you to track updates to the registry."""
    return await get_default_registry().watch(**kwargs)


def string() -> str:
    """Returns the string name of the registry."""
    return get_default_registry().string()


# Default registry instance - uses lazy initialization
_default_registry = None


def get_default_registry() -> Registry:
    """Get the default registry instance, creating it if necessary."""
    global _default_registry
    if _default_registry is None:
        # Import here to avoid circular imports
        from .memory import new_memory_registry
        _default_registry = new_memory_registry()
    return _default_registry


def set_default_registry(registry: Registry) -> None:
    """Set the default registry instance."""
    global _default_registry
    _default_registry = registry


# Backward compatibility - will be deprecated
DefaultRegistry = None