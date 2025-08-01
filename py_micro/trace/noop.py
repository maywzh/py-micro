"""NoOp tracer implementation for py-micro.

Provides a no-operation tracing implementation.
"""

import uuid
from typing import Any, Dict, List, Optional, Union
from .trace import Tracer, Span, SpanContext, SpanKind, SpanStatus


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
    
    def __init__(self, **kwargs):
        pass
    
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


def New(**kwargs) -> NoOpTracer:
    """Create a new NoOp Tracer instance."""
    return NoOpTracer(**kwargs)