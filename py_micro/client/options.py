import contextvars
from datetime import timedelta
from typing import Any, Callable, Dict, List, Optional, Union

# Import dependencies
from ..broker import Broker
from ..codec import NewCodec
from ..logger import Logger
from ..registry import Registry
from ..selector import Selector, SelectOption
from ..transport import Transport
from .backoff import exponential_backoff
from .retry import retry_on_error

# Forward declarations
class Router:
    pass

class Cache:
    pass

class Wrapper:
    pass

class CallWrapper:
    pass

# Type definitions
BackoffFunc = Callable[[int], float]
RetryFunc = Callable[[Exception], bool]
Option = Callable[['Options'], None]
CallOption = Callable[['CallOptions'], None]
PublishOption = Callable[['PublishOptions'], None]
MessageOption = Callable[['MessageOptions'], None]
RequestOption = Callable[['RequestOptions'], None]

# Default values
DefaultBackoff = exponential_backoff
DefaultRetry = retry_on_error
DefaultRetries = 5
DefaultRequestTimeout = timedelta(seconds=30)
DefaultConnectionTimeout = timedelta(seconds=5)
DefaultPoolSize = 100
DefaultPoolTTL = timedelta(minutes=1)
DefaultPoolCloseTimeout = timedelta(seconds=1)


class Options:
    """Options are the Client options."""
    
    def __init__(self):
        # Default Call Options
        self.call_options = CallOptions()
        
        # Router sets the router
        self.router: Optional[Router] = None
        
        self.registry: Optional[Registry] = None
        self.selector: Optional[Selector] = None
        self.transport: Optional[Transport] = None
        
        # Plugged interfaces
        self.broker: Optional[Broker] = None
        
        # Logger is the underline logger
        self.logger: Optional[Logger] = None
        
        # Other options for implementations of the interface
        # can be stored in a context
        self.context: contextvars.Context = contextvars.copy_context()
        self.codecs: Dict[str, NewCodec] = {}
        
        # Response cache
        self.cache: Optional[Cache] = None
        
        # Used to select codec
        self.content_type: str = ""
        
        # Middleware for client
        self.wrappers: List[Wrapper] = []
        
        # Connection Pool
        self.pool_size: int = DefaultPoolSize
        self.pool_ttl: timedelta = DefaultPoolTTL
        self.pool_close_timeout: timedelta = DefaultPoolCloseTimeout


class CallOptions:
    """CallOptions are options used to make calls to a server."""
    
    def __init__(self):
        # Other options for implementations of the interface
        # can be stored in a context
        self.context: contextvars.Context = contextvars.copy_context()
        
        # Backoff func
        self.backoff: BackoffFunc = DefaultBackoff
        
        # Check if retriable func
        self.retry: RetryFunc = DefaultRetry
        self.select_options: List[SelectOption] = []
        
        # Address of remote hosts
        self.address: List[str] = []
        
        # Middleware for low level call func
        self.call_wrappers: List[CallWrapper] = []
        
        # ConnectionTimeout of one request to the server.
        # Set this lower than the RequestTimeout to enable retries on connection timeout.
        self.connection_timeout: timedelta = DefaultConnectionTimeout
        
        # Request/Response timeout of entire srv.Call, for single request timeout set ConnectionTimeout.
        self.request_timeout: timedelta = DefaultRequestTimeout
        
        # Stream timeout for the stream
        self.stream_timeout: timedelta = timedelta(0)
        
        # Duration to cache the response for
        self.cache_expiry: timedelta = timedelta(0)
        
        # Transport Dial Timeout. Used for initial dial to establish a connection.
        self.dial_timeout: timedelta = timedelta(0)
        
        self.retries: int = DefaultRetries
        
        self.service_token: bool = False
        
        self.conn_close: bool = False


class PublishOptions:
    def __init__(self):
        # Other options for implementations of the interface
        # can be stored in a context
        self.context: contextvars.Context = contextvars.copy_context()
        
        # Exchange
        self.exchange: str = ""


class MessageOptions:
    def __init__(self):
        self.content_type: str = ""


class RequestOptions:
    def __init__(self):
        # Other options for implementations of the interface
        # can be stored in a context
        self.context: contextvars.Context = contextvars.copy_context()
        self.content_type: str = ""
        self.stream: bool = False


# Option functions
def new_options(*options: Option) -> Options:
    """NewOptions creates new options with the given option functions."""
    opts = Options()
    for option in options:
        option(opts)
    return opts


def broker(b: Broker) -> Option:
    """Broker sets the broker option."""
    def _option(o: Options):
        o.broker = b
    return _option


def codec(content_type: str, c: NewCodec) -> Option:
    """Codec sets the codec option."""
    def _option(o: Options):
        o.codecs[content_type] = c
    return _option


def content_type(ct: str) -> Option:
    """ContentType sets the content type option."""
    def _option(o: Options):
        o.content_type = ct
    return _option


def pool_size(d: int) -> Option:
    """PoolSize sets the connection pool size."""
    def _option(o: Options):
        o.pool_size = d
    return _option


def pool_ttl(d: timedelta) -> Option:
    """PoolTTL sets the connection pool ttl."""
    def _option(o: Options):
        o.pool_ttl = d
    return _option


def pool_close_timeout(d: timedelta) -> Option:
    """PoolCloseTimeout sets the connection pool close timeout."""
    def _option(o: Options):
        o.pool_close_timeout = d
    return _option


def registry(r: Registry) -> Option:
    """Registry sets the registry option."""
    def _option(o: Options):
        o.registry = r
    return _option


def transport(t: Transport) -> Option:
    """Transport sets the transport option."""
    def _option(o: Options):
        o.transport = t
    return _option


def selector(s: Selector) -> Option:
    """Selector sets the selector option."""
    def _option(o: Options):
        o.selector = s
    return _option


def wrap(w: Wrapper) -> Option:
    """Wrap adds a wrapper to the list of options."""
    def _option(o: Options):
        o.wrappers.append(w)
    return _option


def wrap_call(*cw: CallWrapper) -> Option:
    """WrapCall adds call wrappers to the list of options."""
    def _option(o: Options):
        o.call_options.call_wrappers.extend(cw)
    return _option


# CallOption functions
def backoff(fn: BackoffFunc) -> Option:
    """Backoff sets the backoff function."""
    def _option(o: Options):
        o.call_options.backoff = fn
    return _option


def retries(i: int) -> Option:
    """Retries sets the number of retries."""
    def _option(o: Options):
        o.call_options.retries = i
    return _option


def retry(fn: RetryFunc) -> Option:
    """Retry sets the retry function."""
    def _option(o: Options):
        o.call_options.retry = fn
    return _option


def connection_timeout(t: timedelta) -> Option:
    """ConnectionTimeout sets the connection timeout."""
    def _option(o: Options):
        o.call_options.connection_timeout = t
    return _option


def request_timeout(d: timedelta) -> Option:
    """RequestTimeout sets the request timeout."""
    def _option(o: Options):
        o.call_options.request_timeout = d
    return _option


def stream_timeout(d: timedelta) -> Option:
    """StreamTimeout sets the stream timeout."""
    def _option(o: Options):
        o.call_options.stream_timeout = d
    return _option


def dial_timeout(d: timedelta) -> Option:
    """DialTimeout sets the dial timeout."""
    def _option(o: Options):
        o.call_options.dial_timeout = d
    return _option


# PublishOption functions
def with_exchange(e: str) -> PublishOption:
    """WithExchange sets the exchange for publishing."""
    def _option(o: PublishOptions):
        o.exchange = e
    return _option


def publish_context(ctx: contextvars.Context) -> PublishOption:
    """PublishContext sets the context for publishing."""
    def _option(o: PublishOptions):
        o.context = ctx
    return _option


# CallOption functions
def with_address(*a: str) -> CallOption:
    """WithAddress sets the address for the call."""
    def _option(o: CallOptions):
        o.address = list(a)
    return _option


def with_select_option(*so: SelectOption) -> CallOption:
    """WithSelectOption sets the select options for the call."""
    def _option(o: CallOptions):
        o.select_options = list(so)
    return _option


def with_call_wrapper(*cw: CallWrapper) -> CallOption:
    """WithCallWrapper sets the call wrappers for the call."""
    def _option(o: CallOptions):
        o.call_wrappers = list(cw)
    return _option


def with_backoff(fn: BackoffFunc) -> CallOption:
    """WithBackoff sets the backoff function for the call."""
    def _option(o: CallOptions):
        o.backoff = fn
    return _option


def with_retry(fn: RetryFunc) -> CallOption:
    """WithRetry sets the retry function for the call."""
    def _option(o: CallOptions):
        o.retry = fn
    return _option


def with_retries(i: int) -> CallOption:
    """WithRetries sets the number of retries for the call."""
    def _option(o: CallOptions):
        o.retries = i
    return _option


def with_request_timeout(d: timedelta) -> CallOption:
    """WithRequestTimeout sets the request timeout for the call."""
    def _option(o: CallOptions):
        o.request_timeout = d
    return _option


def with_conn_close() -> CallOption:
    """WithConnClose sets the connection close flag for the call."""
    def _option(o: CallOptions):
        o.conn_close = True
    return _option


def with_stream_timeout(d: timedelta) -> CallOption:
    """WithStreamTimeout sets the stream timeout for the call."""
    def _option(o: CallOptions):
        o.stream_timeout = d
    return _option


def with_dial_timeout(d: timedelta) -> CallOption:
    """WithDialTimeout sets the dial timeout for the call."""
    def _option(o: CallOptions):
        o.dial_timeout = d
    return _option


def with_service_token() -> CallOption:
    """WithServiceToken sets the service token flag for the call."""
    def _option(o: CallOptions):
        o.service_token = True
    return _option


def with_cache(c: timedelta) -> CallOption:
    """WithCache sets the cache expiry for the call."""
    def _option(o: CallOptions):
        o.cache_expiry = c
    return _option


# MessageOption functions
def with_message_content_type(ct: str) -> MessageOption:
    """WithMessageContentType sets the content type for the message."""
    def _option(o: MessageOptions):
        o.content_type = ct
    return _option


# RequestOption functions
def with_content_type(ct: str) -> RequestOption:
    """WithContentType sets the content type for the request."""
    def _option(o: RequestOptions):
        o.content_type = ct
    return _option


def streaming_request() -> RequestOption:
    """StreamingRequest sets the streaming flag for the request."""
    def _option(o: RequestOptions):
        o.stream = True
    return _option


def with_router(r: Router) -> Option:
    """WithRouter sets the router option."""
    def _option(o: Options):
        o.router = r
    return _option


def with_logger(l: Logger) -> Option:
    """WithLogger sets the logger option."""
    def _option(o: Options):
        o.logger = l
    return _option