"""Broker options and configuration for py-micro."""

from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from .broker import Handler


@dataclass
class Options:
    """Broker options corresponding to go-micro's Options struct."""
    # Codec for message marshaling/unmarshaling
    codec: Optional[Any] = None
    
    # Logger is the underlying logger
    logger: Optional[Any] = None
    
    # Registry used for clustering
    registry: Optional[Any] = None
    
    # Other options for implementations of the interface
    # can be stored in a context
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Handler executed when error happens in broker message processing
    error_handler: Optional[Handler] = None
    
    # TLS configuration
    tls_config: Optional[Dict[str, Any]] = None
    
    # Broker addresses
    addrs: List[str] = field(default_factory=list)
    
    # Secure connection flag
    secure: bool = False


@dataclass
class PublishOptions:
    """Options for publishing messages."""
    # Other options for implementations of the interface
    # can be stored in a context
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SubscribeOptions:
    """Options for subscribing to topics."""
    # Other options for implementations of the interface
    # can be stored in a context
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Subscribers with the same queue name
    # will create a shared subscription where each
    # receives a subset of messages.
    queue: str = ""
    
    # AutoAck defaults to true. When a handler returns
    # with a nil error the message is acked.
    auto_ack: bool = True


# Option functions corresponding to go-micro's option functions

def new_options(*opts: Callable[[Options], None]) -> Options:
    """Create new Options with given option functions."""
    options = Options()
    for opt in opts:
        opt(options)
    return options


def new_subscribe_options(*opts: Callable[[SubscribeOptions], None]) -> SubscribeOptions:
    """Create new SubscribeOptions with given option functions."""
    options = SubscribeOptions()
    for opt in opts:
        opt(options)
    return options


# Option functions

def addrs(*addrs: str) -> Callable[[Options], None]:
    """Set broker addresses."""
    def _addrs(o: Options) -> None:
        o.addrs = list(addrs)
    return _addrs


def codec(c: Any) -> Callable[[Options], None]:
    """Set codec for message marshaling."""
    def _codec(o: Options) -> None:
        o.codec = c
    return _codec


def disable_auto_ack() -> Callable[[SubscribeOptions], None]:
    """Disable auto acknowledgment."""
    def _disable_auto_ack(o: SubscribeOptions) -> None:
        o.auto_ack = False
    return _disable_auto_ack


def error_handler(h: Handler) -> Callable[[Options], None]:
    """Set error handler."""
    def _error_handler(o: Options) -> None:
        o.error_handler = h
    return _error_handler


def queue(name: str) -> Callable[[SubscribeOptions], None]:
    """Set queue name for subscription."""
    def _queue(o: SubscribeOptions) -> None:
        o.queue = name
    return _queue


def registry(r: Any) -> Callable[[Options], None]:
    """Set registry for clustering."""
    def _registry(o: Options) -> None:
        o.registry = r
    return _registry


def secure(b: bool) -> Callable[[Options], None]:
    """Set secure connection flag."""
    def _secure(o: Options) -> None:
        o.secure = b
    return _secure


def tls_config(t: Dict[str, Any]) -> Callable[[Options], None]:
    """Set TLS configuration."""
    def _tls_config(o: Options) -> None:
        o.tls_config = t
    return _tls_config


def logger(l: Any) -> Callable[[Options], None]:
    """Set logger."""
    def _logger(o: Options) -> None:
        o.logger = l
    return _logger


def publish_context(ctx: Dict[str, Any]) -> Callable[[PublishOptions], None]:
    """Set publish context."""
    def _publish_context(o: PublishOptions) -> None:
        o.context = ctx
    return _publish_context


def subscribe_context(ctx: Dict[str, Any]) -> Callable[[SubscribeOptions], None]:
    """Set subscribe context."""
    def _subscribe_context(o: SubscribeOptions) -> None:
        o.context = ctx
    return _subscribe_context