"""Package wrapper provides client and server wrappers"""

import time
from typing import Any, Callable, Dict, Optional, Union
from functools import wraps


from py_micro.client import Client, Request, Stream, Message, CallOption, PublishOption
from py_micro.server import HandlerFunc, Request as ServerRequest, HandlerWrapper
from py_micro.metadata import Metadata, get_metadata, set_metadata, merge_context
from py_micro.auth import Auth, BearerScheme
from py_micro.debug.stats import Stats
from py_micro.debug.trace import Tracer, Span, SpanType
from py_micro.transport.headers import Prefix, Namespace


class FromServiceWrapper:
    """FromServiceWrapper wraps a client to inject service metadata."""
    
    def __init__(self, client: Client, headers: Metadata):
        """
        Initialize the wrapper.
        
        Args:
            client: Client to wrap
            headers: Headers to inject
        """
        self.client = client
        self.headers = headers
    
    def _set_headers(self, ctx):
        """Set headers in context without overwriting existing keys."""
        return merge_context(ctx, self.headers, overwrite=False)
    
    def call(self, ctx, req: Request, rsp, *opts: CallOption):
        """Call with injected headers."""
        ctx = self._set_headers(ctx)
        return self.client.call(ctx, req, rsp, *opts)
    
    def stream(self, ctx, req: Request, *opts: CallOption) -> Stream:
        """Stream with injected headers."""
        ctx = self._set_headers(ctx)
        return self.client.stream(ctx, req, *opts)
    
    def publish(self, ctx, msg: Message, *opts: PublishOption):
        """Publish with injected headers."""
        ctx = self._set_headers(ctx)
        return self.client.publish(ctx, msg, *opts)


def from_service(name: str, client: Client) -> FromServiceWrapper:
    """
    FromService wraps a client to inject service and auth metadata.
    
    Args:
        name: Service name to inject
        client: Client to wrap
        
    Returns:
        Wrapped client with service metadata
    """
    headers = Metadata({
        f"{Prefix}From-Service": name
    })
    return FromServiceWrapper(client, headers)


def handler_stats(stats: Stats) -> HandlerWrapper:
    """
    HandlerStats wraps a server handler to generate request/error stats.
    
    Args:
        stats: Stats recorder
        
    Returns:
        Handler wrapper function
    """
    def wrapper(handler: HandlerFunc) -> HandlerFunc:
        @wraps(handler)
        def wrapped_handler(ctx, req: ServerRequest, rsp):
            # Execute the handler
            err = None
            try:
                result = handler(ctx, req, rsp)
                return result
            except Exception as e:
                err = e
                raise
            finally:
                # Record the stats
                if hasattr(stats, 'record'):
                    stats.record(err)
        
        return wrapped_handler
    return wrapper


class TraceWrapper:
    """TraceWrapper wraps a client to add tracing."""
    
    def __init__(self, client: Client, tracer: Tracer, name: str):
        """
        Initialize the trace wrapper.
        
        Args:
            client: Client to wrap
            tracer: Tracer instance
            name: Service name
        """
        self.client = client
        self.tracer = tracer
        self.name = name
    
    def call(self, ctx, req: Request, rsp, *opts: CallOption):
        """Call with tracing."""
        span_name = f"{req.service()}.{req.endpoint()}"
        
        if hasattr(self.tracer, 'start'):
            new_ctx, span = self.tracer.start(ctx, span_name)
            if hasattr(span, 'type'):
                span.type = SpanType.REQUEST_OUTBOUND
        else:
            new_ctx = ctx
            span = None
        
        try:
            result = self.client.call(new_ctx, req, rsp, *opts)
            return result
        except Exception as err:
            if span and hasattr(span, 'metadata'):
                span.metadata["error"] = str(err)
            raise
        finally:
            if span and hasattr(self.tracer, 'finish'):
                self.tracer.finish(span)


def trace_call(name: str, tracer: Tracer, client: Client) -> TraceWrapper:
    """
    TraceCall is a call tracing wrapper.
    
    Args:
        name: Service name
        tracer: Tracer instance
        client: Client to wrap
        
    Returns:
        Wrapped client with tracing
    """
    return TraceWrapper(client, tracer, name)


def trace_handler(tracer: Tracer) -> HandlerWrapper:
    """
    TraceHandler wraps a server handler to perform tracing.
    
    Args:
        tracer: Tracer instance
        
    Returns:
        Handler wrapper function
    """
    def wrapper(handler: HandlerFunc) -> HandlerFunc:
        @wraps(handler)
        def wrapped_handler(ctx, req: ServerRequest, rsp):
            # Don't store traces for debug endpoints
            if req.endpoint().startswith("Debug."):
                return handler(ctx, req, rsp)
            
            span_name = f"{req.service()}.{req.endpoint()}"
            
            if hasattr(tracer, 'start'):
                new_ctx, span = tracer.start(ctx, span_name)
                if hasattr(span, 'type'):
                    span.type = SpanType.REQUEST_INBOUND
            else:
                new_ctx = ctx
                span = None
            
            try:
                result = handler(new_ctx, req, rsp)
                return result
            except Exception as err:
                if span and hasattr(span, 'metadata'):
                    span.metadata["error"] = str(err)
                raise
            finally:
                if span and hasattr(tracer, 'finish'):
                    tracer.finish(span)
        
        return wrapped_handler
    return wrapper


class AuthWrapper:
    """AuthWrapper wraps a client to add authentication."""
    
    def __init__(self, client: Client, auth_func: Callable[[], Auth]):
        """
        Initialize the auth wrapper.
        
        Args:
            client: Client to wrap
            auth_func: Function that returns Auth instance
        """
        self.client = client
        self.auth_func = auth_func
    
    def call(self, ctx, req: Request, rsp, *opts: CallOption):
        """Call with authentication."""
        # Parse options to check for service token
        service_token = False
        for opt in opts:
            if hasattr(opt, 'service_token') and opt.service_token:
                service_token = True
                break
        
        # Check if authorization header already exists
        if get_metadata(ctx, "Authorization") and not service_token:
            return self.client.call(ctx, req, rsp, *opts)
        
        # Get auth instance
        auth = self.auth_func()
        if not auth:
            return self.client.call(ctx, req, rsp, *opts)
        
        # Set namespace header if not set
        if not get_metadata(ctx, Namespace):
            if hasattr(auth, 'options') and hasattr(auth.options(), 'namespace'):
                ctx = set_metadata(ctx, Namespace, auth.options().namespace)
        
        # Check for valid access token
        if hasattr(auth, 'options'):
            auth_opts = auth.options()
            if (hasattr(auth_opts, 'token') and auth_opts.token and 
                hasattr(auth_opts.token, 'expired') and not auth_opts.token.expired()):
                
                if hasattr(auth_opts.token, 'access_token'):
                    token = f"{BearerScheme}{auth_opts.token.access_token}"
                    ctx = set_metadata(ctx, "Authorization", token)
        
        return self.client.call(ctx, req, rsp, *opts)


def auth_call(auth_func: Callable[[], Auth], client: Client) -> AuthWrapper:
    """
    AuthCall wraps a client to add authentication.
    
    Args:
        auth_func: Function that returns Auth instance
        client: Client to wrap
        
    Returns:
        Wrapped client with authentication
    """
    return AuthWrapper(client, auth_func)