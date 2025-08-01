"""Selector module for py-micro.

This module provides service selection functionality for microservices,
including various selection strategies and filtering capabilities.

This implementation is 1:1 aligned with go-micro/selector.
"""

# Core interfaces and types
from .selector import (
    Selector,
    Options,
    SelectOptions,
    Option,
    SelectOption,
    Next,
    Filter,
    Strategy,
    ErrNotFound,
    ErrNoneAvailable,
    DefaultSelector
)

# Option functions
from .options import (
    with_registry,
    with_strategy,
    with_context,
    with_logger,
    with_select_context,
    with_select_strategy,
    with_filter,
    # Go-style aliases
    Registry,
    Strategy as StrategyOption,
    Context,
    Logger,
    WithContext,
    WithStrategy,
    WithFilter
)

# Strategies
from .strategy import (
    random_strategy,
    round_robin_strategy,
    # Go-style aliases
    Random,
    RoundRobin
)

# Filters
from .filter import (
    filter_endpoint,
    filter_label,
    filter_version,
    # Go-style aliases
    FilterEndpoint,
    FilterLabel,
    FilterVersion
)

# Default implementation
from .default import (
    RegistrySelector,
    new_selector,
    # Go-style aliases
    NewSelector
)

# Set the default selector
DefaultSelector = new_selector()

# Export all public interfaces
__all__ = [
    # Core interfaces
    "Selector",
    "Options",
    "SelectOptions",
    "Option",
    "SelectOption",
    "Next",
    "Filter",
    "Strategy",
    
    # Errors
    "ErrNotFound",
    "ErrNoneAvailable",
    
    # Default selector
    "DefaultSelector",
    
    # Option functions
    "with_registry",
    "with_strategy", 
    "with_context",
    "with_logger",
    "with_select_context",
    "with_select_strategy",
    "with_filter",
    "Registry",
    "StrategyOption",
    "Context",
    "Logger",
    "WithContext",
    "WithStrategy",
    "WithFilter",
    
    # Strategies
    "random_strategy",
    "round_robin_strategy",
    "Random",
    "RoundRobin",
    
    # Filters
    "filter_endpoint",
    "filter_label",
    "filter_version",
    "FilterEndpoint",
    "FilterLabel",
    "FilterVersion",
    
    # Default implementation
    "RegistrySelector",
    "new_selector",
    "NewSelector"
]
