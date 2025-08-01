"""NATS transport options."""

from typing import Any, Dict, Optional
from ..options import Options


class NATSOptionsKey:
    """Key for NATS options in context."""
    pass


def nats_options(nats_opts: Dict[str, Any]) -> callable:
    """Options allow to inject NATS connection options.
    
    Args:
        nats_opts: NATS connection options dictionary
        
    Returns:
        Transport option function
    """
    def option_func(opts: Options) -> None:
        """Set NATS options in transport options context.
        
        Args:
            opts: Transport options
        """
        if not hasattr(opts, 'context'):
            opts.context = {}
        
        opts.context[NATSOptionsKey] = nats_opts
    
    return option_func


def get_nats_options(opts: Options) -> Optional[Dict[str, Any]]:
    """Get NATS options from transport options context.
    
    Args:
        opts: Transport options
        
    Returns:
        NATS options dictionary or None
    """
    if hasattr(opts, 'context') and opts.context:
        return opts.context.get(NATSOptionsKey)
    return None