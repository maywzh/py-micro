"""gRPC server options implementation."""

import ssl
from typing import Any, Dict, Optional

import grpc

from ...broker import default_broker
from ...codec import NewCodec
from ...logger import default_logger
from ...registry import default_registry
from ...server import (
    Options, Option, default_address, default_name, default_id, 
    default_version, default_register_check
)
from ...transport import default_transport
from .context import set_server_option


# Context keys
class CodecsKey:
    pass

class GrpcOptionsKey:
    pass

class NetListenerKey:
    pass

class MaxMsgSizeKey:
    pass

class MaxConnKey:
    pass

class TlsAuthKey:
    pass

class GrpcServerKey:
    pass


def codec(content_type: str, c: Any) -> Option:
    """gRPC Codec to be used to encode/decode requests for a given content type."""
    def option_func(o: Options) -> None:
        codecs = {}
        if o.context is None:
            o.context = {}
        
        if CodecsKey in o.context and o.context[CodecsKey] is not None:
            codecs = o.context[CodecsKey]
        
        codecs[content_type] = c
        o.context[CodecsKey] = codecs
    
    return option_func


def auth_tls(t: ssl.SSLContext) -> Option:
    """AuthTLS should be used to setup a secure authentication using TLS."""
    return set_server_option(TlsAuthKey, t)


def max_conn(n: int) -> Option:
    """MaxConn specifies maximum number of max simultaneous connections to server."""
    return set_server_option(MaxConnKey, n)


def listener(l: Any) -> Option:
    """Listener specifies the net.Listener to use instead of the default."""
    return set_server_option(NetListenerKey, l)


def server(srv: Any) -> Option:
    """Server specifies a *grpc.Server to use instead of the default.
    
    This is for rare use case where user need to expose grpc.Server for
    customization. Please NOTE however user injected grpcServer doesn't support
    server Handler abstraction.
    """
    return set_server_option(GrpcServerKey, srv)


def options(*opts: Any) -> Option:
    """Options to be used to configure gRPC options."""
    return set_server_option(GrpcOptionsKey, opts)


def max_msg_size(s: int) -> Option:
    """MaxMsgSize set the maximum message in bytes the server can receive and send.
    
    Default maximum message size is 4 MB.
    """
    return set_server_option(MaxMsgSizeKey, s)


def new_options(*opt: Option) -> Options:
    """Create new server options with defaults."""
    opts = Options(
        codecs={},
        metadata={},
        broker=default_broker,
        registry=default_registry,
        register_check=default_register_check,
        transport=default_transport,
        address=default_address,
        name=default_name,
        id=default_id,
        version=default_version,
        logger=default_logger,
        context={}
    )
    
    for o in opt:
        o(opts)
    
    return opts


# Go-style aliases
Codec = codec
AuthTLS = auth_tls
MaxConn = max_conn
Listener = listener
Server = server
Options = options
MaxMsgSize = max_msg_size
newOptions = new_options