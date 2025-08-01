# Package nats options
# This file corresponds to go-micro/registry/nats/nats_options.go

from typing import Any, Dict
from ..options import Option, Options

class ContextQuorumKey:
    """Context key for quorum"""
    pass

class OptionsKey:
    """Context key for NATS options"""
    pass

class WatchTopicKey:
    """Context key for watch topic"""
    pass

class QueryTopicKey:
    """Context key for query topic"""
    pass

class RegisterActionKey:
    """Context key for register action"""
    pass

# Default quorum
DEFAULT_QUORUM = 0

def get_quorum(options: Options) -> int:
    """Get quorum from options"""
    if not hasattr(options, 'context') or not options.context:
        return DEFAULT_QUORUM
    
    value = options.context.get(ContextQuorumKey)
    if isinstance(value, int):
        return value
    return DEFAULT_QUORUM

def Quorum(n: int) -> Option:
    """Set quorum for NATS registry"""
    def _quorum_option(options):
        if not hasattr(options, 'context'):
            options.context = {}
        options.context[ContextQuorumKey] = n
    return _quorum_option

def NatsOptions(nopts: Dict[str, Any]) -> Option:
    """Options allow to inject a nats.Options dict for configuring the nats connection."""
    def _nats_options_option(options):
        if not hasattr(options, 'context'):
            options.context = {}
        options.context[OptionsKey] = nopts
    return _nats_options_option

def QueryTopic(topic: str) -> Option:
    """QueryTopic allows to set a custom nats topic on which service registries
    listen for queries from other registries.
    """
    def _query_topic_option(options):
        if not hasattr(options, 'context'):
            options.context = {}
        options.context[QueryTopicKey] = topic
    return _query_topic_option

def WatchTopic(topic: str) -> Option:
    """WatchTopic allows to set a custom nats topic on which service registries
    publish events about services.
    """
    def _watch_topic_option(options):
        if not hasattr(options, 'context'):
            options.context = {}
        options.context[WatchTopicKey] = topic
    return _watch_topic_option

def RegisterAction(action: str) -> Option:
    """RegisterAction allows to set a custom action that will be used to
    publish service registration events.
    """
    def _register_action_option(options):
        if not hasattr(options, 'context'):
            options.context = {}
        options.context[RegisterActionKey] = action
    return _register_action_option