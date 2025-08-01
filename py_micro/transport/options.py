"""Transport options for py-micro."""

import ssl
from dataclasses import dataclass, field
from typing import Dict, Optional, Any, List, Callable
from datetime import timedelta

# Type alias for listen option function
# Corresponds to Go's: type ListenOption func(*ListenOptions)
ListenOption = Callable[["ListenOptions"], "ListenOptions"]


@dataclass
class DialOptions:
    """Options for dialing connections."""
    timeout: int = 30  # seconds
    secure: bool = False
    tls_config: Optional[ssl.SSLContext] = None
    context: Optional[Dict[str, Any]] = None
    metadata: Dict[str, str] = field(default_factory=dict)
    codec: str = "json"
    compression: bool = False
    keepalive: bool = True
    keepalive_time: int = 30  # seconds
    keepalive_timeout: int = 5  # seconds
    keepalive_permit_without_stream: bool = False
    max_recv_msg_size: int = 4 * 1024 * 1024  # 4MB
    max_send_msg_size: int = 4 * 1024 * 1024  # 4MB
    read_buffer_size: int = 32 * 1024  # 32KB
    write_buffer_size: int = 32 * 1024  # 32KB
    initial_window_size: int = 64 * 1024  # 64KB
    initial_conn_window_size: int = 64 * 1024  # 64KB
    max_header_list_size: int = 16 * 1024  # 16KB
    user_agent: str = "py-micro/1.0"
    authority: str = ""
    perms: Optional[Dict[str, Any]] = None
    creds: Optional[Dict[str, Any]] = None
    stream: bool = False


@dataclass
class ListenOptions:
    """Options for listening on addresses."""
    secure: bool = False
    tls_config: Optional[ssl.SSLContext] = None
    context: Optional[Dict[str, Any]] = None
    metadata: Dict[str, str] = field(default_factory=dict)
    codec: str = "json"
    compression: bool = False
    keepalive: bool = True
    keepalive_time: int = 30  # seconds
    keepalive_timeout: int = 5  # seconds
    keepalive_permit_without_stream: bool = False
    max_recv_msg_size: int = 4 * 1024 * 1024  # 4MB
    max_send_msg_size: int = 4 * 1024 * 1024  # 4MB
    read_buffer_size: int = 32 * 1024  # 32KB
    write_buffer_size: int = 32 * 1024  # 32KB
    initial_window_size: int = 64 * 1024  # 64KB
    initial_conn_window_size: int = 64 * 1024  # 64KB
    max_header_list_size: int = 16 * 1024  # 16KB
    max_connections: int = 1000
    backlog: int = 128
    reuse_port: bool = False
    nodelay: bool = True
    perms: Optional[Dict[str, Any]] = None
    creds: Optional[Dict[str, Any]] = None


@dataclass
class Options:
    """Transport options."""
    # Basic options
    addrs: List[str] = field(default_factory=list)
    timeout: int = 30  # seconds
    secure: bool = False
    tls_config: Optional[ssl.SSLContext] = None
    context: Optional[Dict[str, Any]] = None
    metadata: Dict[str, str] = field(default_factory=dict)
    
    # Codec options
    codec: str = "json"
    compression: bool = False
    
    # Connection options
    keepalive: bool = True
    keepalive_time: int = 30  # seconds
    keepalive_timeout: int = 5  # seconds
    keepalive_permit_without_stream: bool = False
    
    # Buffer options
    max_recv_msg_size: int = 4 * 1024 * 1024  # 4MB
    max_send_msg_size: int = 4 * 1024 * 1024  # 4MB
    read_buffer_size: int = 32 * 1024  # 32KB
    write_buffer_size: int = 32 * 1024  # 32KB
    initial_window_size: int = 64 * 1024  # 64KB
    initial_conn_window_size: int = 64 * 1024  # 64KB
    max_header_list_size: int = 16 * 1024  # 16KB
    
    # Server options
    max_connections: int = 1000
    backlog: int = 128
    reuse_port: bool = False
    nodelay: bool = True
    
    # Client options
    user_agent: str = "py-micro/1.0"
    authority: str = ""
    
    # Auth options
    perms: Optional[Dict[str, Any]] = None
    creds: Optional[Dict[str, Any]] = None
    
    # Stream options
    stream: bool = False
    
    # Retry options
    retry: bool = True
    retry_attempts: int = 3
    retry_delay: timedelta = field(default_factory=lambda: timedelta(seconds=1))
    retry_backoff: float = 2.0
    retry_max_delay: timedelta = field(default_factory=lambda: timedelta(seconds=30))
    
    # Pool options
    pool_size: int = 10
    pool_ttl: timedelta = field(default_factory=lambda: timedelta(minutes=1))
    pool_timeout: timedelta = field(default_factory=lambda: timedelta(seconds=30))


# Option functions for dial
def with_dial_timeout(timeout: int) -> Callable[[DialOptions], DialOptions]:
    """Set dial timeout."""
    def apply(opts: DialOptions) -> DialOptions:
        opts.timeout = timeout
        return opts
    return apply


def with_dial_secure(secure: bool = True) -> Callable[[DialOptions], DialOptions]:
    """Set dial secure."""
    def apply(opts: DialOptions) -> DialOptions:
        opts.secure = secure
        return opts
    return apply


def with_dial_tls_config(tls_config: ssl.SSLContext) -> Callable[[DialOptions], DialOptions]:
    """Set dial TLS config."""
    def apply(opts: DialOptions) -> DialOptions:
        opts.tls_config = tls_config
        return opts
    return apply


def with_dial_context(context: Dict[str, Any]) -> Callable[[DialOptions], DialOptions]:
    """Set dial context."""
    def apply(opts: DialOptions) -> DialOptions:
        opts.context = context
        return opts
    return apply


def with_dial_metadata(metadata: Dict[str, str]) -> Callable[[DialOptions], DialOptions]:
    """Set dial metadata."""
    def apply(opts: DialOptions) -> DialOptions:
        opts.metadata.update(metadata)
        return opts
    return apply


def with_dial_codec(codec: str) -> Callable[[DialOptions], DialOptions]:
    """Set dial codec."""
    def apply(opts: DialOptions) -> DialOptions:
        opts.codec = codec
        return opts
    return apply


def with_dial_compression(compression: bool = True) -> Callable[[DialOptions], DialOptions]:
    """Set dial compression."""
    def apply(opts: DialOptions) -> DialOptions:
        opts.compression = compression
        return opts
    return apply


def with_dial_stream(stream: bool = True) -> Callable[[DialOptions], DialOptions]:
    """Set dial stream."""
    def apply(opts: DialOptions) -> DialOptions:
        opts.stream = stream
        return opts
    return apply


# Option functions for listen
def with_listen_secure(secure: bool = True) -> Callable[[ListenOptions], ListenOptions]:
    """Set listen secure."""
    def apply(opts: ListenOptions) -> ListenOptions:
        opts.secure = secure
        return opts
    return apply


def with_listen_tls_config(tls_config: ssl.SSLContext) -> Callable[[ListenOptions], ListenOptions]:
    """Set listen TLS config."""
    def apply(opts: ListenOptions) -> ListenOptions:
        opts.tls_config = tls_config
        return opts
    return apply


def with_listen_context(context: Dict[str, Any]) -> Callable[[ListenOptions], ListenOptions]:
    """Set listen context."""
    def apply(opts: ListenOptions) -> ListenOptions:
        opts.context = context
        return opts
    return apply


def with_listen_metadata(metadata: Dict[str, str]) -> Callable[[ListenOptions], ListenOptions]:
    """Set listen metadata."""
    def apply(opts: ListenOptions) -> ListenOptions:
        opts.metadata.update(metadata)
        return opts
    return apply


def with_listen_codec(codec: str) -> Callable[[ListenOptions], ListenOptions]:
    """Set listen codec."""
    def apply(opts: ListenOptions) -> ListenOptions:
        opts.codec = codec
        return opts
    return apply


def with_listen_compression(compression: bool = True) -> Callable[[ListenOptions], ListenOptions]:
    """Set listen compression."""
    def apply(opts: ListenOptions) -> ListenOptions:
        opts.compression = compression
        return opts
    return apply


def with_listen_max_connections(max_connections: int) -> Callable[[ListenOptions], ListenOptions]:
    """Set listen max connections."""
    def apply(opts: ListenOptions) -> ListenOptions:
        opts.max_connections = max_connections
        return opts
    return apply


# Option functions for general options
def with_addrs(*addrs: str) -> Callable[[Options], Options]:
    """Set transport addresses."""
    def apply(opts: Options) -> Options:
        opts.addrs.extend(addrs)
        return opts
    return apply


def with_timeout(timeout: int) -> Callable[[Options], Options]:
    """Set transport timeout."""
    def apply(opts: Options) -> Options:
        opts.timeout = timeout
        return opts
    return apply


def with_secure(secure: bool = True) -> Callable[[Options], Options]:
    """Set transport secure."""
    def apply(opts: Options) -> Options:
        opts.secure = secure
        return opts
    return apply


def with_tls_config(tls_config: ssl.SSLContext) -> Callable[[Options], Options]:
    """Set transport TLS config."""
    def apply(opts: Options) -> Options:
        opts.tls_config = tls_config
        return opts
    return apply


def with_context(context: Dict[str, Any]) -> Callable[[Options], Options]:
    """Set transport context."""
    def apply(opts: Options) -> Options:
        opts.context = context
        return opts
    return apply


def with_metadata(metadata: Dict[str, str]) -> Callable[[Options], Options]:
    """Set transport metadata."""
    def apply(opts: Options) -> Options:
        opts.metadata.update(metadata)
        return opts
    return apply


def with_codec(codec: str) -> Callable[[Options], Options]:
    """Set transport codec."""
    def apply(opts: Options) -> Options:
        opts.codec = codec
        return opts
    return apply


def with_compression(compression: bool = True) -> Callable[[Options], Options]:
    """Set transport compression."""
    def apply(opts: Options) -> Options:
        opts.compression = compression
        return opts
    return apply


def with_keepalive(keepalive: bool = True) -> Callable[[Options], Options]:
    """Set transport keepalive."""
    def apply(opts: Options) -> Options:
        opts.keepalive = keepalive
        return opts
    return apply


def with_retry(retry: bool = True) -> Callable[[Options], Options]:
    """Set transport retry."""
    def apply(opts: Options) -> Options:
        opts.retry = retry
        return opts
    return apply


def with_retry_attempts(attempts: int) -> Callable[[Options], Options]:
    """Set transport retry attempts."""
    def apply(opts: Options) -> Options:
        opts.retry_attempts = attempts
        return opts
    return apply


def with_pool_size(size: int) -> Callable[[Options], Options]:
    """Set transport pool size."""
    def apply(opts: Options) -> Options:
        opts.pool_size = size
        return opts
    return apply


def with_stream(stream: bool = True) -> Callable[[Options], Options]:
    """Set transport stream."""
    def apply(opts: Options) -> Options:
        opts.stream = stream
        return opts
    return apply


def with_auth(creds: Dict[str, Any]) -> Callable[[Options], Options]:
    """Set transport auth credentials."""
    def apply(opts: Options) -> Options:
        opts.creds = creds
        return opts
    return apply