"""gRPC server subscriber implementation."""

import grpc
import inspect
import threading
from typing import Any, Callable, Dict, List, Optional, Type
from concurrent.futures import ThreadPoolExecutor

from ...broker import Event, Handler
from ...errors import InternalError
from ...logger import Logger
from ...metadata import new_context
from ...registry import Endpoint
from ...server import Subscriber, SubscriberOptions, SubscriberOption, Message
from .extractor import extract_sub_value
from .request import RpcMessage

# Constants
SUB_SIG = "func(context.Context, interface{}) error"
DEFAULT_CONTENT_TYPE = "application/json"


class Handler:
    """Handler represents a method handler."""
    
    def __init__(self, method: Callable, req_type: Type, ctx_type: Optional[Type] = None):
        self.method = method
        self.req_type = req_type
        self.ctx_type = ctx_type


class GrpcSubscriber(Subscriber):
    """gRPC subscriber implementation."""
    
    def __init__(self, topic: str, rcvr: Any, typ: Type, subscriber: Any, 
                 handlers: List[Handler], endpoints: List[Endpoint], 
                 opts: SubscriberOptions):
        self._topic = topic
        self._rcvr = rcvr
        self._typ = typ
        self._subscriber = subscriber
        self._handlers = handlers
        self._endpoints = endpoints
        self._opts = opts
    
    def topic(self) -> str:
        """Return subscriber topic."""
        return self._topic
    
    def subscriber(self) -> Any:
        """Return subscriber instance."""
        return self._subscriber
    
    def endpoints(self) -> List[Endpoint]:
        """Return subscriber endpoints."""
        return self._endpoints
    
    def options(self) -> SubscriberOptions:
        """Return subscriber options."""
        return self._opts


def new_subscriber(topic: str, sub: Any, *opts: SubscriberOption) -> Subscriber:
    """Create a new subscriber."""
    options = SubscriberOptions(auto_ack=True)
    
    for opt in opts:
        opt(options)
    
    endpoints = []
    handlers = []
    
    if inspect.isfunction(sub):
        # Function subscriber
        sig = inspect.signature(sub)
        params = list(sig.parameters.values())
        
        h = Handler(method=sub, req_type=None, ctx_type=None)
        
        if len(params) == 1:
            h.req_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
        elif len(params) == 2:
            h.ctx_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
            h.req_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else Any
        
        handlers.append(h)
        
        endpoints.append(Endpoint(
            name="Func",
            request=extract_sub_value(sub),
            metadata={
                "topic": topic,
                "subscriber": "true"
            }
        ))
    else:
        # Class subscriber
        cls = type(sub)
        name = cls.__name__
        
        for method_name in dir(sub):
            if method_name.startswith('_'):
                continue
            
            method = getattr(sub, method_name)
            if not callable(method):
                continue
            
            sig = inspect.signature(method)
            params = list(sig.parameters.values())
            
            # Skip 'self' parameter
            if params and params[0].name == 'self':
                params = params[1:]
            
            h = Handler(method=method, req_type=None, ctx_type=None)
            
            if len(params) == 1:
                h.req_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
            elif len(params) == 2:
                h.ctx_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
                h.req_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else Any
            
            handlers.append(h)
            
            endpoints.append(Endpoint(
                name=f"{name}.{method_name}",
                request=extract_sub_value(method),
                metadata={
                    "topic": topic,
                    "subscriber": "true"
                }
            ))
    
    return GrpcSubscriber(
        topic=topic,
        rcvr=sub,
        typ=type(sub),
        subscriber=sub,
        handlers=handlers,
        endpoints=endpoints,
        opts=options
    )


def validate_subscriber(sub: Subscriber) -> Optional[Exception]:
    """Validate subscriber signature."""
    subscriber_obj = sub.subscriber()
    
    if inspect.isfunction(subscriber_obj):
        # Function subscriber validation
        name = "Func"
        sig = inspect.signature(subscriber_obj)
        params = list(sig.parameters.values())
        
        if len(params) != 2:
            return Exception(f"subscriber {name} takes wrong number of args: {len(params)} required signature {SUB_SIG}")
        
        # Check return type
        if sig.return_annotation not in (Exception, type(None), inspect.Signature.empty):
            return Exception(f"subscriber {name} returns {sig.return_annotation} not error")
    else:
        # Class subscriber validation
        cls = type(subscriber_obj)
        name = cls.__name__
        
        for method_name in dir(subscriber_obj):
            if method_name.startswith('_'):
                continue
            
            method = getattr(subscriber_obj, method_name)
            if not callable(method):
                continue
            
            sig = inspect.signature(method)
            params = list(sig.parameters.values())
            
            # Skip 'self' parameter
            if params and params[0].name == 'self':
                params = params[1:]
            
            if len(params) != 2:
                return Exception(f"subscriber {name}.{method_name} takes wrong number of args: {len(params)} required signature {SUB_SIG}")
            
            # Check return type
            if sig.return_annotation not in (Exception, type(None), inspect.Signature.empty):
                return Exception(f"subscriber {name}.{method_name} returns {sig.return_annotation} not error")
    
    return None


def create_sub_handler(sb: GrpcSubscriber, opts: Any, logger: Logger, 
                      new_grpc_codec: Callable, wg: Optional[threading.Event] = None) -> Handler:
    """Create subscriber handler."""
    
    def handler(p: Event) -> Optional[Exception]:
        try:
            msg = p.message()
            
            # Ensure headers exist
            if msg.header is None:
                msg.header = {}
            
            ct = msg.header.get("Content-Type", "")
            if not ct:
                msg.header["Content-Type"] = DEFAULT_CONTENT_TYPE
                ct = DEFAULT_CONTENT_TYPE
            
            cf, err = new_grpc_codec(ct)
            if err:
                return err
            
            # Create context with metadata
            hdr = {k: v for k, v in msg.header.items() if k != "Content-Type"}
            ctx = new_context(hdr)
            
            # Process handlers concurrently
            results = []
            
            def process_handler(handler: Handler):
                try:
                    # Create request object
                    req_obj = None
                    if handler.req_type and handler.req_type != Any:
                        if hasattr(handler.req_type, '__call__'):
                            req_obj = handler.req_type()
                        else:
                            req_obj = {}
                    else:
                        req_obj = {}
                    
                    # Unmarshal message body
                    if hasattr(cf, 'unmarshal'):
                        err = cf.unmarshal(msg.body, req_obj)
                        if err:
                            return err
                    
                    # Create message wrapper
                    rpc_msg = RpcMessage(
                        topic=sb.topic(),
                        content_type=ct,
                        payload=req_obj,
                        header=msg.header,
                        body=msg.body,
                        codec=cf
                    )
                    
                    # Call handler method
                    if inspect.isfunction(sb.subscriber()):
                        # Function subscriber
                        if handler.ctx_type:
                            return handler.method(ctx, rpc_msg.payload())
                        else:
                            return handler.method(rpc_msg.payload())
                    else:
                        # Method subscriber
                        if handler.ctx_type:
                            return handler.method(ctx, rpc_msg.payload())
                        else:
                            return handler.method(rpc_msg.payload())
                
                except Exception as e:
                    logger.log("error", f"subscriber handler error: {e}")
                    return InternalError("go.micro.server", f"subscriber handler error: {e}")
            
            # Execute handlers
            with ThreadPoolExecutor(max_workers=len(sb._handlers)) as executor:
                futures = [executor.submit(process_handler, h) for h in sb._handlers]
                
                errors = []
                for future in futures:
                    try:
                        result = future.result()
                        if result:
                            errors.append(str(result))
                    except Exception as e:
                        errors.append(str(e))
            
            if errors:
                return Exception(f"subscriber error: {'; '.join(errors)}")
            
            return None
            
        except Exception as e:
            logger.log("error", f"panic recovered: {e}")
            return InternalError("go.micro.server", f"panic recovered: {e}")
    
    return handler


# Go-style aliases
handler = Handler
subscriber = GrpcSubscriber
newSubscriber = new_subscriber
validateSubscriber = validate_subscriber
createSubHandler = create_sub_handler