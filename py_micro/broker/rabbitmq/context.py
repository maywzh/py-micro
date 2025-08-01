"""RabbitMQ context management module.

This module provides context management functionality for RabbitMQ broker options.
Corresponds to go-micro/broker/rabbitmq/context.go
"""

from typing import Any, Callable, Optional
from contextvars import ContextVar

# Import broker and server types
from ...broker import SubscribeOptions, Options, PublishOptions
from ...server import SubscriberOptions


# Type aliases for option functions
SubscribeOption = Callable[[SubscribeOptions], None]
BrokerOption = Callable[[Options], None]
ServerSubscriberOption = Callable[[SubscriberOptions], None]
PublishOption = Callable[[PublishOptions], None]


def set_subscribe_option(key: Any, value: Any) -> SubscribeOption:
    """Return a function to setup a context with given value for subscribe options.
    
    Args:
        key: Context key
        value: Context value
        
    Returns:
        SubscribeOption: Function to set the context value
    """
    def option_func(options: SubscribeOptions) -> None:
        if options.context is None:
            options.context = {}
        options.context[key] = value
    
    return option_func


def set_broker_option(key: Any, value: Any) -> BrokerOption:
    """Return a function to setup a context with given value for broker options.
    
    Args:
        key: Context key
        value: Context value
        
    Returns:
        BrokerOption: Function to set the context value
    """
    def option_func(options: Options) -> None:
        if options.context is None:
            options.context = {}
        options.context[key] = value
    
    return option_func


def set_server_subscriber_option(key: Any, value: Any) -> ServerSubscriberOption:
    """Return a function to setup a context with given value for server subscriber options.
    
    Args:
        key: Context key
        value: Context value
        
    Returns:
        ServerSubscriberOption: Function to set the context value
    """
    def option_func(options: SubscriberOptions) -> None:
        if options.context is None:
            options.context = {}
        options.context[key] = value
    
    return option_func


def set_publish_option(key: Any, value: Any) -> PublishOption:
    """Return a function to setup a context with given value for publish options.
    
    Args:
        key: Context key
        value: Context value
        
    Returns:
        PublishOption: Function to set the context value
    """
    def option_func(options: PublishOptions) -> None:
        if options.context is None:
            options.context = {}
        options.context[key] = value
    
    return option_func


# Context variable for storing RabbitMQ specific context
rabbitmq_context: ContextVar[Optional[dict]] = ContextVar('rabbitmq_context', default=None)


def get_context() -> Optional[dict]:
    """Get the current RabbitMQ context.
    
    Returns:
        Optional[dict]: Current context or None
    """
    return rabbitmq_context.get()


def set_context(context: dict) -> None:
    """Set the RabbitMQ context.
    
    Args:
        context: Context dictionary to set
    """
    rabbitmq_context.set(context)


def with_context(context: dict):
    """Context manager for setting RabbitMQ context.
    
    Args:
        context: Context dictionary
        
    Returns:
        Context manager
    """
    class ContextManager:
        def __init__(self, ctx: dict):
            self.context = ctx
            self.token = None
        
        def __enter__(self):
            self.token = rabbitmq_context.set(self.context)
            return self
        
        def __exit__(self, exc_type, exc_val, exc_tb):
            if self.token:
                rabbitmq_context.reset(self.token)
    
    return ContextManager(context)


# Helper functions for common context operations
def get_context_value(key: Any, default: Any = None) -> Any:
    """Get a value from the current context.
    
    Args:
        key: Context key
        default: Default value if key not found
        
    Returns:
        Any: Context value or default
    """
    context = get_context()
    if context is None:
        return default
    return context.get(key, default)


def set_context_value(key: Any, value: Any) -> None:
    """Set a value in the current context.
    
    Args:
        key: Context key
        value: Context value
    """
    context = get_context()
    if context is None:
        context = {}
        set_context(context)
    context[key] = value