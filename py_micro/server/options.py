from typing import Any, Dict, List, Optional, Callable, Union
import ssl
import threading
from datetime import timedelta

from ..broker import Broker
from ..codec import NewCodec
from ..logger import Logger
from ..registry import Registry
from ..transport import Transport, ListenOption
from .wrapper import HandlerWrapper, SubscriberWrapper

class RouterOptions:
    """Router options."""
    def __init__(self):
        self.logger: Optional[Logger] = None

class Options:
    """Server options."""
    def __init__(self):
        self.logger: Optional[Logger] = None
        self.broker: Optional[Broker] = None
        self.registry: Optional[Registry] = None
        self.tracer: Optional[Any] = None  # trace.Tracer
        self.transport: Optional[Transport] = None
        
        # Other options for implementations of the interface
        # can be stored in a context
        self.context: Optional[Any] = None
        
        # The router for requests
        self.router: Optional[Any] = None  # Router
        
        # RegisterCheck runs a check function before registering the service
        self.register_check: Optional[Callable[[Any], Exception]] = None
        self.metadata: Dict[str, str] = {}
        
        # TLSConfig specifies tls.Config for secure serving
        self.tls_config: Optional[ssl.SSLContext] = None
        
        self.codecs: Dict[str, NewCodec] = {}
        self.name: str = ""
        self.id: str = ""
        self.version: str = ""
        self.advertise: str = ""
        self.address: str = ""
        self.hdlr_wrappers: List[HandlerWrapper] = []
        self.listen_options: List[ListenOption] = []
        self.sub_wrappers: List[SubscriberWrapper] = []
        
        # The interval on which to register
        self.register_interval: timedelta = timedelta(seconds=30)  # DefaultRegisterInterval
        
        # The register expiry time
        self.register_ttl: timedelta = timedelta(seconds=90)  # DefaultRegisterTTL

# Option function type
RouterOption = Callable[[RouterOptions], None]
Option = Callable[[Options], None]

def NewRouterOptions(*opt: RouterOption) -> RouterOptions:
    """Create new router options."""
    opts = RouterOptions()
    # Set default logger if available
    # opts.logger = logger.DefaultLogger
    
    for o in opt:
        o(opts)
    
    return opts

def WithRouterLogger(l: Logger) -> RouterOption:
    """Set the underline router logger."""
    def option(o: RouterOptions) -> None:
        o.logger = l
    return option

def NewOptions(*opt: Option) -> Options:
    """Create new server options."""
    opts = Options()
    opts.codecs = {}
    opts.metadata = {}
    # opts.register_interval = DefaultRegisterInterval
    # opts.register_ttl = DefaultRegisterTTL
    # opts.logger = logger.DefaultLogger
    
    for o in opt:
        o(opts)
    
    # Set defaults if not provided
    # if opts.broker is None:
    #     opts.broker = broker.DefaultBroker
    
    # if opts.registry is None:
    #     opts.registry = registry.DefaultRegistry
    
    # if opts.transport is None:
    #     opts.transport = transport.DefaultTransport
    
    # if opts.register_check is None:
    #     opts.register_check = DefaultRegisterCheck
    
    # if len(opts.address) == 0:
    #     opts.address = DefaultAddress
    
    # if len(opts.name) == 0:
    #     opts.name = DefaultName
    
    # if len(opts.id) == 0:
    #     opts.id = DefaultId
    
    # if len(opts.version) == 0:
    #     opts.version = DefaultVersion
    
    return opts

def Name(n: str) -> Option:
    """Server name."""
    def option(o: Options) -> None:
        o.name = n
    return option

def Id(id: str) -> Option:
    """Unique server id."""
    def option(o: Options) -> None:
        o.id = id
    return option

def Version(v: str) -> Option:
    """Version of the service."""
    def option(o: Options) -> None:
        o.version = v
    return option

def Address(a: str) -> Option:
    """Address to bind to - host:port."""
    def option(o: Options) -> None:
        o.address = a
    return option

def Advertise(a: str) -> Option:
    """The address to advertise for discovery - host:port."""
    def option(o: Options) -> None:
        o.advertise = a
    return option

def Broker(b: Broker) -> Option:
    """Broker to use for pub/sub."""
    def option(o: Options) -> None:
        o.broker = b
    return option

def Codec(content_type: str, c: NewCodec) -> Option:
    """Codec to use to encode/decode requests for a given content type."""
    def option(o: Options) -> None:
        o.codecs[content_type] = c
    return option

def Context(ctx: Any) -> Option:
    """Context specifies a context for the service.
    Can be used to signal shutdown of the service
    Can be used for extra option values."""
    def option(o: Options) -> None:
        o.context = ctx
    return option

def Registry(r: Registry) -> Option:
    """Registry used for discovery."""
    def option(o: Options) -> None:
        o.registry = r
    return option

def Tracer(t: Any) -> Option:
    """Tracer mechanism for distributed tracking."""
    def option(o: Options) -> None:
        o.tracer = t
    return option

def Transport(t: Transport) -> Option:
    """Transport mechanism for communication e.g http, rabbitmq, etc."""
    def option(o: Options) -> None:
        o.transport = t
    return option

def Metadata(md: Dict[str, str]) -> Option:
    """Metadata associated with the server."""
    def option(o: Options) -> None:
        o.metadata = md
    return option

def RegisterCheck(fn: Callable[[Any], Exception]) -> Option:
    """RegisterCheck run func before registry service."""
    def option(o: Options) -> None:
        o.register_check = fn
    return option

def RegisterTTL(t: timedelta) -> Option:
    """Register the service with a TTL."""
    def option(o: Options) -> None:
        o.register_ttl = t
    return option

def RegisterInterval(t: timedelta) -> Option:
    """Register the service with at interval."""
    def option(o: Options) -> None:
        o.register_interval = t
    return option

def TLSConfig(t: ssl.SSLContext) -> Option:
    """TLSConfig specifies a *tls.Config."""
    def option(o: Options) -> None:
        # set the internal tls
        o.tls_config = t
        
        # set the default transport if one is not
        # already set. Required for Init call below.
        # if o.transport is None:
        #     o.transport = transport.DefaultTransport
        
        # set the transport tls
        # o.transport.Init(
        #     transport.Secure(True),
        #     transport.TLSConfig(t),
        # )
    return option

def WithRouter(r: Any) -> Option:
    """WithRouter sets the request router."""
    def option(o: Options) -> None:
        o.router = r
    return option

def WithLogger(l: Logger) -> Option:
    """WithLogger sets the underline logger."""
    def option(o: Options) -> None:
        o.logger = l
    return option

def Wait(wg: Optional[threading.Event] = None) -> Option:
    """Wait tells the server to wait for requests to finish before exiting
    If `wg` is nil, server only wait for completion of rpc handler.
    For user need finer grained control, pass a concrete `wg` here, server will
    wait against it on stop."""
    def option(o: Options) -> None:
        if o.context is None:
            o.context = {}
        if wg is None:
            wg = threading.Event()
        # Equivalent to context.WithValue(o.Context, wgKey{}, wg)
        o.context['wg'] = wg
    return option

def WrapHandler(w: HandlerWrapper) -> Option:
    """Adds a handler Wrapper to a list of options passed into the server."""
    def option(o: Options) -> None:
        o.hdlr_wrappers.append(w)
    return option

def WrapSubscriber(w: SubscriberWrapper) -> Option:
    """Adds a subscriber Wrapper to a list of options passed into the server."""
    def option(o: Options) -> None:
        o.sub_wrappers.append(w)
    return option

def ListenOption(option: ListenOption) -> Option:
    """Add transport.ListenOption to the ListenOptions list, when using it, it will be passed to the
    httpTransport.Listen() method."""
    def opt(o: Options) -> None:
        o.listen_options.append(option)
    return opt