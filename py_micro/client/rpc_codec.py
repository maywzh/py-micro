"""RPC codec implementation for py-micro client."""

import io
from typing import Dict, Any, Optional, Callable

from ..codec import codec
from ..codec.bytes import bytes as raw_codec
from ..codec.grpc import grpc as grpc_codec
from ..codec.json import json as json_codec
from ..codec.jsonrpc import jsonrpc as jsonrpc_codec
from ..codec.proto import proto as proto_codec
from ..codec.protorpc import protorpc as protorpc_codec
from ..errors import errors
from ..registry import registry
from ..transport import transport
from ..transport.headers import headers

# Constants
LAST_STREAM_RESPONSE_ERROR = "EOS"

# Default content type
DEFAULT_CONTENT_TYPE = "application/json"

# Default codecs mapping
DEFAULT_CODECS: Dict[str, Callable] = {
    "application/grpc": grpc_codec.new_codec,
    "application/grpc+json": grpc_codec.new_codec,
    "application/grpc+proto": grpc_codec.new_codec,
    "application/protobuf": proto_codec.new_codec,
    "application/json": json_codec.new_codec,
    "application/json-rpc": jsonrpc_codec.new_codec,
    "application/proto-rpc": protorpc_codec.new_codec,
    "application/octet-stream": raw_codec.new_codec,
}

# Legacy codec list
default_codecs: Dict[str, Callable] = {
    "application/json": jsonrpc_codec.new_codec,
    "application/json-rpc": jsonrpc_codec.new_codec,
    "application/protobuf": protorpc_codec.new_codec,
    "application/proto-rpc": protorpc_codec.new_codec,
    "application/octet-stream": protorpc_codec.new_codec,
}


class ServerError(Exception):
    """Server error represents an error returned from the remote side."""
    pass


# Error for shutdown connections
errShutdown = Exception("connection is shut down")


class ReadWriteCloser:
    """Read/Write/Closer buffer implementation."""
    
    def __init__(self):
        self.wbuf = io.BytesIO()
        self.rbuf = io.BytesIO()
    
    def read(self, size: int = -1) -> bytes:
        """Read from read buffer."""
        return self.rbuf.read(size)
    
    def write(self, data: bytes) -> int:
        """Write to write buffer."""
        return self.wbuf.write(data)
    
    def close(self) -> None:
        """Close and reset buffers."""
        self.rbuf = io.BytesIO()
        self.wbuf = io.BytesIO()


class RPCCodec:
    """RPC codec implementation."""
    
    def __init__(self, req: transport.Message, client: transport.Client, 
                 codec_func: Callable, stream: str = ""):
        self.client = client
        self.req = req
        self.buf = ReadWriteCloser()
        self.codec = codec_func(self.buf)
        self.stream = stream
    
    def write(self, message: codec.Message, body: Any) -> Optional[Exception]:
        """Write message and body."""
        try:
            self.buf.wbuf = io.BytesIO()  # Reset write buffer
            
            # Create header if not exists
            if message.header is None:
                message.header = {}
            
            # Copy original headers
            for k, v in self.req.header.items():
                message.header[k] = v
            
            # Set the micro headers
            self._set_headers(message, self.stream)
            
            # Handle body encoding
            if body is not None:
                if isinstance(body, raw_codec.Frame):
                    # Set body directly for raw frames
                    message.body = body.data
                else:
                    # Write to codec
                    err = self.codec.write(message, body)
                    if err:
                        return errors.internal_server_error("go.micro.client.codec", str(err))
                    # Set body from buffer
                    message.body = self.buf.wbuf.getvalue()
            
            # Create transport message
            msg = transport.Message(
                header=message.header,
                body=message.body
            )
            
            # Send the request
            err = self.client.send(msg)
            if err:
                return errors.internal_server_error("go.micro.client.transport", str(err))
            
            return None
            
        except Exception as e:
            return errors.internal_server_error("go.micro.client.codec", str(e))
    
    def read_header(self, msg: codec.Message, msg_type: codec.MessageType) -> Optional[Exception]:
        """Read message header."""
        try:
            # Read message from transport
            tm, err = self.client.recv()
            if err:
                return errors.internal_server_error("go.micro.client.transport", str(err))
            
            # Reset and write to read buffer
            self.buf.rbuf = io.BytesIO(tm.body)
            
            # Set headers from transport
            msg.header = tm.header
            
            # Read header from codec
            err = self.codec.read_header(msg, msg_type)
            
            # Get headers
            self._get_headers(msg)
            
            # Return header error
            if err:
                return errors.internal_server_error("go.micro.client.codec", str(err))
            
            return None
            
        except Exception as e:
            return errors.internal_server_error("go.micro.client.transport", str(e))
    
    def read_body(self, body: Any) -> Optional[Exception]:
        """Read message body."""
        try:
            # Handle raw frame
            if isinstance(body, raw_codec.Frame):
                body.data = self.buf.rbuf.getvalue()
                return None
            
            # Read from codec
            err = self.codec.read_body(body)
            if err:
                return errors.internal_server_error("go.micro.client.codec", str(err))
            
            return None
            
        except Exception as e:
            return errors.internal_server_error("go.micro.client.codec", str(e))
    
    def close(self) -> Optional[Exception]:
        """Close codec and underlying connections."""
        try:
            # Close buffer
            self.buf.close()
            
            # Close codec
            if hasattr(self.codec, 'close'):
                err = self.codec.close()
                if err:
                    return err
            
            # Close client
            err = self.client.close()
            if err:
                return errors.internal_server_error("go.micro.client.transport", str(err))
            
            return None
            
        except Exception as e:
            return e
    
    def string(self) -> str:
        """String representation."""
        return "rpc"
    
    def _get_headers(self, m: codec.Message) -> None:
        """Get headers from message."""
        def set_if_empty(field: str, header_key: str) -> str:
            current = getattr(m, field, "")
            if current:
                return current
            return m.header.get(header_key, "")
        
        # Check error in header
        m.error = set_if_empty("error", headers.ERROR)
        
        # Check endpoint in header
        m.endpoint = set_if_empty("endpoint", headers.ENDPOINT)
        
        # Check method in header
        m.method = set_if_empty("method", headers.METHOD)
        
        # Set the request id
        m.id = set_if_empty("id", headers.ID)
    
    def _set_headers(self, m: codec.Message, stream: str) -> None:
        """Set headers on message."""
        def set_header(header_key: str, value: str) -> None:
            if not value:
                return
            m.header[header_key] = value
        
        set_header(headers.ID, m.id)
        set_header(headers.REQUEST, m.target)
        set_header(headers.METHOD, m.method)
        set_header(headers.ENDPOINT, m.endpoint)
        set_header(headers.ERROR, m.error)
        
        if stream:
            set_header(headers.STREAM, stream)


def setup_protocol(msg: transport.Message, node: registry.Node) -> Optional[Callable]:
    """Setup protocol for old protocol compatibility."""
    protocol = node.metadata.get("protocol", "")
    
    # Got protocol
    if protocol:
        return None
    
    # Processing topic publishing
    if msg.header.get(headers.MESSAGE):
        return None
    
    # No protocol, use old codecs
    content_type = msg.header.get("Content-Type", "")
    if content_type == "application/json":
        msg.header["Content-Type"] = "application/json-rpc"
    elif content_type == "application/protobuf":
        msg.header["Content-Type"] = "application/proto-rpc"
    
    return default_codecs.get(msg.header.get("Content-Type"))


def new_rpc_codec(req: transport.Message, client: transport.Client, 
                  codec_func: Callable, stream: str = "") -> codec.Codec:
    """Create new RPC codec."""
    return RPCCodec(req, client, codec_func, stream)