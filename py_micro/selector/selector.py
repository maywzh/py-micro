"""Selector interface and core types."""

import abc
from typing import List, Optional, Callable, Any
from dataclasses import dataclass

from ..registry import Registry, Service, Node
from ..logger import Logger


# Error definitions
class ErrNotFound(Exception):
    """Error when service not found."""
    pass


class ErrNoneAvailable(Exception):
    """Error when no services available."""
    pass


# Type definitions
Next = Callable[[], Optional[Node]]
"""Next returns the next node from the pool."""

Filter = Callable[[List[Service]], List[Service]]
"""Filter is used to filter a service during the selection process."""

Strategy = Callable[[List[Service]], Next]
"""Strategy is a selection strategy e.g random, round robin."""


@dataclass
class Options:
    """Options for selector."""
    registry: Optional[Registry] = None
    strategy: Optional[Strategy] = None
    context: Optional[Any] = None
    logger: Optional[Logger] = None


@dataclass
class SelectOptions:
    """Options for select operation."""
    context: Optional[Any] = None
    strategy: Optional[Strategy] = None
    filters: Optional[List[Filter]] = None


# Option function types
Option = Callable[[Options], None]
SelectOption = Callable[[SelectOptions], None]


class Selector(abc.ABC):
    """Selector builds on the registry as a mechanism to pick nodes and mark their status.
    
    This allows host pools and other things to be built using various algorithms.
    """
    
    @abc.abstractmethod
    def init(self, *opts: Option) -> Optional[Exception]:
        """Initialize the selector with options."""
        pass
    
    @abc.abstractmethod
    def options(self) -> Options:
        """Return the selector options."""
        pass
    
    @abc.abstractmethod
    def select(self, service: str, *opts: SelectOption) -> tuple[Optional[Next], Optional[Exception]]:
        """Select a route from the pool using the strategy.
        
        Args:
            service: Service name to select from
            opts: Select options
            
        Returns:
            Tuple of (Next function, error)
        """
        pass
    
    @abc.abstractmethod
    def mark(self, service: str, node: Node, err: Optional[Exception]) -> None:
        """Mark sets the success/error against a node.
        
        Args:
            service: Service name
            node: Node to mark
            err: Error if any, None for success
        """
        pass
    
    @abc.abstractmethod
    def reset(self, service: str) -> None:
        """Reset the cache for a service.
        
        Args:
            service: Service name to reset
        """
        pass
    
    @abc.abstractmethod
    def close(self) -> Optional[Exception]:
        """Close the selector and cleanup resources."""
        pass
    
    @abc.abstractmethod
    def string(self) -> str:
        """String returns the name of the selector."""
        pass


# Default selector variable (will be set by default implementation)
DefaultSelector: Optional[Selector] = None