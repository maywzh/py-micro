import io
import threading
from typing import Any, Dict, Optional, Union

from ..codec import Codec, NewCodec, Message, MessageType
from ..codec.bytes import Frame as RawFrame
from ..codec import grpc, json, jsonrpc, proto, protorpc, bytes as raw
from ..transport import Socket, Message as TransportMessage
from ..transport import headers

class readWriteCloser:
    """Read/write/closer buffer implementation."""
    
    def __init__(self):
        self.wbuf = io.BytesIO()
        self.rbuf = io.BytesIO()
        self._lock = threading.RLock()
    
    def Read(self, p: bytearray) -> tuple[int, Optional[Exception]]:
        """Read from the read buffer."""
        with self._lock:
            try:
                data = self.rbuf.read(len(p))
                n = len(data)
                p[:n] = data
                return n, None
            except Exception as e:
                return 0, e
    
    def Write(self, p: bytes) -> tuple[int, Optional[Exception]]:
        """Write to the write buffer."""
        with self._lock:
            try:
                n = self.wbuf.write(p)
                return n, None
            except Exception as e:
                return 0, e
    
    def Close(self) -> Optional[Exception]:
        """Close the buffers."""
        return None

class rpcCodec:
    """RPC codec implementation."""
    
    def __init__(self, req: TransportMessage, socket: Socket, c: NewCodec):
        self.socket = socket
        self.codec: Codec = None
        self.req = req
        self.buf = readWriteCloser()
        self.first = threading.Event()
        self.protocol = "mucp"
        self._lock = threading.RLock()
        
        # Initialize codec
        self.codec = c(self.buf)
        
        # if grpc pre-load the buffer
        # TODO: remove this terrible hack
        if self.codec.String() == "grpc":
            # write the body
            self.buf.rbuf.write(req.body)
            self.protocol = "grpc"
        else:
            # first is not preloaded
            self.first.set()
    
    def ReadHeader(self, r: Message, t: MessageType) -> Optional[Exception]:
        """Read message header."""
        # the initial message
        mmsg = Message(
            Header=self.req.header.copy() if self.req.header else {},
            Body=self.req.body
        )
        
        # first message could be pre-loaded
        if self.first.is_set():
            # not the first
            try:
                tm = self.socket.Recv()
                if tm is None:
                    return Exception("failed to receive message")
                
                # reset the read buffer
                self.buf.rbuf = io.BytesIO()
                
                # write the body to the buffer
                if tm.body:
                    self.buf.rbuf.write(tm.body)
                
                # set the message header
                mmsg.Header = tm.header if tm.header else {}
                # set the message body
                mmsg.Body = tm.body
                
                # set req
                self.req = tm
            except Exception as e:
                return e
        else:
            # we need to lock here to prevent race conditions
            # and we make use of a channel otherwise because
            # this does not result in a context switch
            # locking to check c.first on every call to ReadHeader
            # would otherwise drastically slow the code execution
            with self._lock:
                # recheck before closing because the select statement
                # above is not thread safe, so thread safety here is
                # mandatory
                if not self.first.is_set():
                    # disable first
                    self.first.set()
        
        # set some internal things
        getHeaders(mmsg)
        
        # read header via codec
        try:
            err = self.codec.ReadHeader(mmsg, MessageType.Request)
            if err:
                return err
        except Exception as e:
            return e
        
        # fallback for 0.14 and older
        if not mmsg.Endpoint:
            mmsg.Endpoint = mmsg.Method
        
        # set message
        r.Target = mmsg.Target
        r.Method = mmsg.Method
        r.Endpoint = mmsg.Endpoint
        r.Id = mmsg.Id
        r.Error = mmsg.Error
        r.Type = mmsg.Type
        r.Header = mmsg.Header
        r.Body = mmsg.Body
        
        return None
    
    def ReadBody(self, b: Any) -> Optional[Exception]:
        """Read message body."""
        # don't read empty body
        if not self.req.body:
            return None
        
        # read raw data
        if isinstance(b, RawFrame):
            b.Data = self.req.body
            return None
        
        # decode the usual way
        try:
            return self.codec.ReadBody(b)
        except Exception as e:
            return e
    
    def Write(self, r: Message, b: Any) -> Optional[Exception]:
        """Write message."""
        self.buf.wbuf = io.BytesIO()
        
        # create a new message
        m = Message(
            Target=r.Target,
            Method=r.Method,
            Endpoint=r.Endpoint,
            Id=r.Id,
            Error=r.Error,
            Type=r.Type,
            Header=r.Header.copy() if r.Header else {}
        )
        
        setHeaders(m, r)
        
        # the body being sent
        body = b""
        
        # is it a raw frame?
        if isinstance(b, RawFrame):
            body = b.Data
        # if we have encoded data just send it
        elif r.Body:
            body = r.Body
        # write the body to codec
        else:
            try:
                err = self.codec.Write(m, b)
                if err:
                    self.buf.wbuf = io.BytesIO()
                    
                    # write an error if it failed
                    m.Error = f"Unable to encode body: {err}"
                    m.Header[headers.Error] = m.Error
                    # no body to write
                    err = self.codec.Write(m, None)
                    if err:
                        return err
                else:
                    # set the body
                    body = self.buf.wbuf.getvalue()
            except Exception as e:
                self.buf.wbuf = io.BytesIO()
                
                # write an error if it failed
                m.Error = f"Unable to encode body: {e}"
                m.Header[headers.Error] = m.Error
                # no body to write
                try:
                    err = self.codec.Write(m, None)
                    if err:
                        return err
                except Exception as e2:
                    return e2
        
        # Set content type if theres content
        if body:
            m.Header["Content-Type"] = self.req.header.get("Content-Type", "")
        
        # send on the socket
        try:
            return self.socket.Send(TransportMessage(
                header=m.Header,
                body=body
            ))
        except Exception as e:
            return e
    
    def Close(self) -> Optional[Exception]:
        """Close the codec."""
        # close the codec
        self.codec.Close()
        # close the socket
        try:
            err = self.socket.Close()
            # put back the buffers (no-op in Python)
            # return the error
            return err
        except Exception as e:
            return e
    
    def String(self) -> str:
        """String representation."""
        return self.protocol

# Default content type
DefaultContentType = "application/protobuf"

# Default codecs mapping
DefaultCodecs: Dict[str, NewCodec] = {
    "application/grpc": grpc.NewCodec,
    "application/grpc+json": grpc.NewCodec,
    "application/grpc+proto": grpc.NewCodec,
    "application/json": json.NewCodec,
    "application/json-rpc": jsonrpc.NewCodec,
    "application/protobuf": proto.NewCodec,
    "application/proto-rpc": protorpc.NewCodec,
    "application/octet-stream": raw.NewCodec,
}

# TODO: remove legacy codec list.
defaultCodecs: Dict[str, NewCodec] = {
    "application/json": jsonrpc.NewCodec,
    "application/json-rpc": jsonrpc.NewCodec,
    "application/protobuf": protorpc.NewCodec,
    "application/proto-rpc": protorpc.NewCodec,
    "application/octet-stream": protorpc.NewCodec,
}

# the local buffer pool (simplified in Python)
bufferPool = None  # In Go this is bpool.NewSizedBufferPool(32, 1)

def getHeader(hdr: str, md: Dict[str, str]) -> str:
    """Get header value."""
    if hd := md.get(hdr):
        return hd
    
    return md.get(f"X-{hdr}", "")

def getHeaders(m: Message) -> None:
    """Get headers from message."""
    def set_value(v: str, hdr: str) -> str:
        if v:
            return v
        return m.Header.get(hdr, "")
    
    m.Id = set_value(m.Id, headers.ID)
    m.Error = set_value(m.Error, headers.Error)
    m.Endpoint = set_value(m.Endpoint, headers.Endpoint)
    m.Method = set_value(m.Method, headers.Method)
    m.Target = set_value(m.Target, headers.Request)
    
    # TODO: remove this cruft
    if not m.Endpoint:
        m.Endpoint = m.Method

def setHeaders(m: Message, r: Message) -> None:
    """Set headers on message."""
    def set_header(hdr: str, v: str) -> None:
        if not v:
            return
        
        m.Header[hdr] = v
        m.Header[f"X-{hdr}"] = v
    
    # set headers
    set_header(headers.ID, r.Id)
    set_header(headers.Request, r.Target)
    set_header(headers.Method, r.Method)
    set_header(headers.Endpoint, r.Endpoint)
    set_header(headers.Error, r.Error)

def setupProtocol(msg: TransportMessage) -> Optional[NewCodec]:
    """Setup protocol sets up the old protocol."""
    service = getHeader(headers.Request, msg.header)
    method = getHeader(headers.Method, msg.header)
    endpoint = getHeader(headers.Endpoint, msg.header)
    protocol = getHeader(headers.Protocol, msg.header)
    target = getHeader(headers.Target, msg.header)
    topic = getHeader(headers.Message, msg.header)
    
    # if the protocol exists (mucp) do nothing
    if protocol:
        return None
    
    # newer method of processing messages over transport
    if topic:
        return None
    
    # if no service/method/endpoint then it's the old protocol
    if not service and not method and not endpoint:
        return defaultCodecs.get(msg.header.get("Content-Type"))
    
    # old target method specified
    if target:
        return defaultCodecs.get(msg.header.get("Content-Type"))
    
    # no method then set to endpoint
    if not method:
        msg.header[headers.Method] = endpoint
    
    # no endpoint then set to method
    if not endpoint:
        msg.header[headers.Endpoint] = method
    
    return None

def newRPCCodec(req: TransportMessage, socket: Socket, c: NewCodec) -> Codec:
    """Create new RPC codec."""
    return rpcCodec(req, socket, c)