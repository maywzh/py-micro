"""Context management for transport in py-micro."""

import contextvars
from typing import Optional, Dict, Any, AsyncContextManager
from contextlib import asynccontextmanager

from .transport import Transport
from .factory import get_transport, set_transport, create_transport


# Context variables for transport
TransportKey: contextvars.ContextVar[Optional[Transport]] = contextvars.ContextVar(
    'transport', default=None
)

TransportOptionsKey: contextvars.ContextVar[Optional[Dict[str, Any]]] = contextvars.ContextVar(
    'transport_options', default=None
)

TransportTimeoutKey: contextvars.ContextVar[Optional[int]] = contextvars.ContextVar(
    'transport_timeout', default=None
)

TransportSecureKey: contextvars.ContextVar[Optional[bool]] = contextvars.ContextVar(
    'transport_secure', default=None
)

TransportCodecKey: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    'transport_codec', default=None
)

TransportCompressionKey: contextvars.ContextVar[Optional[bool]] = contextvars.ContextVar(
    'transport_compression', default=None
)


# Context management functions
def set_context_transport(transport: Transport) -> None:
    """Set transport in current context.
    
    Args:
        transport: Transport instance
    """
    TransportKey.set(transport)


def get_context_transport() -> Optional[Transport]:
    """Get transport from current context.
    
    Returns:
        Transport instance or None
    """
    return TransportKey.get()


def set_context_transport_options(options: Dict[str, Any]) -> None:
    """Set transport options in current context.
    
    Args:
        options: Transport options
    """
    TransportOptionsKey.set(options)


def get_context_transport_options() -> Optional[Dict[str, Any]]:
    """Get transport options from current context.
    
    Returns:
        Transport options or None
    """
    return TransportOptionsKey.get()


def set_context_transport_timeout(timeout: int) -> None:
    """Set transport timeout in current context.
    
    Args:
        timeout: Timeout in seconds
    """
    TransportTimeoutKey.set(timeout)


def get_context_transport_timeout() -> Optional[int]:
    """Get transport timeout from current context.
    
    Returns:
        Timeout in seconds or None
    """
    return TransportTimeoutKey.get()


def set_context_transport_secure(secure: bool) -> None:
    """Set transport secure flag in current context.
    
    Args:
        secure: Whether to use secure transport
    """
    TransportSecureKey.set(secure)


def get_context_transport_secure() -> Optional[bool]:
    """Get transport secure flag from current context.
    
    Returns:
        Secure flag or None
    """
    return TransportSecureKey.get()


def set_context_transport_codec(codec: str) -> None:
    """Set transport codec in current context.
    
    Args:
        codec: Codec name
    """
    TransportCodecKey.set(codec)


def get_context_transport_codec() -> Optional[str]:
    """Get transport codec from current context.
    
    Returns:
        Codec name or None
    """
    return TransportCodecKey.get()


def set_context_transport_compression(compression: bool) -> None:
    """Set transport compression flag in current context.
    
    Args:
        compression: Whether to use compression
    """
    TransportCompressionKey.set(compression)


def get_context_transport_compression() -> Optional[bool]:
    """Get transport compression flag from current context.
    
    Returns:
        Compression flag or None
    """
    return TransportCompressionKey.get()


def get_effective_transport() -> Transport:
    """Get effective transport from context or default.
    
    Returns:
        Transport instance
    """
    transport = get_context_transport()
    if transport is None:
        transport = get_transport()
    return transport


def get_effective_transport_options() -> Dict[str, Any]:
    """Get effective transport options from context or defaults.
    
    Returns:
        Transport options
    """
    options = get_context_transport_options() or {}
    
    # Add context values if not in options
    if 'timeout' not in options:
        timeout = get_context_transport_timeout()
        if timeout is not None:
            options['timeout'] = timeout
    
    if 'secure' not in options:
        secure = get_context_transport_secure()
        if secure is not None:
            options['secure'] = secure
    
    if 'codec' not in options:
        codec = get_context_transport_codec()
        if codec is not None:
            options['codec'] = codec
    
    if 'compression' not in options:
        compression = get_context_transport_compression()
        if compression is not None:
            options['compression'] = compression
    
    return options


class TransportContext:
    """Context manager for transport settings."""
    
    def __init__(self, transport: Optional[Transport] = None, **options):
        """Initialize transport context.
        
        Args:
            transport: Transport instance
            **options: Transport options
        """
        self.transport = transport
        self.options = options
        self._tokens = []
    
    def __enter__(self):
        """Enter context."""
        if self.transport is not None:
            token = TransportKey.set(self.transport)
            self._tokens.append(('transport', token))
        
        if self.options:
            token = TransportOptionsKey.set(self.options)
            self._tokens.append(('options', token))
        
        # Set individual option context vars
        if 'timeout' in self.options:
            token = TransportTimeoutKey.set(self.options['timeout'])
            self._tokens.append(('timeout', token))
        
        if 'secure' in self.options:
            token = TransportSecureKey.set(self.options['secure'])
            self._tokens.append(('secure', token))
        
        if 'codec' in self.options:
            token = TransportCodecKey.set(self.options['codec'])
            self._tokens.append(('codec', token))
        
        if 'compression' in self.options:
            token = TransportCompressionKey.set(self.options['compression'])
            self._tokens.append(('compression', token))
        
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context."""
        # Reset context variables in reverse order
        for var_name, token in reversed(self._tokens):
            if var_name == 'transport':
                TransportKey.reset(token)
            elif var_name == 'options':
                TransportOptionsKey.reset(token)
            elif var_name == 'timeout':
                TransportTimeoutKey.reset(token)
            elif var_name == 'secure':
                TransportSecureKey.reset(token)
            elif var_name == 'codec':
                TransportCodecKey.reset(token)
            elif var_name == 'compression':
                TransportCompressionKey.reset(token)
        
        self._tokens.clear()


class ContextualTransport:
    """Transport wrapper that uses context for configuration."""
    
    def __init__(self, transport: Optional[Transport] = None):
        """Initialize contextual transport.
        
        Args:
            transport: Base transport instance
        """
        self._base_transport = transport
    
    def _get_transport(self) -> Transport:
        """Get effective transport."""
        if self._base_transport is not None:
            return self._base_transport
        return get_effective_transport()
    
    async def init(self, **kwargs) -> None:
        """Initialize transport with context options."""
        transport = self._get_transport()
        options = get_effective_transport_options()
        options.update(kwargs)
        await transport.init(**options)
    
    async def options(self) -> Dict[str, Any]:
        """Get transport options."""
        transport = self._get_transport()
        base_options = await transport.options()
        context_options = get_effective_transport_options()
        base_options.update(context_options)
        return base_options
    
    async def dial(self, addr: str, **kwargs):
        """Dial with context options."""
        transport = self._get_transport()
        options = get_effective_transport_options()
        options.update(kwargs)
        return await transport.dial(addr, **options)
    
    async def listen(self, addr: str, **kwargs):
        """Listen with context options."""
        transport = self._get_transport()
        options = get_effective_transport_options()
        options.update(kwargs)
        return await transport.listen(addr, **options)
    
    def string(self) -> str:
        """Get transport string representation."""
        transport = self._get_transport()
        return transport.string()


@asynccontextmanager
async def transport_context(transport_type: str = None, transport: Transport = None, **options) -> AsyncContextManager[Transport]:
    """Async context manager for transport.
    
    Args:
        transport_type: Type of transport to create
        transport: Existing transport instance
        **options: Transport options
        
    Yields:
        Transport instance
    """
    if transport is None and transport_type is not None:
        transport = create_transport(transport_type)
        await transport.init(**options)
    elif transport is None:
        transport = get_effective_transport()
    
    with TransportContext(transport, **options):
        try:
            yield transport
        finally:
            # Cleanup if needed
            if hasattr(transport, 'close'):
                await transport.close()


# Convenience functions
def with_transport(transport: Transport):
    """Decorator to set transport in context.
    
    Args:
        transport: Transport instance
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            with TransportContext(transport):
                return await func(*args, **kwargs)
        return wrapper
    return decorator


def with_transport_options(**options):
    """Decorator to set transport options in context.
    
    Args:
        **options: Transport options
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            with TransportContext(**options):
                return await func(*args, **kwargs)
        return wrapper
    return decorator