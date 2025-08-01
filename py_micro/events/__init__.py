"""Events module for py-micro.

This module provides event streaming and messaging capabilities,
equivalent to go-micro.dev/v5/events.
"""

from .events import (
    Event,
    Stream,
    DefaultStream,
    Option,
    NewStream,
)


def New(stream_type: str = "default", **kwargs) -> Stream:
    """Create a new Stream instance.
    
    Args:
        stream_type: Type of stream (currently only "default" supported)
        **kwargs: Additional options passed to NewStream
        
    Returns:
        Stream: A new Stream instance
    """
    # For now, ignore stream_type and just pass kwargs to NewStream
    return NewStream(**kwargs)


__all__ = [
    'Event',
    'Stream', 
    'DefaultStream',
    'Option',
    'New',
    'NewStream',
]