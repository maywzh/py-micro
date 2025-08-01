"""gRPC server codec implementation."""

import json
from typing import Any, Dict, Optional, Union
from io import BytesIO

import grpc
from google.protobuf import message as proto_message
from google.protobuf.json_format import MessageToJson, Parse

from ...codec import Codec, Message, MessageType, ErrInvalidMessage
from ...codec.bytes import Frame


class JsonCodec:
    """JSON codec for gRPC."""
    
    def marshal(self, v: Any) -> bytes:
        """Marshal value to JSON bytes."""
        if ProtoMessage and isinstance(v, ProtoMessage):
            # Use protobuf JSON marshaling for proto messages
            s = json_format.MessageToJson(
                v,
                including_default_value_fields=False,
                preserving_proto_field_name=True
            )
            return s.encode('utf-8')
        
        return json.dumps(v).encode('utf-8')
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal JSON bytes to value."""
        if not data:
            return
        
        if ProtoMessage and isinstance(v, ProtoMessage):
            # Use protobuf JSON unmarshaling for proto messages
            json_format.Parse(data.decode('utf-8'), v)
            return
        
        # For regular objects, we can't modify in place like Go
        # This is a limitation of Python's object model
        parsed = json.loads(data.decode('utf-8'))
        if hasattr(v, '__dict__'):
            v.__dict__.update(parsed)
    
    def name(self) -> str:
        """Return codec name."""
        return "json"


class BytesCodec:
    """Bytes codec for gRPC."""
    
    def marshal(self, v: Any) -> bytes:
        """Marshal bytes value."""
        if isinstance(v, bytes):
            return v
        elif isinstance(v, bytearray):
            return bytes(v)
        else:
            raise ErrInvalidMessage("value must be bytes or bytearray")
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal bytes to value."""
        # In Python, we can't modify the bytes object in place
        # This is a limitation compared to Go's pointer semantics
        if hasattr(v, 'data'):
            v.data = data
        elif isinstance(v, list) and len(v) > 0:
            v[0] = data
    
    def name(self) -> str:
        """Return codec name."""
        return "bytes"


class ProtoCodec:
    """Protocol Buffers codec for gRPC."""
    
    def marshal(self, v: Any) -> bytes:
        """Marshal proto message to bytes."""
        if not ProtoMessage or not isinstance(v, ProtoMessage):
            raise ErrInvalidMessage("value must be a protobuf message")
        
        return v.SerializeToString()
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal bytes to proto message."""
        if not ProtoMessage or not isinstance(v, ProtoMessage):
            raise ErrInvalidMessage("value must be a protobuf message")
        
        v.ParseFromString(data)
    
    def name(self) -> str:
        """Return codec name."""
        return "proto"


class WrapCodec:
    """Wrapper codec for gRPC encoding.Codec."""
    
    def __init__(self, codec: Any):
        self.codec = codec
    
    def __str__(self) -> str:
        return self.codec.name()
    
    def marshal(self, v: Any) -> bytes:
        """Marshal value using wrapped codec."""
        if isinstance(v, Frame):
            return v.data
        return self.codec.marshal(v)
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal data using wrapped codec."""
        if isinstance(v, Frame):
            v.data = data
            return
        if v is None:
            return
        return self.codec.unmarshal(data, v)


# Default gRPC codecs mapping
default_grpc_codecs = {
    "application/json": JsonCodec(),
    "application/proto": ProtoCodec(),
    "application/protobuf": ProtoCodec(),
    "application/octet-stream": ProtoCodec(),
    "application/grpc": ProtoCodec(),
    "application/grpc+json": JsonCodec(),
    "application/grpc+proto": ProtoCodec(),
    "application/grpc+bytes": BytesCodec(),
}


class GrpcCodec(Codec):
    """gRPC codec implementation."""
    
    def __init__(self, server_stream: Any, codec: Any, 
                 id: str = "", target: str = "", 
                 method: str = "", endpoint: str = ""):
        # Headers
        self.id = id
        self.target = target
        self.method = method
        self.endpoint = endpoint
        
        self.s = server_stream  # grpc.ServerStream
        self.c = codec  # encoding.Codec
    
    def read_header(self, m: Optional[Message], mt: MessageType) -> Optional[Exception]:
        """Read header from gRPC metadata."""
        try:
            if not grpc:
                return Exception("grpc not available")
            
            # Get metadata from context
            context = self.s.context()
            metadata = dict(context.invocation_metadata())
            
            if m is None:
                m = Message()
            
            if m.header is None:
                m.header = {}
            
            # Convert metadata to header
            for k, v in metadata.items():
                if isinstance(v, list):
                    m.header[k] = ",".join(str(x) for x in v)
                else:
                    m.header[k] = str(v)
            
            m.id = self.id
            m.target = self.target
            m.method = self.method
            m.endpoint = self.endpoint
            
            return None
        except Exception as e:
            return e
    
    def read_body(self, v: Any) -> Optional[Exception]:
        """Read body from gRPC stream."""
        try:
            # Caller has requested a frame
            if isinstance(v, Frame):
                # In Python, we need to handle this differently
                # since we can't directly receive into the frame
                msg = next(self.s)
                if hasattr(msg, 'data'):
                    v.data = msg.data
                else:
                    v.data = bytes(msg)
                return None
            
            # Regular message
            msg = next(self.s)
            if hasattr(v, '__dict__') and hasattr(msg, '__dict__'):
                v.__dict__.update(msg.__dict__)
            
            return None
        except StopIteration:
            return Exception("stream ended")
        except Exception as e:
            return e
    
    def write(self, m: Message, v: Any) -> Optional[Exception]:
        """Write message to gRPC stream."""
        try:
            # If we have a body, marshal it
            if v is not None:
                data = self.c.marshal(v)
                m.body = data
            
            # Write the body using the framing codec
            frame = Frame(data=m.body if m.body else b"")
            # In Python gRPC, we send the actual message
            # The frame concept is handled differently
            if hasattr(self.s, 'send_message'):
                self.s.send_message(frame)
            else:
                # Fallback for different gRPC implementations
                return Exception("unable to send message")
            
            return None
        except Exception as e:
            return e
    
    def close(self) -> Optional[Exception]:
        """Close the codec."""
        # No cleanup needed for gRPC codec
        return None
    
    def string(self) -> str:
        """Return codec name."""
        return "grpc"