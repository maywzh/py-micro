"""Context management for py-micro client."""

import contextvars
from typing import Optional, Tuple


class ClientKey:
    """Key type for client context."""
    pass


# Singleton instance of client key
_client_key = ClientKey()


def from_context(ctx: contextvars.Context) -> Tuple[Optional['Client'], bool]:
    """FromContext returns the client from the context.
    
    Args:
        ctx: Context
        
    Returns:
        Tuple of (Client instance or None, bool indicating if found)
    """
    try:
        # In Python, we need to handle context differently
        # This is a simplified version that matches Go's interface
        client = getattr(ctx, '_client', None)
        if client is not None:
            return client, True
        return None, False
    except (AttributeError, TypeError):
        return None, False


def new_context(ctx: contextvars.Context, client: 'Client') -> contextvars.Context:
    """NewContext returns a new context with the client.
    
    Args:
        ctx: Existing context
        client: Client instance to store
        
    Returns:
        New context with client
    """
    # In Python contextvars, we create a copy and set the client
    new_ctx = ctx.copy() if ctx else contextvars.Context()
    # Store client reference (simplified approach)
    setattr(new_ctx, '_client', client)
    return new_ctx