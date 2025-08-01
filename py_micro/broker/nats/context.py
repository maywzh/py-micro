"""NATS broker context management for py-micro.

This module provides context management utilities for NATS broker,
corresponding to go-micro's nats/context.go.
"""

from typing import Any, Dict, Callable
from .. import broker


def set_broker_option(k: Any, v: Any) -> Callable[[broker.Options], None]:
    """Set broker option returns a function to setup a context with given value.
    
    Corresponds to go-micro's setBrokerOption function.
    """
    def _set_broker_option(o: broker.Options) -> None:
        if o.context is None:
            o.context = {}
        o.context[k] = v
    return _set_broker_option