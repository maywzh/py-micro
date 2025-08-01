from typing import Optional, Any
import threading
from contextvars import ContextVar

# Context keys
class serverKey:
    pass

class wgKey:
    pass

# Context variables
_server_context: ContextVar[Optional[Any]] = ContextVar('server', default=None)
_wg_context: ContextVar[Optional[threading.Event]] = ContextVar('wg', default=None)

def wait(ctx: Optional[dict] = None) -> Optional[threading.Event]:
    """Get wait group from context."""
    if ctx is None:
        return None
    
    wg = ctx.get(wgKey, None)
    if not isinstance(wg, threading.Event):
        return None
    return wg

def FromContext(ctx: Optional[dict] = None) -> tuple[Optional[Any], bool]:
    """Get server from context."""
    if ctx is None:
        return None, False
    
    server = ctx.get(serverKey, None)
    if server is None:
        return None, False
    return server, True

def NewContext(ctx: Optional[dict], s: Any) -> dict:
    """Create new context with server."""
    if ctx is None:
        ctx = {}
    else:
        ctx = ctx.copy()
    
    ctx[serverKey] = s
    return ctx