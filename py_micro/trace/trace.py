"""Trace core implementation for py-micro.

Provides distributed tracing interface.
"""

import asyncio
import time
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
from contextlib import asynccontextmanager


class SpanKind(Enum):
    """Span kind enumeration."""
    INTERNAL = "internal"
    SERVER = "server"
    CLIENT = "client"
    PRODUCER = "producer"
    CONSUMER = "consumer"


class SpanStatus(Enum):
    """Span status enumeration."""
    OK = "ok"
    ERROR = "error"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


@dataclass
class SpanContext:
    """Span context for trace propagation."""
    trace_id: str
    span_id: str
    parent_span_id: Optional[str] = None
    baggage: Dict[str, str] = field(default_factory=dict)
    
    def with_baggage(self, key: str, value: str) -> 'SpanContext':
        """Return a new context with added baggage."""
        new_baggage = self.baggage.copy()
        new_baggage[key] = value
        return SpanContext(
            trace_id=self.trace_id,
            span_id=self.span_id,
            parent_span_id=self.parent_span_id,
            baggage=new_baggage
        )


class Span(ABC):
    """Span interface for distributed tracing."""
    
    @abstractmethod
    def context(self) -> SpanContext:
        """Get the span context."""
        pass
    
    @abstractmethod
    def set_tag(self, key: str, value: Any) -> 'Span':
        """Set a tag on the span."""
        pass
    
    @abstractmethod
    def set_status(self, status: SpanStatus, message: Optional[str] = None) -> 'Span':
        """Set the span status."""
        pass
    
    @abstractmethod
    def log(self, **kwargs) -> 'Span':
        """Log structured data to the span."""
        pass
    
    @abstractmethod
    def finish(self) -> None:
        """Finish the span."""
        pass
    
    @abstractmethod
    def __enter__(self) -> 'Span':
        """Context manager entry."""
        pass
    
    @abstractmethod
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        pass


class Tracer(ABC):
    """Tracer interface for distributed tracing."""
    
    @abstractmethod
    def start_span(self, 
                   operation_name: str, 
                   parent: Optional[Union[Span, SpanContext]] = None,
                   kind: SpanKind = SpanKind.INTERNAL,
                   **kwargs) -> Span:
        """Start a new span."""
        pass
    
    @abstractmethod
    def extract(self, carrier: Dict[str, str]) -> Optional[SpanContext]:
        """Extract span context from carrier."""
        pass
    
    @abstractmethod
    def inject(self, span_context: SpanContext, carrier: Dict[str, str]) -> None:
        """Inject span context into carrier."""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close the tracer and flush any pending spans."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return string representation."""
        pass


class NoOpSpan(Span):
    """No-operation span implementation."""
    
    def __init__(self, context: SpanContext):
        self._context = context
        self._finished = False
    
    def context(self) -> SpanContext:
        """Get the span context."""
        return self._context
    
    def set_tag(self, key: str, value: Any) -> 'Span':
        """Set a tag on the span (no-op)."""
        return self
    
    def set_status(self, status: SpanStatus, message: Optional[str] = None) -> 'Span':
        """Set the span status (no-op)."""
        return self
    
    def log(self, **kwargs) -> 'Span':
        """Log structured data to the span (no-op)."""
        return self
    
    def finish(self) -> None:
        """Finish the span (no-op)."""
        self._finished = True
    
    def __enter__(self) -> 'Span':
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        if exc_type is not None:
            self.set_status(SpanStatus.ERROR, str(exc_val))
        self.finish()


class NoOpTracer(Tracer):
    """No-operation tracer implementation."""
    
    def start_span(self, 
                   operation_name: str, 
                   parent: Optional[Union[Span, SpanContext]] = None,
                   kind: SpanKind = SpanKind.INTERNAL,
                   **kwargs) -> Span:
        """Start a new span (no-op)."""
        # Generate a new context
        if parent:
            if isinstance(parent, Span):
                parent_ctx = parent.context()
                trace_id = parent_ctx.trace_id
                parent_span_id = parent_ctx.span_id
            else:
                trace_id = parent.trace_id
                parent_span_id = parent.span_id
        else:
            trace_id = str(uuid.uuid4())
            parent_span_id = None
        
        context = SpanContext(
            trace_id=trace_id,
            span_id=str(uuid.uuid4()),
            parent_span_id=parent_span_id
        )
        
        return NoOpSpan(context)
    
    def extract(self, carrier: Dict[str, str]) -> Optional[SpanContext]:
        """Extract span context from carrier (no-op)."""
        # Try to extract basic trace information
        trace_id = carrier.get('trace-id') or carrier.get('x-trace-id')
        span_id = carrier.get('span-id') or carrier.get('x-span-id')
        parent_span_id = carrier.get('parent-span-id') or carrier.get('x-parent-span-id')
        
        if trace_id and span_id:
            return SpanContext(
                trace_id=trace_id,
                span_id=span_id,
                parent_span_id=parent_span_id
            )
        
        return None
    
    def inject(self, span_context: SpanContext, carrier: Dict[str, str]) -> None:
        """Inject span context into carrier (no-op)."""
        carrier['trace-id'] = span_context.trace_id
        carrier['span-id'] = span_context.span_id
        if span_context.parent_span_id:
            carrier['parent-span-id'] = span_context.parent_span_id
        
        # Inject baggage
        for key, value in span_context.baggage.items():
            carrier[f'baggage-{key}'] = value
    
    async def close(self) -> None:
        """Close the tracer (no-op)."""
        pass
    
    def string(self) -> str:
        """Return string representation."""
        return "noop"


# Type alias for options
Option = Callable[[Tracer], None]


def New(tracer_type: str = "noop", **kwargs) -> Tracer:
    """Create a new Tracer instance."""
    if tracer_type == "noop":
        return NoOpTracer()
    elif tracer_type == "jaeger":
        from .jaeger import JaegerTracer
        return JaegerTracer(**kwargs)
    elif tracer_type == "zipkin":
        from .zipkin import ZipkinTracer
        return ZipkinTracer(**kwargs)
    else:
        raise ValueError(f"Unknown tracer type: {tracer_type}")


# Default tracer instance
DefaultTracer: Optional[Tracer] = None


def get_default_tracer() -> Tracer:
    """Get or create the default tracer."""
    global DefaultTracer
    if DefaultTracer is None:
        DefaultTracer = New("noop")
    return DefaultTracer


def set_default_tracer(tracer: Tracer) -> None:
    """Set the default tracer."""
    global DefaultTracer
    DefaultTracer = tracer


@asynccontextmanager
async def trace_span(operation_name: str, 
                    tracer: Optional[Tracer] = None,
                    parent: Optional[Union[Span, SpanContext]] = None,
                    kind: SpanKind = SpanKind.INTERNAL):
    """Async context manager for tracing spans."""
    if tracer is None:
        tracer = get_default_tracer()
    
    span = tracer.start_span(operation_name, parent=parent, kind=kind)
    try:
        yield span
    except Exception as e:
        span.set_status(SpanStatus.ERROR, str(e))
        raise
    finally:
        span.finish()