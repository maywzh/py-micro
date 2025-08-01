from typing import Optional

from py_micro.registry.types import Registry
from py_micro.registry import DefaultRegistry


class Options:
    """Options for HTTP utilities."""
    
    def __init__(self, registry=None):
        self.registry = registry or DefaultRegistry


def with_registry(registry) -> callable:
    """WithRegistry sets the registry option.
    
    Args:
        registry: Registry instance
        
    Returns:
        callable: Option function
    """
    def option(options: Options):
        options.registry = registry
    return option