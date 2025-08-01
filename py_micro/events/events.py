"""Events implementation for py-micro.

Provides event streaming and messaging capabilities.
"""

import asyncio
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Event:
    """Event represents a single event message."""
    id: str
    type: str
    subject: str
    source: str
    time: datetime
    data: Any
    metadata: Optional[Dict[str, str]] = None


class Stream(ABC):
    """Stream interface for event streaming."""
    
    @abstractmethod
    async def publish(self, topic: str, event: Event, **kwargs) -> None:
        """Publish an event to a topic."""
        pass
    
    @abstractmethod
    async def subscribe(self, topic: str, handler: Callable[[Event], None], **kwargs) -> str:
        """Subscribe to events on a topic. Returns subscription ID."""
        pass
    
    @abstractmethod
    async def unsubscribe(self, subscription_id: str) -> None:
        """Unsubscribe from a topic."""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close the stream."""
        pass


class MemoryStream(Stream):
    """In-memory implementation of Stream."""
    
    def __init__(self):
        self._subscribers: Dict[str, Dict[str, Callable[[Event], None]]] = {}
        self._subscription_counter = 0
    
    async def publish(self, topic: str, event: Event, **kwargs) -> None:
        """Publish an event to a topic."""
        if topic in self._subscribers:
            for handler in self._subscribers[topic].values():
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event)
                    else:
                        handler(event)
                except Exception as e:
                    # Log error but don't stop other handlers
                    print(f"Error in event handler: {e}")
    
    async def subscribe(self, topic: str, handler: Callable[[Event], None], **kwargs) -> str:
        """Subscribe to events on a topic."""
        if topic not in self._subscribers:
            self._subscribers[topic] = {}
        
        subscription_id = f"sub_{self._subscription_counter}"
        self._subscription_counter += 1
        
        self._subscribers[topic][subscription_id] = handler
        return subscription_id
    
    async def unsubscribe(self, subscription_id: str) -> None:
        """Unsubscribe from a topic."""
        for topic_subs in self._subscribers.values():
            if subscription_id in topic_subs:
                del topic_subs[subscription_id]
                break
    
    async def close(self) -> None:
        """Close the stream."""
        self._subscribers.clear()


# Type alias for options
Option = Callable[[Stream], None]


def NewStream(*options: Option) -> Stream:
    """Create a new event stream with options."""
    stream = MemoryStream()
    for opt in options:
        opt(stream)
    return stream


# Default stream instance
DefaultStream: Optional[Stream] = None


def get_default_stream() -> Stream:
    """Get or create the default stream."""
    global DefaultStream
    if DefaultStream is None:
        DefaultStream = NewStream()
    return DefaultStream


# Factory function for compatibility with go-micro
def NewMemoryStream(*options: Option) -> Stream:
    """Create a new memory-based event stream."""
    return NewStream(*options)