"""Transport module for py-micro."""

# Import core interfaces and data models
from .transport import (
    Transport,
    TransportMessage,
    Socket,
    Listener,
    Client,
    Server,
    Stream,
    Codec,
    JSONCodec,
    ProtobufCodec,
    BytesCodec
)

# Import options
from .options import (
    Options,
    DialOptions,
    ListenOptions,
    ListenOption,
    with_timeout,
    with_secure,
    with_tls_config,
    with_codec,
    with_compression,
    with_keepalive,
    with_listen_max_connections,
    with_pool_size,
    with_metadata,
    with_dial_timeout,
    with_dial_secure,
    with_dial_tls_config,
    with_dial_metadata,
    with_listen_secure,
    with_listen_tls_config,
    with_listen_metadata,
    with_listen_compression,
    with_dial_compression,
    with_dial_stream,
    with_retry,
    with_retry_attempts,
    with_auth,
    with_stream
)

# Import built-in implementations
from .tcp import TCPTransport, TCPSocket, TCPClient, TCPServer, TCPStream, TCPListener
from .udp import UDPTransport, UDPSocket, UDPClient, UDPServer, UDPStream, UDPListener
from .http_transport import HTTPTransport, HTTPClient, HTTPSocket, HTTPListener, new_http_transport


def New(transport_type: str = "tcp", **kwargs) -> Transport:
    """创建传输层实例的统一工厂函数
    
    Args:
        transport_type: 传输层类型 (tcp, udp, http, memory, grpc)
        **kwargs: 传输层特定的配置参数
        
    Returns:
        Transport: 传输层实例
    """
    return create_transport(transport_type, **kwargs)

# Import factory
from .factory import (
    TransportFactory,
    register_transport,
    unregister_transport,
    create_transport,
    get_transport,
    set_transport,
    set_transport_type,
    list_transports,
    has_transport,
    close_transport,
    init_transport
)

# Import context management
from .context import (
    TransportKey,
    TransportOptionsKey,
    TransportTimeoutKey,
    TransportSecureKey,
    TransportCodecKey,
    TransportCompressionKey,
    set_context_transport,
    get_context_transport,
    set_context_transport_options,
    get_context_transport_options,
    set_context_transport_timeout,
    get_context_transport_timeout,
    set_context_transport_secure,
    get_context_transport_secure,
    set_context_transport_codec,
    get_context_transport_codec,
    set_context_transport_compression,
    get_context_transport_compression,
    get_effective_transport,
    get_effective_transport_options,
    TransportContext,
    ContextualTransport,
    transport_context,
    with_transport,
    with_transport_options
)

# Try to import optional transports
from .memory import MemoryTransport
from .grpc import GRPCTransport


# Export all public symbols
__all__ = [
    # Core interfaces and data models
    'Transport',
    'TransportMessage',
    'Socket',
    'Listener',
    'Client',
    'Server',
    'Stream',
    'Codec',
    'JSONCodec',
    'ProtobufCodec',
    'BytesCodec',
    
    # Options
    'Options',
    'DialOptions',
    'ListenOptions',
    'ListenOption',
    'with_timeout',
    'with_secure',
    'with_tls_config',
    'with_codec',
    'with_compression',
    'with_keepalive',
    'with_max_connections',
    'with_pool_size',
    'with_metadata',
    'with_dial_timeout',
    'with_dial_secure',
    'with_dial_tls_config',
    'with_dial_metadata',
    'with_listen_secure',
    'with_listen_tls_config',
    'with_listen_metadata',
    'with_listen_max_connections',
    'with_listen_compression',
    'with_dial_compression',
    'with_dial_stream',
    'with_retry',
    'with_retry_attempts',
    'with_auth',
    'with_stream',
    
    # Built-in implementations
    'TCPTransport',
    'TCPSocket',
    'TCPClient',
    'TCPServer',
    'TCPStream',
    'TCPListener',
    'UDPTransport',
    'UDPSocket',
    'UDPClient',
    'UDPServer',
    'UDPStream',
    'UDPListener',
    'HTTPTransport',
    'HTTPClient',
    'HTTPSocket',
    'HTTPListener',
    'new_http_transport',
    
    # Factory and management
    'TransportFactory',
    'register_transport',
    'unregister_transport',
    'create_transport',
    'New',
    'get_transport',
    'set_transport',
    'set_transport_type',
    'list_transports',
    'has_transport',
    'close_transport',
    'init_transport',
    
    # Context management
    'TransportKey',
    'TransportOptionsKey',
    'TransportTimeoutKey',
    'TransportSecureKey',
    'TransportCodecKey',
    'TransportCompressionKey',
    'set_context_transport',
    'get_context_transport',
    'set_context_transport_options',
    'get_context_transport_options',
    'set_context_transport_timeout',
    'get_context_transport_timeout',
    'set_context_transport_secure',
    'get_context_transport_secure',
    'set_context_transport_codec',
    'get_context_transport_codec',
    'set_context_transport_compression',
    'get_context_transport_compression',
    'get_effective_transport',
    'get_effective_transport_options',
    'TransportContext',
    'ContextualTransport',
    'transport_context',
    'with_transport',
    'with_transport_options',
]

# Add optional transports to __all__ if available
if MemoryTransport is not None:
    __all__.append('MemoryTransport')

if GRPCTransport is not None:
    __all__.append('GRPCTransport')
