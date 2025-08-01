"""gRPC server context utilities."""

from typing import Any, Optional
from ...server import Options, Option


def set_server_option(k: Any, v: Any) -> Option:
    """Set server option in context."""
    def option_func(o: Options) -> None:
        if o.context is None:
            o.context = {}
        o.context[k] = v
    
    return option_func


# Go-style alias
setServerOption = set_server_option