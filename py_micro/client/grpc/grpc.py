"""GRPC client implementation for py-micro."""

import asyncio
import ssl
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse

import grpc
import grpc.aio

from ..client import Client, Options, Request, Response, Message, Stream
from ..client import CallOption, MessageOption, PublishOption, RequestOption
from ...broker import Broker
from ...cmd import default_clients
from ...codec.bytes import Frame
from ...errors import Error, InternalServerError
from ...metadata import Metadata
from ...registry import Node, Registry
from ...selector import Selector, ErrNotFound
from ...util.net import proxy

from .codec import default_grpc_codecs, WrapCodec, JsonCodec, ProtoCodec, BytesCodec
from .error import micro_error
from .grpc_pool import Pool


class GRPCClient(Client):
    """GRPC client implementation."""
    
    def __init__(self, opts: Optional[Options] = None):
        self.opts = opts or Options()
        self.pool = Pool()
        self._once_value = None
    
    def _secure(self, addr: str) -> Union[grpc.ChannelCredentials, None]:
        """Determine security credentials for the address."""
        # Check for TLS config in context
        if self.opts.context:
            tls_config = self.opts.context.get('tls_auth')
            if tls_config:
                return grpc.ssl_channel_credentials(
                    root_certificates=tls_config.get('root_certificates'),
                    private_key=tls_config.get('private_key'),
                    certificate_chain=tls_config.get('certificate_chain')
                )
        
        # Check if address starts with https
        if addr.startswith('https://'):
            return grpc.ssl_channel_credentials()
        
        # Parse address to check port
        try:
            parsed = urlparse(f"http://{addr}")
            port = parsed.port
            if port == 443:
                return grpc.ssl_channel_credentials()
        except Exception:
            # If no port specified, default to secure
            if ':' not in addr:
                return grpc.ssl_channel_credentials()
        
        # Default to insecure
        return None
    
    def _next(self, request: Request, opts: CallOption) -> Tuple[callable, Optional[Exception]]:
        """Get next node for the request."""
        service, address, _ = proxy(request.service(), opts.address if hasattr(opts, 'address') else [])
        
        # Return remote address if provided
        if address:
            def next_func():
                return Node(address=address[0]), None
            return next_func, None
        
        # Get next nodes from selector
        try:
            next_func, err = self.opts.selector.select(service, **opts.select_options if hasattr(opts, 'select_options') else {})
            if err:
                if err == ErrNotFound:
                    return None, InternalServerError("go.micro.client", f"service {service}: {err}")
                return None, InternalServerError("go.micro.client", f"error selecting {service} node: {err}")
            return next_func, None
        except Exception as e:
            return None, InternalServerError("go.micro.client", f"error selecting {service} node: {e}")
    
    async def _call(self, ctx: Dict[str, Any], node: Node, req: Request, 
                   rsp: Any, opts: CallOption) -> Optional[Exception]:
        """Make a GRPC call."""
        if not grpc:
            return Error("grpc not available")
        
        header = {}
        address = node.address
        
        # Extract metadata from context
        if 'metadata' in ctx:
            md = ctx['metadata']
            header = {k.lower(): v for k, v in md.items()}
        
        # Set timeout in nanoseconds
        header["timeout"] = str(int(opts.request_timeout * 1000000000)) if hasattr(opts, 'request_timeout') else "30000000000"
        # Set content type
        header["x-content-type"] = req.content_type() if hasattr(req, 'content_type') else "application/grpc"
        
        # Create gRPC metadata
        md = grpc.aio.Metadata()
        for k, v in header.items():
            md.add(k, v)
        
        # Get codec
        cf, err = self._new_grpc_codec(req.content_type() if hasattr(req, 'content_type') else "application/grpc")
        if err:
            return InternalServerError("go.micro.client", str(err))
        
        max_recv_msg_size = self._max_recv_msg_size_value()
        max_send_msg_size = self._max_send_msg_size_value()
        
        grr = None
        
        # Get dial options
        grpc_dial_options = [
            self._secure(address),
        ]
        
        # Add default call options for message sizes
        call_options = [
            grpc.max_receive_message_length(max_recv_msg_size),
            grpc.max_send_message_length(max_send_msg_size),
        ]
        
        if hasattr(self, '_get_grpc_dial_options'):
            extra_opts = self._get_grpc_dial_options()
            if extra_opts:
                grpc_dial_options.extend(extra_opts)
        
        # Get connection from pool
        cc, err = self.pool.get_conn(address, grpc_dial_options)
        if err:
            return InternalServerError("go.micro.client", f"Error sending request: {err}")
        
        try:
            # Create method name in gRPC format
            method = f"/{req.service()}/{req.endpoint()}" if hasattr(req, 'service') and hasattr(req, 'endpoint') else "/unknown/unknown"
            
            # Make the gRPC call
            try:
                # Use the codec to handle the call
                grpc_call_options = call_options.copy()
                
                # Invoke the gRPC method
                await cc.unary_unary(method, request_serializer=cf.marshal, response_deserializer=cf.unmarshal)(
                    req.body() if hasattr(req, 'body') else None,
                    metadata=md,
                    timeout=opts.request_timeout if hasattr(opts, 'request_timeout') else 30.0
                )
                
                grr = None
                
            except Exception as e:
                grr = micro_error(e)
                
        except Exception as e:
            grr = InternalServerError("go.micro.client", f"Error sending request: {e}")
        finally:
            # Return connection to pool
            self.pool.release_conn(cc, address, grr)
        
        return grr
    
    async def _stream(self, ctx: Dict[str, Any], node: Node, req: Request, 
                     rsp: Any, opts: CallOption) -> Tuple[Optional[Stream], Optional[Exception]]:
        """Create a GRPC stream."""
        if not grpc:
            return None, Error("grpc not available")
        
        header = {}
        address = node.address
        
        # Extract metadata from context
        if 'metadata' in ctx:
            md = ctx['metadata']
            header = {k: v for k, v in md.items()}
        
        # Set timeout in nanoseconds for stream
        stream_timeout = opts.get('stream_timeout') if isinstance(opts, dict) else getattr(opts, 'stream_timeout', None)
        if stream_timeout and stream_timeout > 0:
            header["timeout"] = str(int(stream_timeout * 1000000000))
        
        # Set content type
        header["x-content-type"] = req.content_type() if hasattr(req, 'content_type') else "application/grpc"
        
        # Create gRPC metadata
        md = grpc.aio.Metadata()
        for k, v in header.items():
            # WebSocket connection adds the `Connection: Upgrade` header.
            # But as per the HTTP/2 spec, the `Connection` header makes the request malformed
            if k.lower() != "connection":
                md.add(k, v)
        
        # Get codec
        cf, err = self._new_grpc_codec(req.content_type() if hasattr(req, 'content_type') else "application/grpc")
        if err:
            return None, InternalServerError("go.micro.client", str(err))
        
        # Get dial options
        grpc_dial_options = [
            self._secure(address),
        ]
        
        if hasattr(self, '_get_grpc_dial_options'):
            extra_opts = self._get_grpc_dial_options()
            if extra_opts:
                grpc_dial_options.extend(extra_opts)
        
        # Get connection from pool
        cc, err = self.pool.get_conn(address, grpc_dial_options)
        if err:
            return None, InternalServerError("go.micro.client", f"Error sending request: {err}")
        
        try:
            # Create method name in gRPC format
            method = f"/{req.service()}/{req.endpoint()}" if hasattr(req, 'service') and hasattr(req, 'endpoint') else "/unknown/unknown"
            
            # Create stream descriptor
            # In Python gRPC, we don't need explicit StreamDesc, but we need to handle bidirectional streaming
            
            # Create gRPC call options
            grpc_call_options = []
            
            # Create a new stream
            try:
                # For bidirectional streaming
                stream_call = cc.stream_stream(
                    method,
                    request_serializer=cf.marshal if hasattr(cf, 'marshal') else None,
                    response_deserializer=cf.unmarshal if hasattr(cf, 'unmarshal') else None
                )
                
                # Create the stream wrapper
                from .stream import GRPCStream
                stream = GRPCStream(
                    context=ctx,
                    request=req,
                    stream=stream_call,
                    codec=cf,
                    connection=cc,
                    address=address,
                    pool=self.pool
                )
                
                # Set the stream as the response
                if hasattr(rsp, '__dict__'):
                    for key, value in stream.__dict__.items():
                        setattr(rsp, key, value)
                
                return stream, None
                
            except Exception as e:
                # Close connection on error
                await cc.close()
                return None, InternalServerError("go.micro.client", f"Error creating stream: {e}")
                
        except Exception as e:
            return None, InternalServerError("go.micro.client", f"Error sending request: {e}")
    
    def _pool_max_streams(self) -> int:
        """Get max streams from options."""
        if hasattr(self.opts, 'context') and self.opts.context:
            return self.opts.context.get('pool_max_streams', 1)
        return 1
    
    def _pool_max_idle(self) -> int:
        """Get max idle connections from options."""
        if hasattr(self.opts, 'context') and self.opts.context:
            return self.opts.context.get('pool_max_idle', 50)
        return 50
    
    def _max_recv_msg_size_value(self) -> int:
        """Get max receive message size."""
        if hasattr(self.opts, 'context') and self.opts.context:
            return self.opts.context.get('max_recv_msg_size', 1024*1024*4)
        return 1024*1024*4
    
    def _max_send_msg_size_value(self) -> int:
        """Get max send message size."""
        if hasattr(self.opts, 'context') and self.opts.context:
            return self.opts.context.get('max_send_msg_size', 1024*1024*4)
        return 1024*1024*4
    
    def _new_grpc_codec(self, content_type: str) -> Tuple[Any, Optional[Exception]]:
        """Create a new GRPC codec."""
        codec = default_grpc_codecs.get(content_type)
        if not codec:
            return None, Error(f"Unsupported Content-Type: {content_type}")
        
        return WrapCodec(codec), None
    
    def init(self, *opts) -> Optional[Exception]:
        """Initialize the client with options."""
        for opt in opts:
            if callable(opt):
                opt(self.opts)
        
        # Initialize pool
        self.pool = Pool(
            size=self._pool_max_idle(),
            ttl=getattr(self.opts, 'pool_ttl', 60)
        )
        
        return None
    
    def options(self) -> Options:
        """Get client options."""
        return self.opts
    
    def new_message(self, topic: str, msg: Any, *opts: MessageOption) -> Message:
        """Create a new message."""
        # This would need to be implemented based on your Message class
        raise NotImplementedError("new_message not implemented")
    
    def new_request(self, service: str, method: str, req: Any, *opts: RequestOption) -> Request:
        """Create a new request."""
        # This would need to be implemented based on your Request class
        raise NotImplementedError("new_request not implemented")
    
    async def call(self, ctx: Dict[str, Any], req: Request, rsp: Any, *opts: CallOption) -> Optional[Exception]:
        """Make a synchronous call."""
        if req is None:
            return InternalServerError("go.micro.client", "req is nil")
        elif rsp is None:
            return InternalServerError("go.micro.client", "rsp is nil")
        
        # Make a copy of call opts
        call_opts = self.opts.call_options.copy() if hasattr(self.opts, 'call_options') else {}
        for opt in opts:
            if callable(opt):
                opt(call_opts)
        
        next_func, err = self._next(req, call_opts)
        if err:
            return err
        
        # Check if we already have a deadline
        import time
        request_timeout = call_opts.get('request_timeout', 30.0)
        
        # Check if context is already done
        if ctx.get('cancelled', False):
            return Error("go.micro.client", "context cancelled", 408)
        
        # Make copy of call method
        gcall = self._call
        
        # Wrap the call in reverse (call wrappers)
        call_wrappers = call_opts.get('call_wrappers', [])
        for i in range(len(call_wrappers) - 1, -1, -1):
            gcall = call_wrappers[i](gcall)
        
        async def call_func(i: int) -> Optional[Exception]:
            # Call backoff first
            backoff_func = call_opts.get('backoff')
            if backoff_func:
                t, err = backoff_func(ctx, req, i)
                if err:
                    return InternalServerError("go.micro.client", str(err))
                
                # Only sleep if greater than 0
                if t > 0:
                    await asyncio.sleep(t)
            
            # Select next node
            node, err = next_func()
            service = req.service() if hasattr(req, 'service') else "unknown"
            if err:
                if err == ErrNotFound:
                    return InternalServerError("go.micro.client", f"service {service}: {err}")
                return InternalServerError("go.micro.client", f"error selecting {service} node: {err}")
            
            # Make the call
            err = await gcall(ctx, node, req, rsp, call_opts)
            
            # Mark the node
            if hasattr(self.opts, 'selector') and self.opts.selector:
                self.opts.selector.mark(service, node, err)
            
            return err
        
        retries = call_opts.get('retries', 1)
        gerr = None
        
        for i in range(retries + 1):
            # Check if context is cancelled
            if ctx.get('cancelled', False):
                return Error("go.micro.client", "context cancelled", 408)
            
            err = await call_func(i)
            
            # If the call succeeded, return early
            if err is None:
                return None
            
            # Check retry logic
            retry_func = call_opts.get('retry')
            if retry_func:
                retry, rerr = retry_func(ctx, req, i, err)
                if rerr:
                    return rerr
                if not retry:
                    return err
            
            gerr = err
        
        return gerr
    
    async def stream(self, ctx: Dict[str, Any], req: Request, *opts: CallOption) -> Tuple[Optional[Stream], Optional[Exception]]:
        """Create a stream."""
        # Make a copy of call opts
        call_opts = self.opts.call_options.copy() if hasattr(self.opts, 'call_options') else {}
        for opt in opts:
            if callable(opt):
                opt(call_opts)
        
        next_func, err = self._next(req, call_opts)
        if err:
            return None, err
        
        # Streams shouldn't have a request timeout set on the context
        
        # Check if context is already done
        if ctx.get('cancelled', False):
            return None, Error("go.micro.client", "context cancelled", 408)
        
        # Make a copy of stream method
        gstream = self._stream
        
        # Wrap the call in reverse (call wrappers)
        call_wrappers = call_opts.get('call_wrappers', [])
        for i in range(len(call_wrappers) - 1, -1, -1):
            gstream = call_wrappers[i](gstream)
        
        async def call_func(i: int) -> Tuple[Optional[Stream], Optional[Exception]]:
            # Call backoff first
            backoff_func = call_opts.get('backoff')
            if backoff_func:
                t, err = backoff_func(ctx, req, i)
                if err:
                    return None, InternalServerError("go.micro.client", str(err))
                
                # Only sleep if greater than 0
                if t > 0:
                    await asyncio.sleep(t)
            
            # Select next node
            node, err = next_func()
            service = req.service() if hasattr(req, 'service') else "unknown"
            if err:
                if err == ErrNotFound:
                    return None, InternalServerError("go.micro.client", f"service {service}: {err}")
                return None, InternalServerError("go.micro.client", f"error selecting {service} node: {err}")
            
            # Create stream object
            from .stream import GRPCStream
            stream = GRPCStream()
            
            # Make the stream call
            stream_obj, err = await gstream(ctx, node, req, stream, call_opts)
            
            # Mark the node
            if hasattr(self.opts, 'selector') and self.opts.selector:
                self.opts.selector.mark(service, node, err)
            
            return stream_obj, err
        
        retries = call_opts.get('retries', 1)
        grr = None
        
        for i in range(retries + 1):
            # Check if context is cancelled
            if ctx.get('cancelled', False):
                return None, Error("go.micro.client", "context cancelled", 408)
            
            stream_obj, err = await call_func(i)
            
            # If the call succeeded, return early
            if err is None:
                return stream_obj, None
            
            # Check retry logic
            retry_func = call_opts.get('retry')
            if retry_func:
                retry, rerr = retry_func(ctx, req, i, err)
                if rerr:
                    return None, rerr
                if not retry:
                    return None, err
            
            grr = err
        
        return None, grr
    
    async def publish(self, ctx: Dict[str, Any], p: Message, *opts: PublishOption) -> Optional[Exception]:
        """Publish a message."""
        options = {}
        for opt in opts:
            if callable(opt):
                opt(options)
        
        # Get metadata from context
        md = ctx.get('metadata', {})
        if not md:
            md = {}
        
        # Set content type and topic in metadata
        md["Content-Type"] = p.content_type() if hasattr(p, 'content_type') else "application/json"
        md["Micro-Topic"] = p.topic() if hasattr(p, 'topic') else "unknown"
        
        # Get codec
        cf, err = self._new_grpc_codec(p.content_type() if hasattr(p, 'content_type') else "application/json")
        if err:
            return InternalServerError("go.micro.client", str(err))
        
        body = None
        
        # Handle raw data
        payload = p.payload() if hasattr(p, 'payload') else None
        if hasattr(payload, 'data') and hasattr(payload, '__class__') and 'Frame' in payload.__class__.__name__:
            # Raw frame data
            body = payload.data
        else:
            # Marshal the payload
            try:
                if hasattr(cf, 'marshal'):
                    body = cf.marshal(payload)
                else:
                    import json
                    body = json.dumps(payload).encode('utf-8')
            except Exception as e:
                return InternalServerError("go.micro.client", str(e))
        
        # Ensure broker is connected
        if not getattr(self, '_broker_connected', False):
            if hasattr(self.opts, 'broker') and self.opts.broker:
                try:
                    if hasattr(self.opts.broker, 'connect'):
                        err = await self.opts.broker.connect()
                        if err:
                            return InternalServerError("go.micro.client", str(err))
                    self._broker_connected = True
                except Exception as e:
                    return InternalServerError("go.micro.client", str(e))
        
        # Get topic
        topic = p.topic() if hasattr(p, 'topic') else "unknown"
        
        # Get exchange if specified
        exchange = options.get('exchange')
        if exchange:
            topic = exchange
        
        # Create broker message
        broker_msg = {
            'header': md,
            'body': body
        }
        
        # Publish via broker
        if hasattr(self.opts, 'broker') and self.opts.broker:
            try:
                publish_opts = {}
                if 'context' in options:
                    publish_opts['context'] = options['context']
                
                if hasattr(self.opts.broker, 'publish'):
                    err = await self.opts.broker.publish(topic, broker_msg, **publish_opts)
                    return err
                else:
                    return InternalServerError("go.micro.client", "broker does not support publish")
            except Exception as e:
                return InternalServerError("go.micro.client", str(e))
        else:
            return InternalServerError("go.micro.client", "no broker configured")
        
        return None
    
    def __str__(self) -> str:
        """String representation."""
        return "grpc"
    
    def _get_grpc_dial_options(self) -> List[Any]:
        """Get GRPC dial options."""
        opts = []
        
        # Add max message size options
        if grpc:
            opts.extend([
                grpc.max_receive_message_length(self._max_recv_msg_size_value()),
                grpc.max_send_message_length(self._max_send_msg_size_value())
            ])
        
        return opts


def new_client(*opts) -> Client:
    """Create a new GRPC client."""
    return GRPCClient()


def NewClient(*opts) -> Client:
    """Create a new GRPC client (Go-style naming)."""
    return new_client(*opts)


# Register with default clients
if 'default_clients' in globals():
    default_clients["grpc"] = NewClient