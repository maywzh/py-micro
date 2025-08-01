from typing import Callable
from .cache import Options, Option
from ...logger import Logger


def WithTTL(t: float) -> Option:
    """Set the cache TTL in seconds."""
    def apply_option(o: Options) -> None:
        o.ttl = t
    return apply_option


def WithLogger(l: Logger) -> Option:
    """Set the underlying logger."""
    def apply_option(o: Options) -> None:
        o.logger = l
    return apply_option


# Go-style naming aliases
with_ttl = WithTTL
with_logger = WithLogger