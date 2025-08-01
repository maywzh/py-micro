"""OpenTelemetry tracing wrapper for py-micro."""

import asyncio
import functools
from typing import Any, Dict, Optional, Callable, Union
from datetime import datetime
import uuid

from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.propagate import inject, extract
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
OPENTELEMETRY_AVAILABLE = True

from ..wrapper import Wrapper
from ..metadata import Metadata


class TracingConfig:
    """Tracing configuration."""
    
    def __init__(
        self,
        service_name: str = "py-micro-service",
        service_version: str = "1.0.0",
        exporter_type: str = "console",  # console, jaeger, otlp
        jaeger_endpoint: Optional[str] = None,
        otlp_endpoint: Optional[str] = None,
        sample_rate: float = 1.0,
        max_tag_value_length: int = 256,
        enabled: bool = True
    ):
        """Initialize tracing config."""
        self.service_name = service_name
        self.service_version = service_version
        self.exporter_type = exporter_type
        self.jaeger_endpoint = jaeger_endpoint or "http://localhost:14268/api/traces"
        self.otlp_endpoint = otlp_endpoint or "http://localhost:4317"
        self.sample_rate = sample_rate
        self.max_tag_value_length = max_tag_value_length
        self.enabled = enabled


def init_tracing(config: TracingConfig):
    """Initialize tracing with the given config."""
    if not OPENTELEMETRY_AVAILABLE:
        print("Warning: OpenTelemetry not available. Install with: pip install opentelemetry-api opentelemetry-sdk")
        return

    # Create resource
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: config.service_name,
        ResourceAttributes.SERVICE_VERSION: config.service_version,
    })

    # Create tracer provider
    tracer_provider = TracerProvider(resource=resource)

    # Setup exporter
    if config.exporter_type == "jaeger":
        exporter = JaegerExporter(
            endpoint=config.jaeger_endpoint,
        )
    elif config.exporter_type == "otlp":
        exporter = OTLPSpanExporter(
            endpoint=config.otlp_endpoint,
        )
    else:
        # Console exporter for development
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter
        exporter = ConsoleSpanExporter()

    # Add span processor
    span_processor = BatchSpanProcessor(exporter)
    tracer_provider.add_span_processor(span_processor)

    # Set global tracer provider
    trace.set_tracer_provider(tracer_provider)


class TracingWrapper(Wrapper):
    """OpenTelemetry tracing wrapper."""
    
    def __init__(self, config: Optional[TracingConfig] = None):
        """Initialize tracing wrapper."""
        super().__init__()
        self.config = config or TracingConfig()
        self.tracer: Optional[Any] = None
        self.propagator = TraceContextTextMapPropagator() if OPENTELEMETRY_AVAILABLE else None
        
        if OPENTELEMETRY_AVAILABLE and self.config.enabled:
            self._setup_tracing()
    
    def _setup_tracing(self) -> None:
        """Setup OpenTelemetry tracing."""
        if not OPENTELEMETRY_AVAILABLE:
            print("Warning: OpenTelemetry not available. Install with: pip install opentelemetry-api opentelemetry-sdk")
            return
        
        # Create resource
        resource = Resource.create({
            ResourceAttributes.SERVICE_NAME: self.config.service_name,
            ResourceAttributes.SERVICE_VERSION: self.config.service_version,
        })
        
        # Create tracer provider
        tracer_provider = TracerProvider(resource=resource)
        
        # Setup exporter
        if self.config.exporter_type == "jaeger":
            exporter = JaegerExporter(
                endpoint=self.config.jaeger_endpoint,
            )
        elif self.config.exporter_type == "otlp":
            exporter = OTLPSpanExporter(
                endpoint=self.config.otlp_endpoint,
            )
        else:
            # Console exporter for development
            from opentelemetry.sdk.trace.export import ConsoleSpanExporter
            exporter = ConsoleSpanExporter()
        
        # Add span processor
        span_processor = BatchSpanProcessor(exporter)
        tracer_provider.add_span_processor(span_processor)
        
        # Set global tracer provider
        trace.set_tracer_provider(tracer_provider)
        
        # Get tracer
        self.tracer = trace.get_tracer(
            __name__,
            version=self.config.service_version
        )
    
    def _extract_trace_context(self, metadata: Metadata) -> Optional[Any]:
        """Extract trace context from metadata."""
        if not self.propagator or not metadata:
            return None
        
        # Convert metadata to carrier format
        carrier = {}
        for key, value in metadata.items():
            if isinstance(value, str):
                carrier[key] = value
        
        return extract(carrier)
    
    def _inject_trace_context(self, metadata: Metadata) -> None:
        """Inject trace context into metadata."""
        if not self.propagator or not metadata:
            return
        
        # Create carrier
        carrier = {}
        inject(carrier)
        
        # Add to metadata
        for key, value in carrier.items():
            metadata[key] = value
    
    def _create_span_attributes(self, **kwargs) -> Dict[str, Any]:
        """Create span attributes."""
        attributes = {}
        
        for key, value in kwargs.items():
            if value is not None:
                # Truncate long values
                if isinstance(value, str) and len(value) > self.config.max_tag_value_length:
                    value = value[:self.config.max_tag_value_length] + "..."
                attributes[key] = value
        
        return attributes
    
    async def call_handler(self, handler: Callable, request: Any, metadata: Metadata) -> Any:
        """Wrap handler call with tracing."""
        if not self.tracer or not self.config.enabled:
            return await handler(request, metadata)
        
        # Extract trace context
        context = self._extract_trace_context(metadata)
        
        # Create span attributes
        attributes = self._create_span_attributes(
            handler_name=getattr(handler, '__name__', 'unknown'),
            request_id=str(uuid.uuid4()),
            timestamp=datetime.now().isoformat()
        )
        
        # Start span
        with self.tracer.start_as_current_span(
            f"handler.{getattr(handler, '__name__', 'unknown')}",
            context=context,
            attributes=attributes
        ) as span:
            try:
                # Inject trace context for downstream calls
                self._inject_trace_context(metadata)
                
                # Call handler
                result = await handler(request, metadata)
                
                # Add success attributes
                span.set_attribute("success", True)
                
                return result
            
            except Exception as e:
                # Record exception
                span.record_exception(e)
                span.set_attribute("success", False)
                span.set_attribute("error.message", str(e))
                span.set_attribute("error.type", type(e).__name__)
                
                raise
    
    async def call_client(self, client_call: Callable, request: Any, metadata: Metadata) -> Any:
        """Wrap client call with tracing."""
        if not self.tracer or not self.config.enabled:
            return await client_call(request, metadata)
        
        # Create span attributes
        attributes = self._create_span_attributes(
            client_call=getattr(client_call, '__name__', 'unknown'),
            request_id=str(uuid.uuid4()),
            timestamp=datetime.now().isoformat()
        )
        
        # Start span
        with self.tracer.start_as_current_span(
            f"client.{getattr(client_call, '__name__', 'unknown')}",
            attributes=attributes
        ) as span:
            try:
                # Inject trace context
                self._inject_trace_context(metadata)
                
                # Make client call
                result = await client_call(request, metadata)
                
                # Add success attributes
                span.set_attribute("success", True)
                
                return result
            
            except Exception as e:
                # Record exception
                span.record_exception(e)
                span.set_attribute("success", False)
                span.set_attribute("error.message", str(e))
                span.set_attribute("error.type", type(e).__name__)
                
                raise
    
    def trace_function(self, name: Optional[str] = None):
        """Decorator to trace functions."""
        def decorator(func: Callable) -> Callable:
            if not self.tracer or not self.config.enabled:
                return func
            
            span_name = name or f"function.{func.__name__}"
            
            if asyncio.iscoroutinefunction(func):
                @functools.wraps(func)
                async def async_wrapper(*args, **kwargs):
                    attributes = self._create_span_attributes(
                        function_name=func.__name__,
                        args_count=len(args),
                        kwargs_count=len(kwargs)
                    )
                    
                    with self.tracer.start_as_current_span(
                        span_name,
                        attributes=attributes
                    ) as span:
                        try:
                            result = await func(*args, **kwargs)
                            span.set_attribute("success", True)
                            return result
                        except Exception as e:
                            span.record_exception(e)
                            span.set_attribute("success", False)
                            raise
                
                return async_wrapper
            else:
                @functools.wraps(func)
                def sync_wrapper(*args, **kwargs):
                    attributes = self._create_span_attributes(
                        function_name=func.__name__,
                        args_count=len(args),
                        kwargs_count=len(kwargs)
                    )
                    
                    with self.tracer.start_as_current_span(
                        span_name,
                        attributes=attributes
                    ) as span:
                        try:
                            result = func(*args, **kwargs)
                            span.set_attribute("success", True)
                            return result
                        except Exception as e:
                            span.record_exception(e)
                            span.set_attribute("success", False)
                            raise
                
                return sync_wrapper
        
        return decorator
    
    def create_span(self, name: str, **attributes) -> Any:
        """Create a new span."""
        if not self.tracer or not self.config.enabled:
            return None
        
        span_attributes = self._create_span_attributes(**attributes)
        return self.tracer.start_span(name, attributes=span_attributes)
    
    def get_current_span(self) -> Optional[Any]:
        """Get current active span."""
        if not OPENTELEMETRY_AVAILABLE or not self.config.enabled:
            return None
        
        return trace.get_current_span()
    
    def add_span_attribute(self, key: str, value: Any) -> None:
        """Add attribute to current span."""
        span = self.get_current_span()
        if span:
            span.set_attribute(key, value)
    
    def add_span_event(self, name: str, attributes: Optional[Dict[str, Any]] = None) -> None:
        """Add event to current span."""
        span = self.get_current_span()
        if span:
            span.add_event(name, attributes or {})


# Global tracing instance
_default_tracer: Optional[TracingWrapper] = None


def get_tracer(config: Optional[TracingConfig] = None) -> TracingWrapper:
    """Get global tracer instance."""
    global _default_tracer
    if _default_tracer is None:
        _default_tracer = TracingWrapper(config)
    return _default_tracer


def set_tracer(tracer: TracingWrapper) -> None:
    """Set global tracer."""
    global _default_tracer
    _default_tracer = tracer


# Convenience functions
def trace(name: Optional[str] = None):
    """Decorator to trace functions."""
    return get_tracer().trace_function(name)


def create_span(name: str, **attributes) -> Any:
    """Create a new span."""
    return get_tracer().create_span(name, **attributes)


def get_current_span() -> Optional[Any]:
    """Get current active span."""
    return get_tracer().get_current_span()


def add_span_attribute(key: str, value: Any) -> None:
    """Add attribute to current span."""
    get_tracer().add_span_attribute(key, value)


def add_span_event(name: str, attributes: Optional[Dict[str, Any]] = None) -> None:
    """Add event to current span."""
    get_tracer().add_span_event(name, attributes)