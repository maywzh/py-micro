from typing import Any
from ..options import Option, Options


def set_store_option(key: Any, value: Any) -> Option:
    """setStoreOption returns a function to setup a context with given value."""
    def _option(o: Options) -> None:
        if not o.context:
            o.context = {}
        o.context[key] = value
    return _option