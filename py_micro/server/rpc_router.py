"""RPC router implementation.

This module provides RPC router functionality that matches go-micro's server/rpc_router.go
Corresponds to go-micro/server/rpc_router.go
"""

import asyncio
import inspect
import io
import traceback
from typing import Any, Callable, Dict, List, Optional, Type, Union


class RWLock:
    """A simple read-write lock implementation for asyncio."""
    
    def __init__(self):
        self._read_ready = asyncio.Condition(asyncio.Lock())
        self._readers = 0
        
    def reader(self):
        return _ReaderLock(self)
        
    def writer(self):
        return _WriterLock(self)
        
    async def acquire_read(self):
        async with self._read_ready:
            while self._readers < 0:
                await self._read_ready.wait()
            self._readers += 1
            
    async def release_read(self):
        async with self._read_ready:
            self._readers -= 1
            if self._readers == 0:
                self._read_ready.notify_all()
                
    async def acquire_write(self):
        async with self._read_ready:
            while self._readers != 0:
                await self._read_ready.wait()
            self._readers = -1
            
    async def release_write(self):
        async with self._read_ready:
            self._readers = 0
            self._read_ready.notify_all()


class _ReaderLock:
    def __init__(self, rwlock):
        self._rwlock = rwlock
        
    async def __aenter__(self):
        await self._rwlock.acquire_read()
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self._rwlock.release_read()


class _WriterLock:
    def __init__(self, rwlock):
        self._rwlock = rwlock
        
    async def __aenter__(self):
        await self._rwlock.acquire_write()
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self._rwlock.release_write()

from ..codec import codec
from ..errors import errors as merrors
from ..logger import logger as log
from . import server
from .handler import HandlerOptions, SubscriberOptions
from .options import RouterOptions, new_router_options, HandlerWrapper, SubscriberWrapper
from .rpc_request import RPCMessage, RPCRequest
from .rpc_stream import RPCStream


# Error for last stream response
ERR_LAST_STREAM_RESPONSE = Exception("EOS")


class MethodType:
    """Method type information.
    
    Corresponds to go-micro methodType struct.
    """
    
    def __init__(self, arg_type: Type, reply_type: Optional[Type], context_type: Type, method: Callable, stream: bool = False):
        """Initialize method type.
        
        Args:
            arg_type: Argument type
            reply_type: Reply type (None for streaming)
            context_type: Context type
            method: Method callable
            stream: Whether this is a streaming method
        """
        self.arg_type = arg_type
        self.reply_type = reply_type
        self.context_type = context_type
        self.method = method
        self.stream = stream
        self._lock = asyncio.Lock()


class Service:
    """Service information.
    
    Corresponds to go-micro service struct.
    """
    
    def __init__(self, typ: Type, rcvr: Any, name: str):
        """Initialize service.
        
        Args:
            typ: Service type
            rcvr: Service receiver instance
            name: Service name
        """
        self.typ = typ
        self.method: Dict[str, MethodType] = {}
        self.rcvr = rcvr
        self.name = name
    
    async def call(self, ctx: Any, router: 'Router', sending: asyncio.Lock, mtype: MethodType, 
                   req: 'Request', argv: Any, replyv: Any, cc: codec.Writer) -> Optional[Exception]:
        """Call service method.
        
        Corresponds to (s *service) call(...) error
        
        Args:
            ctx: Context
            router: Router instance
            sending: Sending lock
            mtype: Method type
            req: Request
            argv: Arguments
            replyv: Reply value
            cc: Codec writer
            
        Returns:
            Error if any
        """
        try:
            function = mtype.method
            
            r = RPCRequest(
                rcodec=cc,
                header=req.msg.header if hasattr(req, 'msg') else {}
            )
            r.service = req.msg.target if hasattr(req, 'msg') else ""
            r.content_type = req.msg.header.get("Content-Type", "") if hasattr(req, 'msg') else ""
            r.method = req.msg.method if hasattr(req, 'msg') else ""
            r.endpoint = req.msg.endpoint if hasattr(req, 'msg') else ""
            r.body = req.msg.body if hasattr(req, 'msg') else b""
            r.header = req.msg.header if hasattr(req, 'msg') else {}
            
            # Only set if not None
            if argv is not None:
                r.raw_body = argv
            
            if not mtype.stream:
                # Non-streaming method
                async def fn(ctx: Any, req: server.Request, rsp: Any) -> Optional[Exception]:
                    try:
                        # Prepare arguments based on method signature
                        sig = inspect.signature(function)
                        args = []
                        
                        # Add self if it's a bound method
                        if hasattr(function, '__self__'):
                            pass  # self is already bound
                        else:
                            args.append(self.rcvr)
                        
                        # Add context if expected
                        if 'ctx' in sig.parameters or 'context' in sig.parameters:
                            args.append(ctx)
                        
                        # Add request argument
                        args.append(argv)
                        
                        # Add response argument
                        args.append(rsp)
                        
                        # Call the function
                        if asyncio.iscoroutinefunction(function):
                            result = await function(*args)
                        else:
                            result = function(*args)
                        
                        return result
                    except Exception as e:
                        return e
                
                # Wrap the handler with router wrappers
                for wrapper in reversed(router.hdlr_wrappers):
                    fn = wrapper(fn)
                
                # Execute handler
                err = await fn(ctx, r, replyv)
                if err:
                    return err
                
                # Send response
                return await router.send_response(sending, req, replyv, cc, True)
            
            else:
                # Streaming method
                raw_stream = RPCStream(
                    request=r,
                    rcodec=cc,
                    context=ctx,
                    stream_id=req.msg.id if hasattr(req, 'msg') else ""
                )
                
                async def fn(ctx: Any, req: server.Request, stream: Any) -> Optional[Exception]:
                    try:
                        # Prepare arguments
                        sig = inspect.signature(function)
                        args = []
                        
                        # Add self if it's a bound method
                        if hasattr(function, '__self__'):
                            pass  # self is already bound
                        else:
                            args.append(self.rcvr)
                        
                        # Add context if expected
                        if 'ctx' in sig.parameters or 'context' in sig.parameters:
                            args.append(ctx)
                        
                        # Add stream
                        args.append(stream)
                        
                        # Call the function
                        if asyncio.iscoroutinefunction(function):
                            result = await function(*args)
                        else:
                            result = function(*args)
                        
                        if result:
                            return result
                        elif await raw_stream.error() in (io.EOF, Exception("unexpected EOF")):
                            return None
                        else:
                            return ERR_LAST_STREAM_RESPONSE
                    except Exception as e:
                        return e
                
                # Wrap the handler with router wrappers
                for wrapper in reversed(router.hdlr_wrappers):
                    fn = wrapper(fn)
                
                # Set stream flag
                r.stream = True
                
                # Execute handler
                return await fn(ctx, r, raw_stream)
        
        except Exception as e:
            return e
        finally:
            router.free_request(req)


class Request:
    """Request wrapper.
    
    Corresponds to go-micro request struct.
    """
    
    def __init__(self, msg: codec.Message):
        """Initialize request.
        
        Args:
            msg: Codec message
        """
        self.msg = msg
        self.next: Optional['Request'] = None


class Response:
    """Response wrapper.
    
    Corresponds to go-micro response struct.
    """
    
    def __init__(self, msg: codec.Message):
        """Initialize response.
        
        Args:
            msg: Codec message
        """
        self.msg = msg
        self.next: Optional['Response'] = None


class Router:
    """RPC router implementation.
    
    Corresponds to go-micro router struct.
    """
    
    def __init__(self, opts: RouterOptions):
        """Initialize router.
        
        Args:
            opts: Router options
        """
        self.ops = opts
        self.service_map: Dict[str, Service] = {}
        self.free_req: Optional[Request] = None
        self.free_resp: Optional[Response] = None
        self.subscribers: Dict[str, List[Any]] = {}  # topic -> [subscriber]
        self.name = ""
        
        # Handler wrappers
        self.hdlr_wrappers: List[HandlerWrapper] = []
        # Subscriber wrappers
        self.sub_wrappers: List[SubscriberWrapper] = []
        
        # Locks
        self.su = RWLock()  # protects subscribers
        self.mu = asyncio.Lock()    # protects the serviceMap
        self.req_lock = asyncio.Lock()  # protects freeReq
        self.resp_lock = asyncio.Lock() # protects freeResp
    
    def is_exported(self, name: str) -> bool:
        """Check if name is exported (starts with uppercase).
        
        Corresponds to isExported(name string) bool
        
        Args:
            name: Name to check
            
        Returns:
            True if exported
        """
        return name and name[0].isupper()
    
    def is_exported_or_builtin_type(self, t: Type) -> bool:
        """Check if type is exported or builtin.
        
        Corresponds to isExportedOrBuiltinType(t reflect.Type) bool
        
        Args:
            t: Type to check
            
        Returns:
            True if exported or builtin
        """
        # In Python, we consider all types as exportable
        return True
    
    def prepare_method(self, method: Callable, logger: log.Logger) -> Optional[MethodType]:
        """Prepare method for registration.
        
        Corresponds to prepareMethod(method reflect.Method, logger log.Logger) *methodType
        
        Args:
            method: Method to prepare
            logger: Logger instance
            
        Returns:
            MethodType if suitable, None otherwise
        """
        try:
            sig = inspect.signature(method)
            params = list(sig.parameters.values())
            
            # Method must be callable
            if not callable(method):
                return None
            
            # Check parameter count and types
            param_count = len(params)
            
            # Remove 'self' parameter if present
            if params and params[0].name == 'self':
                params = params[1:]
                param_count -= 1
            
            arg_type = None
            reply_type = None
            context_type = Any
            stream = False
            
            if param_count == 2:
                # Streaming: (context, stream)
                context_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
                arg_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else Any
                stream = True
            elif param_count == 3:
                # Non-streaming: (context, request, response)
                context_type = params[0].annotation if params[0].annotation != inspect.Parameter.empty else Any
                arg_type = params[1].annotation if params[1].annotation != inspect.Parameter.empty else Any
                reply_type = params[2].annotation if params[2].annotation != inspect.Parameter.empty else Any
            else:
                logger.log(log.LogLevel.ERROR, f"method {method.__name__} has wrong number of parameters: {param_count}")
                return None
            
            # Check return type should be error or None
            return_annotation = sig.return_annotation
            if return_annotation not in (None, type(None), inspect.Signature.empty, Exception):
                # Allow any return type in Python, but log a warning
                logger.log(log.LogLevel.WARN, f"method {method.__name__} return type may not be error-compatible")
            
            return MethodType(
                arg_type=arg_type,
                reply_type=reply_type,
                context_type=context_type,
                method=method,
                stream=stream
            )
        
        except Exception as e:
            logger.log(log.LogLevel.ERROR, f"failed to prepare method {method.__name__}: {e}")
            return None
    
    async def send_response(self, sending: asyncio.Lock, req: Request, reply: Any, 
                           cc: codec.Writer, last: bool) -> Optional[Exception]:
        """Send response.
        
        Corresponds to (router *router) sendResponse(...) error
        
        Args:
            sending: Sending lock
            req: Request
            reply: Reply data
            cc: Codec writer
            last: Whether this is the last response
            
        Returns:
            Error if any
        """
        try:
            msg = codec.Message()
            msg.type = codec.MessageType.RESPONSE
            resp = self.get_response()
            resp.msg = msg
            
            resp.msg.id = req.msg.id
            
            async with sending:
                err = cc.write(resp.msg, reply)
            
            self.free_response(resp)
            return err
        except Exception as e:
            return e
    
    def prepare_context(self, ctx: Any, context_type: Type) -> Any:
        """Prepare context value.
        
        Corresponds to (m *methodType) prepareContext(ctx context.Context) reflect.Value
        
        Args:
            ctx: Context
            context_type: Expected context type
            
        Returns:
            Prepared context
        """
        if ctx is not None:
            return ctx
        return None
    
    async def get_request(self) -> Request:
        """Get request from pool.
        
        Corresponds to (router *router) getRequest() *request
        
        Returns:
            Request instance
        """
        async with self.req_lock:
            req = self.free_req
            if req is None:
                req = Request(codec.Message())
            else:
                self.free_req = req.next
                req.msg = codec.Message()
                req.next = None
            return req
    
    def free_request(self, req: Request) -> None:
        """Free request to pool.
        
        Corresponds to (router *router) freeRequest(req *request)
        
        Args:
            req: Request to free
        """
        async def _free():
            async with self.req_lock:
                req.next = self.free_req
                self.free_req = req
        
        asyncio.create_task(_free())
    
    def get_response(self) -> Response:
        """Get response from pool.
        
        Corresponds to (router *router) getResponse() *response
        
        Returns:
            Response instance
        """
        # Synchronous version for simplicity
        resp = self.free_resp
        if resp is None:
            resp = Response(codec.Message())
        else:
            self.free_resp = resp.next
            resp.msg = codec.Message()
            resp.next = None
        return resp
    
    def free_response(self, resp: Response) -> None:
        """Free response to pool.
        
        Corresponds to (router *router) freeResponse(resp *response)
        
        Args:
            resp: Response to free
        """
        resp.next = self.free_resp
        self.free_resp = resp
    
    async def read_request(self, r: server.Request) -> tuple[Optional[Service], Optional[MethodType], 
                                                            Optional[Request], Any, Any, bool, Optional[Exception]]:
        """Read request.
        
        Corresponds to (router *router) readRequest(r Request) (...)
        
        Args:
            r: Server request
            
        Returns:
            Tuple of (service, method_type, request, argv, replyv, keep_reading, error)
        """
        try:
            cc = r.get_codec()
            
            service, mtype, req, keep_reading, err = await self.read_header(cc)
            if err:
                if not keep_reading:
                    return None, None, None, None, None, False, err
                # Discard body
                cc.read_body(None)
                return None, None, None, None, None, keep_reading, err
            
            # Is it a streaming request? Then we don't read the body
            if mtype.stream:
                if getattr(cc, 'string', lambda: "")() != "grpc":
                    cc.read_body(None)
                return service, mtype, req, None, None, keep_reading, None
            
            # Decode the argument value
            argv = None
            if mtype.arg_type:
                try:
                    argv = mtype.arg_type()
                except:
                    argv = None
            
            # Read body
            err = cc.read_body(argv)
            if err:
                return None, None, None, None, None, keep_reading, err
            
            # Prepare reply value
            replyv = None
            if not mtype.stream and mtype.reply_type:
                try:
                    replyv = mtype.reply_type()
                except:
                    replyv = None
            
            return service, mtype, req, argv, replyv, keep_reading, None
        
        except Exception as e:
            return None, None, None, None, None, False, e
    
    async def read_header(self, cc: codec.Reader) -> tuple[Optional[Service], Optional[MethodType], 
                                                          Optional[Request], bool, Optional[Exception]]:
        """Read request header.
        
        Corresponds to (router *router) readHeader(cc codec.Reader) (...)
        
        Args:
            cc: Codec reader
            
        Returns:
            Tuple of (service, method_type, request, keep_reading, error)
        """
        try:
            # Grab the request header
            msg = codec.Message()
            msg.type = codec.MessageType.REQUEST
            req = await self.get_request()
            req.msg = msg
            
            err = cc.read_header(msg, msg.type)
            if err:
                if err in (io.EOF, Exception("unexpected EOF")):
                    return None, None, None, False, err
                return None, None, None, False, Exception(f"rpc: router cannot decode request: {err}")
            
            # We read the header successfully
            keep_reading = True
            
            # Parse service/method from endpoint
            service_method = req.msg.endpoint.split(".", 1)
            if len(service_method) != 2:
                return None, None, None, keep_reading, Exception(f"rpc: service/endpoint request ill-formed: {req.msg.endpoint}")
            
            # Look up the request
            async with self.mu:
                service = self.service_map.get(service_method[0])
            
            if service is None:
                return None, None, None, keep_reading, Exception(f"rpc: can't find service {service_method[0]}")
            
            mtype = service.method.get(service_method[1])
            if mtype is None:
                return None, None, None, keep_reading, Exception(f"rpc: can't find method {service_method[1]}")
            
            return service, mtype, req, keep_reading, None
        
        except Exception as e:
            return None, None, None, False, e
    
    def new_handler(self, h: Any, opts: List[HandlerOptions] = None) -> server.Handler:
        """Create new handler.
        
        Corresponds to (router *router) NewHandler(h interface{}, opts ...HandlerOption) Handler
        
        Args:
            h: Handler instance
            opts: Handler options
            
        Returns:
            Handler instance
        """
        from .handler import new_rpc_handler
        return new_rpc_handler(h, opts or [])
    
    async def handle(self, h: server.Handler) -> Optional[Exception]:
        """Register handler.
        
        Corresponds to (router *router) Handle(h Handler) error
        
        Args:
            h: Handler to register
            
        Returns:
            Error if any
        """
        try:
            async with self.mu:
                if not h.name():
                    return Exception("rpc.Handle: handler has no name")
                
                if not self.is_exported(h.name()):
                    return Exception(f"rpc.Handle: type {h.name()} is not exported")
                
                rcvr = h.handler()
                s = Service(
                    typ=type(rcvr),
                    rcvr=rcvr,
                    name=h.name()
                )
                
                # Check if service already exists
                if h.name() in self.service_map:
                    return Exception(f"rpc.Handle: service already defined: {h.name()}")
                
                # Install the methods
                for method_name in dir(rcvr):
                    if method_name.startswith('_'):
                        continue
                    
                    method = getattr(rcvr, method_name)
                    if callable(method):
                        mt = self.prepare_method(method, self.ops.logger)
                        if mt:
                            s.method[method_name] = mt
                
                # Check there are methods
                if not s.method:
                    return Exception(f"rpc Register: type {s.name} has no exported methods of suitable type")
                
                # Save handler
                self.service_map[s.name] = s
                
                return None
        
        except Exception as e:
            return e
    
    async def serve_request(self, ctx: Any, r: server.Request, rsp: server.Response) -> Optional[Exception]:
        """Serve request.
        
        Corresponds to (router *router) ServeRequest(ctx context.Context, r Request, rsp Response) error
        
        Args:
            ctx: Context
            r: Request
            rsp: Response
            
        Returns:
            Error if any
        """
        try:
            sending = asyncio.Lock()
            service, mtype, req, argv, replyv, keep_reading, err = await self.read_request(r)
            
            if err:
                if not keep_reading:
                    return err
                # Send a response if we actually managed to read a header
                if req:
                    self.free_request(req)
                return err
            
            return await service.call(ctx, self, sending, mtype, req, argv, replyv, rsp.get_codec())
        
        except Exception as e:
            return e
    
    def new_subscriber(self, topic: str, handler: Any, opts: List[SubscriberOptions] = None) -> server.Subscriber:
        """Create new subscriber.
        
        Corresponds to (router *router) NewSubscriber(topic string, handler interface{}, opts ...SubscriberOption) Subscriber
        
        Args:
            topic: Topic name
            handler: Handler function
            opts: Subscriber options
            
        Returns:
            Subscriber instance
        """
        from .subscriber import new_subscriber
        return new_subscriber(topic, handler, opts or [])
    
    async def subscribe(self, s: server.Subscriber) -> Optional[Exception]:
        """Register subscriber.
        
        Corresponds to (router *router) Subscribe(s Subscriber) error
        
        Args:
            s: Subscriber to register
            
        Returns:
            Error if any
        """
        try:
            # Validate subscriber
            if not hasattr(s, 'handlers') or not s.handlers:
                return Exception("invalid subscriber: no handler functions")
            
            async with self.su.writer():
                # Append to subscribers
                topic = s.topic()
                if topic not in self.subscribers:
                    self.subscribers[topic] = []
                self.subscribers[topic].append(s)
            
            return None
        
        except Exception as e:
            return e
    
    async def process_message(self, ctx: Any, msg: server.Message) -> Optional[Exception]:
        """Process message.
        
        Corresponds to (router *router) ProcessMessage(ctx context.Context, msg Message) error
        
        Args:
            ctx: Context
            msg: Message to process
            
        Returns:
            Error if any
        """
        try:
            # Get the subscribers by topic
            async with self.su.reader():
                subs = self.subscribers.get(msg.topic_name(), [])
            
            if not subs:
                self.ops.logger.log(log.LogLevel.WARN, f"Subscriber not found for topic {msg.topic_name()}")
                return None
            
            err_results = []
            
            # We may have multiple subscribers for the topic
            for sub in subs:
                # We may have multiple handlers per subscriber
                for handler in getattr(sub, 'handlers', []):
                    try:
                        # Get the handler
                        req = None
                        
                        # Check handler type and create request
                        if hasattr(handler, 'req_type'):
                            try:
                                req = handler.req_type()
                            except:
                                req = None
                        
                        cc = msg.get_codec()
                        
                        # Read the header (mostly a noop)
                        err = cc.read_header(codec.Message(), codec.MessageType.EVENT)
                        if err:
                            return err
                        
                        # Read the body into the handler request value
                        err = cc.read_body(req)
                        if err:
                            return err
                        
                        # Create the handler function
                        async def fn(ctx: Any, msg: server.Message) -> Optional[Exception]:
                            try:
                                # Prepare arguments
                                args = []
                                
                                # Add receiver if not a function
                                if hasattr(sub, 'rcvr'):
                                    args.append(sub.rcvr)
                                
                                # Add context if expected
                                if hasattr(handler, 'ctx_type') and handler.ctx_type:
                                    args.append(ctx)
                                
                                # Add payload
                                args.append(msg.get_payload())
                                
                                # Execute the handler
                                if asyncio.iscoroutinefunction(handler.method):
                                    result = await handler.method(*args)
                                else:
                                    result = handler.method(*args)
                                
                                return result
                            except Exception as e:
                                return e
                        
                        # Wrap with subscriber wrappers
                        for wrapper in reversed(self.sub_wrappers):
                            fn = wrapper(fn)
                        
                        # Create new RPC message
                        rpc_msg = RPCMessage()
                        rpc_msg.topic = msg.topic_name()
                        rpc_msg.content_type = msg.content_type_value()
                        rpc_msg.payload = req
                        rpc_msg.header = msg.get_header()
                        rpc_msg.body = msg.get_body()
                        
                        # Execute the message handler
                        err = await fn(ctx, rpc_msg)
                        if err:
                            err_results.append(str(err))
                    
                    except Exception as e:
                        err_results.append(str(e))
            
            # If errors occurred, return them
            if err_results:
                return merrors.internal_server_error("go.micro.server", f"subscriber error: {'; '.join(err_results)}")
            
            return None
        
        except Exception as e:
            # Recover any panics
            self.ops.logger.log(log.LogLevel.ERROR, f"panic recovered: {e}")
            self.ops.logger.log(log.LogLevel.ERROR, traceback.format_exc())
            return merrors.internal_server_error("go.micro.server", f"panic recovered: {e}")


class RPCRouter:
    """RPC router wrapper.
    
    Corresponds to go-micro rpcRouter struct.
    """
    
    def __init__(self, h: Callable, m: Callable):
        """Initialize RPC router.
        
        Args:
            h: Handler function
            m: Message function
        """
        self.h = h
        self.m = m
    
    async def process_message(self, ctx: Any, msg: server.Message) -> Optional[Exception]:
        """Process message.
        
        Corresponds to (r rpcRouter) ProcessMessage(ctx context.Context, msg Message) error
        
        Args:
            ctx: Context
            msg: Message
            
        Returns:
            Error if any
        """
        return await self.m(ctx, msg)
    
    async def serve_request(self, ctx: Any, req: server.Request, rsp: server.Response) -> Optional[Exception]:
        """Serve request.
        
        Corresponds to (r rpcRouter) ServeRequest(ctx context.Context, req Request, rsp Response) error
        
        Args:
            ctx: Context
            req: Request
            rsp: Response
            
        Returns:
            Error if any
        """
        return await self.h(ctx, req, rsp)


def new_rpc_router(*opts) -> Router:
    """Create new RPC router.
    
    Corresponds to newRpcRouter(opts ...RouterOption) *router
    
    Args:
        *opts: Router options
        
    Returns:
        Router instance
    """
    return Router(new_router_options(*opts))