"""Server wrapper types.

This module provides wrapper types that match go-micro's server/wrapper.go
Corresponds to go-micro/server/wrapper.go
"""

from typing import Any, Callable

# Forward declarations for type hints
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from . import server


# HandlerFunc represents a single method of a handler. It's used primarily
# for the wrappers. What's handed to the actual method is the concrete
# request and response types.
HandlerFunc = Callable[[Any, 'server.Request', Any], Exception]

# SubscriberFunc represents a single method of a subscriber. It's used primarily
# for the wrappers. What's handed to the actual method is the concrete
# publication message.
SubscriberFunc = Callable[[Any, 'server.Message'], Exception]

# HandlerWrapper wraps the HandlerFunc and returns the equivalent.
HandlerWrapper = Callable[[HandlerFunc], HandlerFunc]

# SubscriberWrapper wraps the SubscriberFunc and returns the equivalent.
SubscriberWrapper = Callable[[SubscriberFunc], SubscriberFunc]

# StreamWrapper wraps a Stream interface and returns the equivalent.
# Because streams exist for the lifetime of a method invocation this
# is a convenient way to wrap a Stream as its in use for trace, monitoring,
# metrics, etc.
StreamWrapper = Callable[['server.Stream'], 'server.Stream']