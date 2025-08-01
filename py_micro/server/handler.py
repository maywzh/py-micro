from typing import Dict, Callable, Optional, Any

class HandlerOptions:
    """Handler options."""
    def __init__(self):
        self.metadata: Dict[str, Dict[str, str]] = {}
        self.internal: bool = False

class SubscriberOptions:
    """Subscriber options."""
    def __init__(self):
        self.context: Optional[Any] = None
        self.queue: str = ""
        # AutoAck defaults to true. When a handler returns
        # with a nil error the message is acked.
        self.auto_ack: bool = True
        self.internal: bool = False

# HandlerOption function type
HandlerOption = Callable[[HandlerOptions], None]

# SubscriberOption function type
SubscriberOption = Callable[[SubscriberOptions], None]

def EndpointMetadata(name: str, md: Dict[str, str]) -> HandlerOption:
    """EndpointMetadata is a Handler option that allows metadata to be added to
    individual endpoints."""
    def option(o: HandlerOptions) -> None:
        o.metadata[name] = md
    return option

def InternalHandler(b: bool) -> HandlerOption:
    """Internal Handler options specifies that a handler is not advertised
    to the discovery system. In the future this may also limit request
    to the internal network or authorized user."""
    def option(o: HandlerOptions) -> None:
        o.internal = b
    return option

def InternalSubscriber(b: bool) -> SubscriberOption:
    """Internal Subscriber options specifies that a subscriber is not advertised
    to the discovery system."""
    def option(o: SubscriberOptions) -> None:
        o.internal = b
    return option

def NewSubscriberOptions(*opts: SubscriberOption) -> SubscriberOptions:
    """Create new subscriber options."""
    opt = SubscriberOptions()
    opt.auto_ack = True
    opt.context = None  # equivalent to context.Background()
    
    for o in opts:
        o(opt)
    
    return opt

def DisableAutoAck() -> SubscriberOption:
    """DisableAutoAck will disable auto acking of messages
    after they have been handled."""
    def option(o: SubscriberOptions) -> None:
        o.auto_ack = False
    return option

def SubscriberQueue(n: str) -> SubscriberOption:
    """Shared queue name distributed messages across subscribers."""
    def option(o: SubscriberOptions) -> None:
        o.queue = n
    return option

def SubscriberContext(ctx: Any) -> SubscriberOption:
    """SubscriberContext set context options to allow broker SubscriberOption passed."""
    def option(o: SubscriberOptions) -> None:
        o.context = ctx
    return option