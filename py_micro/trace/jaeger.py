"""Jaeger tracer implementation for py-micro.

Provides Jaeger-based distributed tracing.
"""

import asyncio
import time
import uuid
from typing import Any, Dict, List, Optional, Union

from jaeger_client.config import Config  

from .trace import Tracer, Span, SpanContext, SpanKind, SpanStatus


class JaegerSpan(Span):
    """Jaeger span implementation."""
    
    def __init__(self, 
                 tracer: 'JaegerTracer',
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
        self._logs: List[Dict[str, Any]] = []
        self._status = SpanStatus.OK
        self._status_message: Optional[str] = None
        self._finished = False
    
    def context(self) -> SpanContext:
        """Get the span context."""
        return self._context
    
    def set_tag(self, key: str, value: Any) -> 'Span':
        """Set a tag on the span."""
        self._tags[key] = value
        return self
    
    def set_status(self, status: SpanStatus, message: Optional[str] = None) -> 'Span':
        """Set the span status."""
        self._status = status
        self._status_message = message
        
        # Set error tag if status is error
        if status == SpanStatus.ERROR:
            self._tags['error'] = True
            if message:
                self._tags['error.message'] = message
        
        return self
    
    def log(self, **kwargs) -> 'Span':
        """Log structured data to the span."""
        log_entry = {
            'timestamp': time.time(),
            **kwargs
        }
        self._logs.append(log_entry)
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
    
    def to_jaeger_span(self) -> Dict[str, Any]:
        """Convert to Jaeger span format."""
        duration = (self._end_time or time.time()) - self._start_time
        
        span_data = {
            'traceID': self._context.trace_id,
            'spanID': self._context.span_id,
            'operationName': self._operation_name,
            'startTime': int(self._start_time * 1_000_000),  # microseconds
            'duration': int(duration * 1_000_000),  # microseconds
            'tags': [
                {'key': k, 'value': v, 'type': self._get_tag_type(v)}
                for k, v in self._tags.items()
            ],
            'logs': [
                {
                    'timestamp': int(log['timestamp'] * 1_000_000),
                    'fields': [
                        {'key': k, 'value': str(v)}
                        for k, v in log.items() if k != 'timestamp'
                    ]
                }
                for log in self._logs
            ],
            'process': {
                'serviceName': self._tracer.service_name,
                'tags': []
            }
        }
        
        if self._context.parent_span_id:
            span_data['parentSpanID'] = self._context.parent_span_id
        
        return span_data
    
    def _get_tag_type(self, value: Any) -> str:
        """Get Jaeger tag type for value."""
        if isinstance(value, bool):
            return 'bool'
        elif isinstance(value, int):
            return 'number'
        elif isinstance(value, float):
            return 'number'
        else:
            return 'string'


class JaegerTracer(Tracer):
    """Jaeger tracer implementation."""
    
    def __init__(self, 
                 service_name: str = "py-micro-service",
                 agent_host: str = "localhost",
                 agent_port: int = 6831,
                 collector_endpoint: Optional[str] = None,
                 **kwargs):
        self.service_name = service_name
        self.agent_host = agent_host
        self.agent_port = agent_port
        self.collector_endpoint = collector_endpoint
        self._spans: List[JaegerSpan] = []
        self._client = None
        self._batch_size = kwargs.get('batch_size', 100)
        self._flush_interval = kwargs.get('flush_interval', 5.0)
        self._last_flush = time.time()
    
    def _get_client(self):
        """Get or create Jaeger client."""
        if self._client is None:
            config = Config(
                config={
                    'sampler': {
                        'type': 'const',
                        'param': 1,
                    },
                    'local_agent': {
                        'reporting_host': self.agent_host,
                        'reporting_port': self.agent_port,
                    },
                    'logging': True,
                },
                service_name=self.service_name,
            )
            self._client = config.initialize_tracer()
        return self._client
    
    def start_span(self, 
                   operation_name: str, 
                   parent: Optional[Union[Span, SpanContext]] = None,
                   kind: SpanKind = SpanKind.INTERNAL,
                   **kwargs) -> Span:
        """Start a new span."""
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
        
        span = JaegerSpan(self, operation_name, context, kind)
        
        # Set span kind tag
        span.set_tag('span.kind', kind.value)
        
        return span
    
    def extract(self, carrier: Dict[str, str]) -> Optional[SpanContext]:
        """Extract span context from carrier."""
        # Jaeger uses uber-trace-id header
        uber_trace_id = carrier.get('uber-trace-id')
        if uber_trace_id:
            try:
                parts = uber_trace_id.split(':')
                if len(parts) >= 2:
                    trace_id = parts[0]
                    span_id = parts[1]
                    parent_span_id = parts[2] if len(parts) > 2 and parts[2] != '0' else None
                    
                    return SpanContext(
                        trace_id=trace_id,
                        span_id=span_id,
                        parent_span_id=parent_span_id
                    )
            except (ValueError, IndexError):
                pass
        
        # Fallback to standard headers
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
        # Jaeger uber-trace-id format: {trace-id}:{span-id}:{parent-span-id}:{flags}
        uber_trace_id = f"{span_context.trace_id}:{span_context.span_id}"
        if span_context.parent_span_id:
            uber_trace_id += f":{span_context.parent_span_id}"
        else:
            uber_trace_id += ":0"
        uber_trace_id += ":1"  # sampled flag
        
        carrier['uber-trace-id'] = uber_trace_id
        
        # Also set standard headers
        carrier['x-trace-id'] = span_context.trace_id
        carrier['x-span-id'] = span_context.span_id
        if span_context.parent_span_id:
            carrier['x-parent-span-id'] = span_context.parent_span_id
        
        # Inject baggage
        for key, value in span_context.baggage.items():
            carrier[f'uberctx-{key}'] = value
    
    def _report_span(self, span: JaegerSpan) -> None:
        """Report a finished span."""
        self._spans.append(span)
        
        # Check if we should flush
        if (len(self._spans) >= self._batch_size or 
            time.time() - self._last_flush >= self._flush_interval):
            asyncio.create_task(self._flush_spans())
    
    async def _flush_spans(self) -> None:
        """Flush pending spans to Jaeger."""
        if not self._spans:
            return
        
        spans_to_flush = self._spans.copy()
        self._spans.clear()
        self._last_flush = time.time()
        
        try:
            if self.collector_endpoint:
                await self._send_to_collector(spans_to_flush)
            else:
                await self._send_to_agent(spans_to_flush)
        except Exception as e:
            # Log error but don't fail
            print(f"Failed to send spans to Jaeger: {e}")
    
    async def _send_to_collector(self, spans: List[JaegerSpan]) -> None:
        """Send spans to Jaeger collector via HTTP."""
        import aiohttp
        import json
        
        batch = {
            'spans': [span.to_jaeger_span() for span in spans]
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.collector_endpoint}/api/traces",
                json=batch,
                headers={'Content-Type': 'application/json'}
            ) as response:
                if response.status != 200:
                    raise Exception(f"HTTP {response.status}: {await response.text()}")
    
    async def _send_to_agent(self, spans: List[JaegerSpan]) -> None:
        """Send spans to Jaeger agent via UDP."""
        # This would require implementing Jaeger's Thrift protocol
        # For now, just log the spans
        print(f"Would send {len(spans)} spans to Jaeger agent at {self.agent_host}:{self.agent_port}")
    
    async def close(self) -> None:
        """Close the tracer and flush any pending spans."""
        await self._flush_spans()
        
        if self._client is not None:
            self._client.close()
    
    def string(self) -> str:
        """Return string representation."""
        return f"jaeger (service: {self.service_name})"


def New(**kwargs) -> JaegerTracer:
    """Create a new Jaeger Tracer instance."""
    return JaegerTracer(**kwargs)