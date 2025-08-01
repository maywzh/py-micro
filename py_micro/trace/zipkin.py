"""Zipkin tracer implementation for py-micro.

Provides Zipkin-based distributed tracing.
"""

import asyncio
import time
import uuid
from typing import Any, Dict, List, Optional, Union
from .trace import Tracer, Span, SpanContext, SpanKind, SpanStatus


class ZipkinSpan(Span):
    """Zipkin span implementation."""
    
    def __init__(self, 
                 tracer: 'ZipkinTracer',
                 operation_name: str, 
                 context: SpanContext,
                 kind: SpanKind = SpanKind.INTERNAL):
        self._tracer = tracer
        self._operation_name = operation_name
        self._context = context
        self._kind = kind
        self._start_time = time.time()
        self._end_time: Optional[float] = None
        self._tags: Dict[str, Any] = {}
        self._annotations: List[Dict[str, Any]] = []
        self._status = SpanStatus.OK
        self._status_message: Optional[str] = None
        self._finished = False
    
    def context(self) -> SpanContext:
        """Get the span context."""
        return self._context
    
    def set_tag(self, key: str, value: Any) -> 'Span':
        """Set a tag on the span."""
        self._tags[key] = str(value)
        return self
    
    def set_status(self, status: SpanStatus, message: Optional[str] = None) -> 'Span':
        """Set the span status."""
        self._status = status
        self._status_message = message
        
        # Set error tag if status is error
        if status == SpanStatus.ERROR:
            self._tags['error'] = 'true'
            if message:
                self._tags['error.message'] = message
        
        return self
    
    def log(self, **kwargs) -> 'Span':
        """Log structured data to the span."""
        annotation = {
            'timestamp': int(time.time() * 1_000_000),  # microseconds
            'value': str(kwargs)
        }
        self._annotations.append(annotation)
        return self
    
    def finish(self) -> None:
        """Finish the span."""
        if self._finished:
            return
        
        self._end_time = time.time()
        self._finished = True
        
        # Report to tracer
        self._tracer._report_span(self)
    
    def __enter__(self) -> 'Span':
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        if exc_type is not None:
            self.set_status(SpanStatus.ERROR, str(exc_val))
        self.finish()
    
    def to_zipkin_span(self) -> Dict[str, Any]:
        """Convert to Zipkin span format."""
        duration = (self._end_time or time.time()) - self._start_time
        
        span_data = {
            'traceId': self._context.trace_id.replace('-', ''),
            'id': self._context.span_id.replace('-', ''),
            'name': self._operation_name,
            'timestamp': int(self._start_time * 1_000_000),  # microseconds
            'duration': int(duration * 1_000_000),  # microseconds
            'localEndpoint': {
                'serviceName': self._tracer.service_name
            },
            'tags': self._tags,
            'annotations': self._annotations
        }
        
        if self._context.parent_span_id:
            span_data['parentId'] = self._context.parent_span_id.replace('-', '')
        
        # Set span kind
        if self._kind == SpanKind.CLIENT:
            span_data['kind'] = 'CLIENT'
        elif self._kind == SpanKind.SERVER:
            span_data['kind'] = 'SERVER'
        elif self._kind == SpanKind.PRODUCER:
            span_data['kind'] = 'PRODUCER'
        elif self._kind == SpanKind.CONSUMER:
            span_data['kind'] = 'CONSUMER'
        
        return span_data


class ZipkinTracer(Tracer):
    """Zipkin tracer implementation."""
    
    def __init__(self, 
                 service_name: str = "py-micro-service",
                 zipkin_endpoint: str = "http://localhost:9411",
                 sample_rate: float = 1.0,
                 **kwargs):
        self.service_name = service_name
        self.zipkin_endpoint = zipkin_endpoint.rstrip('/')
        self.sample_rate = sample_rate
        self._spans: List[ZipkinSpan] = []
        self._batch_size = kwargs.get('batch_size', 100)
        self._flush_interval = kwargs.get('flush_interval', 5.0)
        self._last_flush = time.time()
    
    def start_span(self, 
                   operation_name: str, 
                   parent: Optional[Union[Span, SpanContext]] = None,
                   kind: SpanKind = SpanKind.INTERNAL,
                   **kwargs) -> Span:
        """Start a new span."""
        # Check sampling
        if self.sample_rate < 1.0:
            import random
            if random.random() > self.sample_rate:
                # Return no-op span
                from .trace import NoOpSpan, SpanContext as NoOpSpanContext
                return NoOpSpan(NoOpSpanContext(str(uuid.uuid4()), str(uuid.uuid4())))
        
        # Generate context
        if parent:
            if isinstance(parent, Span):
                parent_ctx = parent.context()
                trace_id = parent_ctx.trace_id
                parent_span_id = parent_ctx.span_id
            else:
                trace_id = parent.trace_id
                parent_span_id = parent.span_id
        else:
            trace_id = str(uuid.uuid4()).replace('-', '')
            parent_span_id = None
        
        context = SpanContext(
            trace_id=trace_id,
            span_id=str(uuid.uuid4()).replace('-', ''),
            parent_span_id=parent_span_id
        )
        
        span = ZipkinSpan(self, operation_name, context, kind)
        
        # Set service name tag
        span.set_tag('service.name', self.service_name)
        
        return span
    
    def extract(self, carrier: Dict[str, str]) -> Optional[SpanContext]:
        """Extract span context from carrier."""
        # Zipkin B3 propagation
        trace_id = carrier.get('x-b3-traceid') or carrier.get('b3-traceid')
        span_id = carrier.get('x-b3-spanid') or carrier.get('b3-spanid')
        parent_span_id = carrier.get('x-b3-parentspanid') or carrier.get('b3-parentspanid')
        
        # Also check single B3 header
        b3_header = carrier.get('b3')
        if b3_header and not trace_id:
            try:
                parts = b3_header.split('-')
                if len(parts) >= 2:
                    trace_id = parts[0]
                    span_id = parts[1]
                    if len(parts) > 2 and parts[2] != '0':
                        parent_span_id = parts[2]
            except (ValueError, IndexError):
                pass
        
        # Fallback to standard headers
        if not trace_id:
            trace_id = carrier.get('x-trace-id')
            span_id = carrier.get('x-span-id')
            parent_span_id = carrier.get('x-parent-span-id')
        
        if trace_id and span_id:
            return SpanContext(
                trace_id=trace_id,
                span_id=span_id,
                parent_span_id=parent_span_id
            )
        
        return None
    
    def inject(self, span_context: SpanContext, carrier: Dict[str, str]) -> None:
        """Inject span context into carrier."""
        # Zipkin B3 propagation
        carrier['x-b3-traceid'] = span_context.trace_id
        carrier['x-b3-spanid'] = span_context.span_id
        carrier['x-b3-sampled'] = '1'
        
        if span_context.parent_span_id:
            carrier['x-b3-parentspanid'] = span_context.parent_span_id
        
        # Single B3 header
        b3_value = f"{span_context.trace_id}-{span_context.span_id}"
        if span_context.parent_span_id:
            b3_value += f"-1-{span_context.parent_span_id}"
        else:
            b3_value += "-1"
        carrier['b3'] = b3_value
        
        # Also set standard headers
        carrier['x-trace-id'] = span_context.trace_id
        carrier['x-span-id'] = span_context.span_id
        if span_context.parent_span_id:
            carrier['x-parent-span-id'] = span_context.parent_span_id
        
        # Inject baggage
        for key, value in span_context.baggage.items():
            carrier[f'baggage-{key}'] = value
    
    def _report_span(self, span: ZipkinSpan) -> None:
        """Report a finished span."""
        self._spans.append(span)
        
        # Check if we should flush
        if (len(self._spans) >= self._batch_size or 
            time.time() - self._last_flush >= self._flush_interval):
            asyncio.create_task(self._flush_spans())
    
    async def _flush_spans(self) -> None:
        """Flush pending spans to Zipkin."""
        if not self._spans:
            return
        
        spans_to_flush = self._spans.copy()
        self._spans.clear()
        self._last_flush = time.time()
        
        try:
            await self._send_to_zipkin(spans_to_flush)
        except Exception as e:
            # Log error but don't fail
            print(f"Failed to send spans to Zipkin: {e}")
    
    async def _send_to_zipkin(self, spans: List[ZipkinSpan]) -> None:
        """Send spans to Zipkin via HTTP."""
        import aiohttp
        import json
        
        span_data = [span.to_zipkin_span() for span in spans]
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.zipkin_endpoint}/api/v2/spans",
                json=span_data,
                headers={'Content-Type': 'application/json'}
            ) as response:
                if response.status not in (200, 202):
                    raise Exception(f"HTTP {response.status}: {await response.text()}")
    
    async def close(self) -> None:
        """Close the tracer and flush any pending spans."""
        await self._flush_spans()
    
    def string(self) -> str:
        """Return string representation."""
        return f"zipkin (endpoint: {self.zipkin_endpoint})"


def New(**kwargs) -> ZipkinTracer:
    """Create a new Zipkin Tracer instance."""
    return ZipkinTracer(**kwargs)