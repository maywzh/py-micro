# nats registry implementation
from .nats import NatsRegistry
from .nats_options import Quorum, NatsOptions, QueryTopic, WatchTopic, RegisterAction
from .nats_watcher import NatsWatcher
from .nats_util import cp

# Default registry instance
DefaultRegistry = None

def new_nats_registry(**opts):
    """Create new NATS registry"""
    return NatsRegistry(**opts)

__all__ = [
    'NatsRegistry', 'new_nats_registry', 'DefaultRegistry',
    'Quorum', 'NatsOptions', 'QueryTopic', 'WatchTopic', 'RegisterAction',
    'NatsWatcher', 'cp'
]