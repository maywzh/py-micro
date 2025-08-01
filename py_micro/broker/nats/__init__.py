"""NATS broker module for py-micro.

This module provides NATS broker implementation with full feature support
including options, context management, and various configuration utilities.
"""

from .nats import NATSBroker, NATSSubscriber, NATSPublication, new_nats_broker
from .options import (
    Options,
    DrainConnection,
    Servers,
    Name,
    MaxReconnectAttempts,
    ReconnectTimeWait,
    Token,
    UserCredentials,
    UserJWT,
    NKey,
)
from .context import (
    set_broker_option,
)

__all__ = [
    # Core classes
    'NATSBroker',
    'NATSSubscriber', 
    'NATSPublication',
    'new_nats_broker',
    
    # Options
    'Options',
    'DrainConnection',
    'Servers',
    'Name',
    'MaxReconnectAttempts',
    'ReconnectTimeWait',
    'Token',
    'UserCredentials',
    'UserJWT',
    'NKey',
    
    # Context management
    'NATSContext',
    'NATSSubscriptionContext',
    'NATSPublishContext',
    'with_nats_context',
    'with_subscription_context',
    'with_publish_context',
    'queue_group',
    'reply_to',
    'request_timeout',
    'max_msgs',
    'pending_limits',
]