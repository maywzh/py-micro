from typing import Any, List, Dict
from datetime import timedelta

import nats
from nats.js import JetStreamContext
from nats.js.kv import KeyValue

from ..options import Option, DeleteOption, DeleteOptions
from .context import set_store_option


# Option keys for NATS-specific configuration
class NatsOptionsKey:
    """Key for NATS connection options"""
    pass


class JsOptionsKey:
    """Key for JetStream options"""
    pass


class KvOptionsKey:
    """Key for KeyValue options"""
    pass


class TtlOptionsKey:
    """Key for TTL options"""
    pass


class MemoryOptionsKey:
    """Key for memory storage options"""
    pass


class DescriptionOptionsKey:
    """Key for description options"""
    pass


class KeyEncodeOptionsKey:
    """Key for key encoding options"""
    pass


def nats_options(opts: Dict[str, Any]) -> Option:
    """NatsOptions accepts nats connection options"""
    return set_store_option(NatsOptionsKey(), opts)


def jetstream_options(**opts) -> Option:
    """JetStreamOptions accepts JetStream configuration options"""
    return set_store_option(JsOptionsKey(), opts)


def keyvalue_options(configs: List[Dict[str, Any]]) -> Option:
    """KeyValueOptions accepts multiple KeyValue configurations
    This will create buckets with the provided configs at initialization.
    """
    return set_store_option(KvOptionsKey(), configs)


def default_ttl(ttl: timedelta) -> Option:
    """DefaultTTL sets the default TTL to use for new buckets
    
    By default no TTL is set.
    
    TTL ON INDIVIDUAL WRITE CALLS IS NOT SUPPORTED, only bucket wide TTL.
    Either set a default TTL with this option or provide bucket specific options
    with KeyValueOptions
    """
    return set_store_option(TtlOptionsKey(), ttl)


def default_memory() -> Option:
    """DefaultMemory sets the default storage type to memory only.
    
    The default is file storage, persisting storage between service restarts.
    
    Be aware that the default storage location of NATS the /tmp dir is, and thus
    won't persist reboots.
    """
    return set_store_option(MemoryOptionsKey(), 'memory')


def default_description(text: str) -> Option:
    """DefaultDescription sets the default description to use when creating new
    buckets. The default is "Store managed by py-micro"
    """
    return set_store_option(DescriptionOptionsKey(), text)


def encode_keys() -> Option:
    """EncodeKeys will "base32" encode the keys.
    This is to work around limited characters usable as keys for the natsjs kv store.
    See details here: https://docs.nats.io/nats-concepts/subjects#characters-allowed-for-subject-names
    """
    return set_store_option(KeyEncodeOptionsKey(), 'base32')


def delete_bucket() -> DeleteOption:
    """DeleteBucket will use the key passed to Delete as a bucket (database) name,
    and delete the bucket.
    
    This option should not be combined with the store.DeleteFrom option, as
    that will overwrite the delete action.
    """
    def _option(d: DeleteOptions):
        d.table = "DELETE_BUCKET"
    return _option