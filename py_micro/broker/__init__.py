"""Broker module for py-micro.

This module provides message broker functionality for asynchronous messaging.
"""

from .broker import (
    Broker,
    Message,
    Event,
    Handler,
    AsyncHandler,
    Subscriber,
    Publication,
    Options,
    PublishOptions,
    SubscribeOptions,
    Option,
    PublishOption,
    SubscribeOption,
    new_options,
    new_publish_options,
    new_subscribe_options,
    addrs,
    codec,
    disable_auto_ack,
    error_handler,
    queue,
    registry,
    secure,
    tls_config,
    logger,
    subscribe_context,
    publish_context,
    default_broker,
    init,
    connect,
    disconnect,
    publish,
    subscribe,
    string,
)
from .memory import MemoryBroker, new_memory_broker
from .http import HttpBroker, new_http_broker, NewHttpBroker
from .nats import NATSBroker, new_nats_broker
from .rabbitmq import RabbitMQBroker, new_rabbitmq_broker

# Set default broker to HTTP broker (corresponding to go-micro's DefaultBroker)
from .broker import set_default_broker
# Create default HTTP broker instance, matching go-micro's DefaultBroker = NewHttpBroker()
default_broker = new_http_broker()
set_default_broker(default_broker)


def New(broker_type: str = "memory", **kwargs) -> Broker:
    """Create a new broker instance.
    
    Args:
        broker_type: Type of broker ("memory", "http", "nats", "rabbitmq")
        **kwargs: Additional arguments for broker initialization
        
    Returns:
        Broker instance
    """
    if broker_type == "memory":
        return new_memory_broker(**kwargs)
    elif broker_type == "http":
        return new_http_broker(**kwargs)
    elif broker_type == "nats":
        return new_nats_broker(**kwargs)
    elif broker_type == "rabbitmq":
        return new_rabbitmq_broker(**kwargs)
    else:
        raise ValueError(f"Unknown broker type: {broker_type}")


# Factory function corresponding to go-micro's NewHttpBroker
def NewHttpBroker(*opts: Option) -> HttpBroker:
    """Create a new HTTP broker (corresponding to go-micro's NewHttpBroker)."""
    return new_http_broker(*opts)





__all__ = [
    # Core interfaces
    "Broker",
    "Message",
    "Event",
    "Handler",
    "AsyncHandler",
    "Subscriber",
    "Publication",
    
    # Options
    "Options",
    "PublishOptions",
    "SubscribeOptions",
    "Option",
    "PublishOption",
    "SubscribeOption",
    
    # Option constructors
    "new_options",
    "new_publish_options",
    "new_subscribe_options",
    
    # Option functions
    "addrs",
    "codec",
    "disable_auto_ack",
    "error_handler",
    "queue",
    "registry",
    "secure",
    "tls_config",
    "logger",
    "subscribe_context",
    "publish_context",
    
    # Broker implementations
    "MemoryBroker",
    "HTTPBroker",
    "NATSBroker",
    "RabbitMQBroker",
    
    # Factory functions
    "new_memory_broker",
    "new_http_broker",
    "new_nats_broker",
    "new_rabbitmq_broker",
    "New",
    "NewHttpBroker",
    
    # Default broker and global functions
    "default_broker",
    "init",
    "connect",
    "disconnect",
    "publish",
    "subscribe",
    "string",
]
