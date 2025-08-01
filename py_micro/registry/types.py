"""Registry types and data structures.

This module contains all the core types used by the registry package,
separated to avoid circular import issues.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import IntEnum
from typing import List, Dict, Any, Optional, Callable, TypeVar


class Value:
    """Value represents an RPC parameter value."""
    
    def __init__(
        self,
        name: str = "",
        type: str = "",
        values: List["Value"] = None
    ):
        """Initialize a new Value."""
        self.name = name
        self.type = type
        self.values = values or []


class Endpoint:
    """Endpoint represents a service method/endpoint."""
    
    def __init__(
        self,
        name: str = "",
        request: Optional[Value] = None,
        response: Optional[Value] = None,
        metadata: Dict[str, str] = None
    ):
        """Initialize a new Endpoint."""
        self.name = name
        self.request = request
        self.response = response
        self.metadata = metadata or {}


class Node:
    """Node represents service node info."""
    
    def __init__(
        self,
        id: str = "",
        address: str = "",
        metadata: Dict[str, str] = None
    ):
        """Initialize a new Node."""
        self.id = id
        self.address = address
        self.metadata = metadata or {}


class Service:
    """Service represents service registration info."""
    
    def __init__(
        self,
        name: str = "",
        version: str = "",
        metadata: Dict[str, str] = None,
        endpoints: List[Endpoint] = None,
        nodes: List[Node] = None
    ):
        """Initialize a new Service."""
        self.name = name
        self.version = version
        self.metadata = metadata or {}
        self.endpoints = endpoints or []
        self.nodes = nodes or []


class EventType(IntEnum):
    """EventType defines registry event type."""
    
    # Create is emitted when a new service is registered.
    Create = 0
    # Delete is emitted when an existing service is deregistered.
    Delete = 1
    # Update is emitted when an existing service is updated.
    Update = 2
    
    def string(self) -> str:
        """Returns human readable event type."""
        if self == EventType.Create:
            return "create"
        elif self == EventType.Delete:
            return "delete"
        elif self == EventType.Update:
            return "update"
        else:
            return "unknown"


class Event:
    """Event is registry event."""
    
    def __init__(
        self,
        timestamp: datetime = None,
        service: Optional[Service] = None,
        id: str = "",
        event_type: EventType = None
    ):
        """Initialize a new Event."""
        self.timestamp = timestamp or datetime.now()
        self.service = service
        self.id = id
        self.type = event_type or EventType.Create


class Result:
    """Result is returned by a call to next() on the watcher.
    
    Actions can be create, update, delete.
    """
    
    def __init__(self, service: Optional[Service] = None, action: str = ""):
        """Initialize a new Result."""
        self.service = service
        self.action = action


# Options data classes
@dataclass
class Options:
    """Registry options."""
    logger: Any = None  # Logger instance
    context: Dict[str, Any] = field(default_factory=dict)
    tls_config: Optional[Dict[str, Any]] = None
    addrs: List[str] = field(default_factory=list)
    timeout: Optional[timedelta] = None
    secure: bool = False


@dataclass
class RegisterOptions:
    """Options for service registration."""
    context: Dict[str, Any] = field(default_factory=dict)
    ttl: Optional[timedelta] = None


@dataclass
class WatchOptions:
    """Options for watching services."""
    context: Dict[str, Any] = field(default_factory=dict)
    # Specify a service to watch
    # If blank, the watch is for all services
    service: str = ""


@dataclass
class DeregisterOptions:
    """Options for service deregistration."""
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GetOptions:
    """Options for getting services."""
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ListOptions:
    """Options for listing services."""
    context: Dict[str, Any] = field(default_factory=dict)


# Internal record types for memory registry
@dataclass
class record:
    """Record structure for service storage."""
    name: str = ""
    version: str = ""
    metadata: Dict[str, str] = field(default_factory=dict)
    nodes: Dict[str, 'node'] = field(default_factory=dict)
    endpoints: List[Endpoint] = field(default_factory=list)


@dataclass
class node:
    """Node record with TTL tracking."""
    last_seen: float = 0.0
    node: Optional[Node] = None
    ttl: timedelta = field(default_factory=lambda: timedelta(seconds=0))


# Type variables and option function types
T = TypeVar('T')

# Option type definitions
Option = Callable[[Options], None]
RegisterOption = Callable[[RegisterOptions], None]
WatchOption = Callable[[WatchOptions], None]
DeregisterOption = Callable[[DeregisterOptions], None]
GetOption = Callable[[GetOptions], None]
ListOption = Callable[[ListOptions], None]


# Error constants
class Errors:
    """Registry error constants."""
    # Not found error when get_service is called.
    ErrNotFound = Exception("service not found")
    # Watcher stopped error when watcher is stopped.
    ErrWatcherStopped = Exception("watcher stopped")


# Abstract base classes
class Watcher(ABC):
    """Watcher is an interface that returns updates about services within the registry."""
    
    @abstractmethod
    async def next(self) -> Optional[Result]:
        """Next is a blocking call that returns the next result."""
        pass
    
    @abstractmethod
    async def stop(self) -> None:
        """Stop watching for changes."""
        pass


class Registry(ABC):
    """The registry provides an interface for service discovery
    and an abstraction over varying implementations
    {consul, etcd, zookeeper, ...}.
    """
    
    @abstractmethod
    async def init(self, **kwargs) -> None:
        """Initialize the registry with options."""
        pass
    
    @abstractmethod
    async def options(self) -> Dict[str, Any]:
        """Returns the registry options."""
        pass
    
    @abstractmethod
    async def register(self, service: Service, **kwargs) -> None:
        """Register a service."""
        pass
    
    @abstractmethod
    async def deregister(self, service: Service, **kwargs) -> None:
        """Deregister a service."""
        pass
    
    @abstractmethod
    async def get_service(self, name: str, **kwargs) -> List[Service]:
        """Get a service by name."""
        pass
    
    @abstractmethod
    async def list_services(self, **kwargs) -> List[Service]:
        """List all services."""
        pass
    
    @abstractmethod
    async def watch(self, **kwargs) -> Watcher:
        """Watch service changes."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return the name of the registry."""
        pass