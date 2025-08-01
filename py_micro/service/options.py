from typing import Any, Callable, Dict, List, Optional, Union
import asyncio
from contextlib import asynccontextmanager

# Import all required modules to match go-micro dependencies
from py_micro.auth import Auth, DefaultAuth
from py_micro.broker import Broker, DefaultBroker
from py_micro.cache import Cache, DefaultCache
from py_micro.client import Client, DefaultClient
from py_micro.cmd import Cmd, DefaultCmd
from py_micro.config import Config, DefaultConfig
from py_micro.debug.profile import Profile, DefaultProfile
from py_micro.debug.trace import Tracer
from py_micro.logger import Logger, DefaultLogger
from py_micro.registry import Registry, DefaultRegistry
from py_micro.selector import Selector, DefaultSelector
from py_micro.server import Server, DefaultServer
from py_micro.store import Store, DefaultStore
from py_micro.transport import Transport, DefaultTransport


# Options for micro service - matches go-micro/service/options.go
class Options:
    def __init__(self):
        # Core components - matches go-micro Options struct
        self.registry: Registry = DefaultRegistry
        self.store: Store = DefaultStore
        self.auth: Auth = DefaultAuth
        self.cmd: Cmd = DefaultCmd
        self.config: Config = DefaultConfig
        self.client: Client = DefaultClient
        self.server: Server = DefaultServer
        
        # Other options for implementations of the interface
        # can be stored in a context
        self.context: asyncio.Context = asyncio.current_task()
        
        self.cache: Cache = DefaultCache
        self.profile: Profile = DefaultProfile
        self.transport: Transport = DefaultTransport
        self.logger: Logger = DefaultLogger
        self.broker: Broker = DefaultBroker
        
        # Before and After funcs
        self.before_start: List[Callable[[], None]] = []
        self.after_start: List[Callable[[], None]] = []
        self.after_stop: List[Callable[[], None]] = []
        self.before_stop: List[Callable[[], None]] = []
        
        self.signal: bool = True


# Option function type - matches go-micro Option func(*Options)
Option = Callable[[Options], None]


def new_options(*opts: Option) -> Options:
    """Create new options with defaults - matches go-micro newOptions"""
    opt = Options()
    
    for o in opts:
        o(opt)
    
    return opt


# Broker to be used for service - matches go-micro Broker function
def broker(b: Broker) -> Option:
    def _option(o: Options) -> None:
        o.broker = b
        # Update Client and Server
        if hasattr(o.client, 'init') and hasattr(o.client, 'broker'):
            o.client.init(client_broker(b))
        if hasattr(o.server, 'init') and hasattr(o.server, 'broker'):
            o.server.init(server_broker(b))
        # Update global default
        global DefaultBroker
        DefaultBroker = b
    return _option


def cache(c: Cache) -> Option:
    """Cache to be used for service - matches go-micro Cache function"""
    def _option(o: Options) -> None:
        o.cache = c
        global DefaultCache
        DefaultCache = c
    return _option


def cmd(c: Cmd) -> Option:
    """Cmd to be used for service - matches go-micro Cmd function"""
    def _option(o: Options) -> None:
        o.cmd = c
    return _option


def client(c: Client) -> Option:
    """Client to be used for service - matches go-micro Client function"""
    def _option(o: Options) -> None:
        o.client = c
        global DefaultClient
        DefaultClient = c
    return _option


def context(ctx: Any) -> Option:
    """Context specifies a context for the service - matches go-micro Context function"""
    def _option(o: Options) -> None:
        o.context = ctx
    return _option


def handle(v: Any) -> Option:
    """Handle will register a handler without any fuss - matches go-micro Handle function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'handle') and hasattr(o.server, 'new_handler'):
            o.server.handle(o.server.new_handler(v))
    return _option


def handle_signal(b: bool) -> Option:
    """HandleSignal toggles automatic installation of the signal handler - matches go-micro HandleSignal function"""
    def _option(o: Options) -> None:
        o.signal = b
    return _option


def profile(p: Profile) -> Option:
    """Profile to be used for debug profile - matches go-micro Profile function"""
    def _option(o: Options) -> None:
        o.profile = p
        global DefaultProfile
        DefaultProfile = p
    return _option


def server(s: Server) -> Option:
    """Server to be used for service - matches go-micro Server function"""
    def _option(o: Options) -> None:
        o.server = s
        global DefaultServer
        DefaultServer = s
    return _option


def store(s: Store) -> Option:
    """Store sets the store to use - matches go-micro Store function"""
    def _option(o: Options) -> None:
        o.store = s
        global DefaultStore
        DefaultStore = s
    return _option


def registry(r: Registry) -> Option:
    """Registry sets the registry for the service and the underlying components - matches go-micro Registry function"""
    def _option(o: Options) -> None:
        o.registry = r
        # Update Client and Server
        if hasattr(o.client, 'init') and hasattr(o.client, 'registry'):
            o.client.init(client_registry(r))
        if hasattr(o.server, 'init') and hasattr(o.server, 'registry'):
            o.server.init(server_registry(r))
        # Update Broker
        if hasattr(o.broker, 'init') and hasattr(o.broker, 'registry'):
            o.broker.init(broker_registry(r))
            global DefaultBroker
            DefaultBroker = o.broker
    return _option


def tracer(t: Tracer) -> Option:
    """Tracer sets the tracer for the service - matches go-micro Tracer function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'init') and hasattr(o.server, 'tracer'):
            o.server.init(server_tracer(t))
    return _option


def auth(a: Auth) -> Option:
    """Auth sets the auth for the service - matches go-micro Auth function"""
    def _option(o: Options) -> None:
        o.auth = a
        global DefaultAuth
        DefaultAuth = a
    return _option


def config(c: Config) -> Option:
    """Config sets the config for the service - matches go-micro Config function"""
    def _option(o: Options) -> None:
        o.config = c
        global DefaultConfig
        DefaultConfig = c
    return _option


def selector(s: Selector) -> Option:
    """Selector sets the selector for the service client - matches go-micro Selector function"""
    def _option(o: Options) -> None:
        if hasattr(o.client, 'init') and hasattr(o.client, 'selector'):
            o.client.init(client_selector(s))
        global DefaultSelector
        DefaultSelector = s
    return _option


def transport(t: Transport) -> Option:
    """Transport sets the transport for the service and the underlying components - matches go-micro Transport function"""
    def _option(o: Options) -> None:
        o.transport = t
        # Update Client and Server
        if hasattr(o.client, 'init') and hasattr(o.client, 'transport'):
            o.client.init(client_transport(t))
        if hasattr(o.server, 'init') and hasattr(o.server, 'transport'):
            o.server.init(server_transport(t))
        global DefaultTransport
        DefaultTransport = t
    return _option


# Convenience options - matches go-micro convenience options

def address(addr: str) -> Option:
    """Address sets the address of the server - matches go-micro Address function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'init') and hasattr(o.server, 'address'):
            o.server.init(server_address(addr))
    return _option


def name(n: str) -> Option:
    """Name of the service - matches go-micro Name function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'init') and hasattr(o.server, 'name'):
            o.server.init(server_name(n))
    return _option


def version(v: str) -> Option:
    """Version of the service - matches go-micro Version function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'init') and hasattr(o.server, 'version'):
            o.server.init(server_version(v))
    return _option


def metadata(md: Dict[str, str]) -> Option:
    """Metadata associated with the service - matches go-micro Metadata function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'init') and hasattr(o.server, 'metadata'):
            o.server.init(server_metadata(md))
    return _option


def flags(flags_list: List[Any]) -> Option:
    """Flags that can be passed to service - matches go-micro Flags function"""
    def _option(o: Options) -> None:
        if hasattr(o.cmd, 'app'):
            app = o.cmd.app()
            if hasattr(app, 'flags'):
                app.flags.extend(flags_list)
    return _option


def action(a: Callable[[Any], None]) -> Option:
    """Action can be used to parse user provided cli options - matches go-micro Action function"""
    def _option(o: Options) -> None:
        if hasattr(o.cmd, 'app'):
            app = o.cmd.app()
            if hasattr(app, 'action'):
                app.action = a
    return _option


def register_ttl(t: float) -> Option:
    """RegisterTTL specifies the TTL to use when registering the service - matches go-micro RegisterTTL function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'init') and hasattr(o.server, 'register_ttl'):
            o.server.init(server_register_ttl(t))
    return _option


def register_interval(t: float) -> Option:
    """RegisterInterval specifies the interval on which to re-register - matches go-micro RegisterInterval function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'init') and hasattr(o.server, 'register_interval'):
            o.server.init(server_register_interval(t))
    return _option


def wrap_client(*w: Any) -> Option:
    """WrapClient is a convenience method for wrapping a Client - matches go-micro WrapClient function"""
    def _option(o: Options) -> None:
        # Apply in reverse order so the last is executed first
        for i in range(len(w) - 1, -1, -1):
            if hasattr(w[i], '__call__'):
                o.client = w[i](o.client)
    return _option


def wrap_call(*w: Any) -> Option:
    """WrapCall is a convenience method for wrapping a Client CallFunc - matches go-micro WrapCall function"""
    def _option(o: Options) -> None:
        if hasattr(o.client, 'init') and hasattr(o.client, 'wrap_call'):
            o.client.init(client_wrap_call(*w))
    return _option


def wrap_handler(*w: Any) -> Option:
    """WrapHandler adds a handler Wrapper to a list of options - matches go-micro WrapHandler function"""
    def _option(o: Options) -> None:
        wrappers = []
        for wrap in w:
            if hasattr(o.server, 'wrap_handler'):
                wrappers.append(server_wrap_handler(wrap))
        
        # Init once
        if wrappers and hasattr(o.server, 'init'):
            o.server.init(*wrappers)
    return _option


def wrap_subscriber(*w: Any) -> Option:
    """WrapSubscriber adds a subscriber Wrapper to a list of options - matches go-micro WrapSubscriber function"""
    def _option(o: Options) -> None:
        wrappers = []
        for wrap in w:
            if hasattr(o.server, 'wrap_subscriber'):
                wrappers.append(server_wrap_subscriber(wrap))
        
        # Init once
        if wrappers and hasattr(o.server, 'init'):
            o.server.init(*wrappers)
    return _option


def add_listen_option(option: Any) -> Option:
    """Add opt to server option - matches go-micro AddListenOption function"""
    def _option(o: Options) -> None:
        if hasattr(o.server, 'init'):
            o.server.init(option)
    return _option


# Before and After functions - matches go-micro Before/After functions

def before_start(fn: Callable[[], None]) -> Option:
    """BeforeStart run funcs before service starts - matches go-micro BeforeStart function"""
    def _option(o: Options) -> None:
        o.before_start.append(fn)
    return _option


def before_stop(fn: Callable[[], None]) -> Option:
    """BeforeStop run funcs before service stops - matches go-micro BeforeStop function"""
    def _option(o: Options) -> None:
        o.before_stop.append(fn)
    return _option


def after_start(fn: Callable[[], None]) -> Option:
    """AfterStart run funcs after service starts - matches go-micro AfterStart function"""
    def _option(o: Options) -> None:
        o.after_start.append(fn)
    return _option


def after_stop(fn: Callable[[], None]) -> Option:
    """AfterStop run funcs after service stops - matches go-micro AfterStop function"""
    def _option(o: Options) -> None:
        o.after_stop.append(fn)
    return _option


def logger(l: Logger) -> Option:
    """Logger sets the logger for the service - matches go-micro Logger function"""
    def _option(o: Options) -> None:
        o.logger = l
    return _option


# Placeholder functions for client/server/broker options
# These would be implemented in their respective modules
def client_broker(b: Broker):
    """Placeholder for client.Broker option"""
    return lambda c: setattr(c, 'broker', b) if hasattr(c, 'broker') else None

def client_registry(r: Registry):
    """Placeholder for client.Registry option"""
    return lambda c: setattr(c, 'registry', r) if hasattr(c, 'registry') else None

def client_selector(s: Selector):
    """Placeholder for client.Selector option"""
    return lambda c: setattr(c, 'selector', s) if hasattr(c, 'selector') else None

def client_transport(t: Transport):
    """Placeholder for client.Transport option"""
    return lambda c: setattr(c, 'transport', t) if hasattr(c, 'transport') else None

def client_wrap_call(*w):
    """Placeholder for client.WrapCall option"""
    return lambda c: setattr(c, 'call_wrappers', w) if hasattr(c, 'call_wrappers') else None

def server_broker(b: Broker):
    """Placeholder for server.Broker option"""
    return lambda s: setattr(s, 'broker', b) if hasattr(s, 'broker') else None

def server_registry(r: Registry):
    """Placeholder for server.Registry option"""
    return lambda s: setattr(s, 'registry', r) if hasattr(s, 'registry') else None

def server_transport(t: Transport):
    """Placeholder for server.Transport option"""
    return lambda s: setattr(s, 'transport', t) if hasattr(s, 'transport') else None

def server_tracer(t: Tracer):
    """Placeholder for server.Tracer option"""
    return lambda s: setattr(s, 'tracer', t) if hasattr(s, 'tracer') else None

def server_address(addr: str):
    """Placeholder for server.Address option"""
    return lambda s: setattr(s, 'address', addr) if hasattr(s, 'address') else None

def server_name(n: str):
    """Placeholder for server.Name option"""
    return lambda s: setattr(s, 'name', n) if hasattr(s, 'name') else None

def server_version(v: str):
    """Placeholder for server.Version option"""
    return lambda s: setattr(s, 'version', v) if hasattr(s, 'version') else None

def server_metadata(md: Dict[str, str]):
    """Placeholder for server.Metadata option"""
    return lambda s: setattr(s, 'metadata', md) if hasattr(s, 'metadata') else None

def server_register_ttl(t: float):
    """Placeholder for server.RegisterTTL option"""
    return lambda s: setattr(s, 'register_ttl', t) if hasattr(s, 'register_ttl') else None

def server_register_interval(t: float):
    """Placeholder for server.RegisterInterval option"""
    return lambda s: setattr(s, 'register_interval', t) if hasattr(s, 'register_interval') else None

def server_wrap_handler(w):
    """Placeholder for server.WrapHandler option"""
    return lambda s: getattr(s, 'handler_wrappers', []).append(w) if hasattr(s, 'handler_wrappers') else None

def server_wrap_subscriber(w):
    """Placeholder for server.WrapSubscriber option"""
    return lambda s: getattr(s, 'subscriber_wrappers', []).append(w) if hasattr(s, 'subscriber_wrappers') else None

def broker_registry(r: Registry):
    """Placeholder for broker.Registry option"""
    return lambda b: setattr(b, 'registry', r) if hasattr(b, 'registry') else None