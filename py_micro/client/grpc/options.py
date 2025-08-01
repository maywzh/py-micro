"""GRPC options for py-micro client."""

import ssl
from typing import Any, Dict, List, Optional
from ...client import Option, CallOption, Options, CallOptions
from ...context import Context, background

import grpc

# Default configuration values
DEFAULT_POOL_MAX_STREAMS = 20
DEFAULT_POOL_MAX_IDLE = 50
DEFAULT_MAX_RECV_MSG_SIZE = 1024 * 1024 * 4  # 4 MB
DEFAULT_MAX_SEND_MSG_SIZE = 1024 * 1024 * 4  # 4 MB

# Context keys for options
class _PoolMaxStreamsKey:
    pass

class _PoolMaxIdleKey:
    pass

class _CodecsKey:
    pass

class _TLSAuthKey:
    pass

class _MaxRecvMsgSizeKey:
    pass

class _MaxSendMsgSizeKey:
    pass

class _GRPCDialOptionsKey:
    pass

class _GRPCCallOptionsKey:
    pass

# Context key instances
pool_max_streams_key = _PoolMaxStreamsKey()
pool_max_idle_key = _PoolMaxIdleKey()
codecs_key = _CodecsKey()
tls_auth_key = _TLSAuthKey()
max_recv_msg_size_key = _MaxRecvMsgSizeKey()
max_send_msg_size_key = _MaxSendMsgSizeKey()
grpc_dial_options_key = _GRPCDialOptionsKey()
grpc_call_options_key = _GRPCCallOptionsKey()


def pool_max_streams(n: int) -> Option:
    """Set maximum streams on a connection."""
    def _option(o: Options):
        if o.context is None:
            o.context = background()
        o.context = o.context.with_value(pool_max_streams_key, n)
    return _option


def pool_max_idle(d: int) -> Option:
    """Set maximum idle connections in pool."""
    def _option(o: Options):
        if o.context is None:
            o.context = background()
        o.context = o.context.with_value(pool_max_idle_key, d)
    return _option


def codec(content_type: str, c: Any) -> Option:
    """Set gRPC codec for a given content type."""
    def _option(o: Options):
        codecs = {}
        if o.context is None:
            o.context = background()
        
        # Get existing codecs if any
        existing = o.context.value(codecs_key)
        if existing is not None:
            codecs = existing.copy()
        
        codecs[content_type] = c
        o.context = o.context.with_value(codecs_key, codecs)
    return _option


def auth_tls(tls_config: ssl.SSLContext) -> Option:
    """Set up secure authentication using TLS."""
    def _option(o: Options):
        if o.context is None:
            o.context = background()
        o.context = o.context.with_value(tls_auth_key, tls_config)
    return _option


def max_recv_msg_size(size: int) -> Option:
    """Set maximum size of message that client can receive."""
    def _option(o: Options):
        if o.context is None:
            o.context = background()
        o.context = o.context.with_value(max_recv_msg_size_key, size)
    return _option


def max_send_msg_size(size: int) -> Option:
    """Set maximum size of message that client can send."""
    def _option(o: Options):
        if o.context is None:
            o.context = background()
        o.context = o.context.with_value(max_send_msg_size_key, size)
    return _option


def dial_options(*opts: Any) -> CallOption:
    """Set gRPC dial options."""
    def _call_option(o: CallOptions):
        if o.context is None:
            o.context = background()
        o.context = o.context.with_value(grpc_dial_options_key, opts)
    return _call_option


def call_options(*opts: Any) -> CallOption:
    """Set gRPC call options."""
    def _call_option(o: CallOptions):
        if o.context is None:
            o.context = background()
        o.context = o.context.with_value(grpc_call_options_key, opts)
    return _call_option


def get_call_opts(opts: CallOptions) -> List[Any]:
    """Extract gRPC call options from CallOptions."""
    if opts.context is None:
        return []
    
    value = opts.context.value(grpc_call_options_key)
    if value is None:
        return []
    
    if not isinstance(value, (list, tuple)):
        return []
    
    return list(value)


def get_dial_opts(ctx: Optional[Context]) -> List[Any]:
    """Extract gRPC dial options from context."""
    if ctx is None:
        return []
    
    value = ctx.value(grpc_dial_options_key)
    if value is None:
        return []
    
    if not isinstance(value, (list, tuple)):
        return []
    
    return list(value)


def get_pool_max_streams(ctx: Optional[Context]) -> int:
    """Get pool max streams from context."""
    if ctx is None:
        return DEFAULT_POOL_MAX_STREAMS
    
    value = ctx.value(pool_max_streams_key)
    if value is None:
        return DEFAULT_POOL_MAX_STREAMS
    
    return int(value)


def get_pool_max_idle(ctx: Optional[Context]) -> int:
    """Get pool max idle from context."""
    if ctx is None:
        return DEFAULT_POOL_MAX_IDLE
    
    value = ctx.value(pool_max_idle_key)
    if value is None:
        return DEFAULT_POOL_MAX_IDLE
    
    return int(value)


def get_max_recv_msg_size(ctx: Optional[Context]) -> int:
    """Get max receive message size from context."""
    if ctx is None:
        return DEFAULT_MAX_RECV_MSG_SIZE
    
    value = ctx.value(max_recv_msg_size_key)
    if value is None:
        return DEFAULT_MAX_RECV_MSG_SIZE
    
    return int(value)


def get_max_send_msg_size(ctx: Optional[Context]) -> int:
    """Get max send message size from context."""
    if ctx is None:
        return DEFAULT_MAX_SEND_MSG_SIZE
    
    value = ctx.value(max_send_msg_size_key)
    if value is None:
        return DEFAULT_MAX_SEND_MSG_SIZE
    
    return int(value)


def get_tls_config(ctx: Optional[Context]) -> Optional[ssl.SSLContext]:
    """Get TLS config from context."""
    if ctx is None:
        return None
    
    return ctx.value(tls_auth_key)


def get_codecs(ctx: Optional[Context]) -> Dict[str, Any]:
    """Get codecs from context."""
    if ctx is None:
        return {}
    
    value = ctx.value(codecs_key)
    if value is None:
        return {}
    
    return dict(value)