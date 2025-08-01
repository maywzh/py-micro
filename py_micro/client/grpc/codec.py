"""GRPC codec implementations for py-micro client."""

import json
from typing import Any, Dict, Optional, Union
from abc import ABC, abstractmethod
import grpc
from google.protobuf import message as proto_message
from google.protobuf.json_format import MessageToJson, Parse

from ...codec import Codec, Message, MessageType
from ...codec.bytes import Frame


class JsonCodec:
    """JSON codec for GRPC."""
    
    def marshal(self, v: Any) -> bytes:
        """Marshal value to JSON bytes."""
        if isinstance(v, Frame):
            return v.data
        
        if proto_message and isinstance(v, proto_message.Message):
            if MessageToJson:
                return MessageToJson(v).encode('utf-8')
        
        return json.dumps(v).encode('utf-8')
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal JSON bytes to value."""
        if not data:
            return
        
        if isinstance(v, Frame):
            v.data = data
            return
        
        if proto_message and isinstance(v, proto_message.Message):
            if Parse:
                Parse(data.decode('utf-8'), v)
                return
        
        # For regular objects, decode JSON
        decoded = json.loads(data.decode('utf-8'))
        if hasattr(v, '__dict__'):
            v.__dict__.update(decoded)
        else:
            # Handle primitive types
            return decoded
    
    def name(self) -> str:
        """Return codec name."""
        return "json"


class ProtoCodec:
    """Protocol Buffers codec for GRPC."""
    
    def marshal(self, v: Any) -> bytes:
        """Marshal value to protobuf bytes."""
        if isinstance(v, Frame):
            return v.data
        
        if proto_message and isinstance(v, proto_message.Message):
            return v.SerializeToString()
        
        raise ValueError(f"failed to marshal: {v} is not type of Frame or proto.Message")
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal protobuf bytes to value."""
        if proto_message and isinstance(v, proto_message.Message):
            v.ParseFromString(data)
            return
        
        raise ValueError(f"failed to unmarshal: {v} is not type of proto.Message")
    
    def name(self) -> str:
        """Return codec name."""
        return "proto"


class BytesCodec:
    """Bytes codec for GRPC."""
    
    def marshal(self, v: Any) -> bytes:
        """Marshal value to bytes."""
        if not isinstance(v, bytes):
            raise ValueError(f"failed to marshal: {v} is not type of bytes")
        return v
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal bytes to value."""
        if not isinstance(v, type(data)):
            raise ValueError(f"failed to unmarshal: {v} is not type of bytes")
        # In Python, we can't modify bytes in place, so we return the data
        return data
    
    def name(self) -> str:
        """Return codec name."""
        return "bytes"


class WrapCodec:
    """Wrapper codec for GRPC encoding.Codec."""
    
    def __init__(self, codec: Any):
        self.codec = codec
    
    def marshal(self, v: Any) -> bytes:
        """Marshal using wrapped codec."""
        if isinstance(v, Frame):
            return v.data
        return self.codec.marshal(v)
    
    def unmarshal(self, data: bytes, v: Any) -> None:
        """Unmarshal using wrapped codec."""
        if isinstance(v, Frame):
            v.data = data
            return
        return self.codec.unmarshal(data, v)
    
    def name(self) -> str:
        """Return codec name."""
        return self.codec.name()
    
    def __str__(self) -> str:
        return self.name()


# Global flag for JSON number handling
use_number = False


def use_number_flag():
    """Enable number handling in JSON codec."""
    global use_number
    use_number = True


# Default GRPC codecs mapping
default_grpc_codecs: Dict[str, Any] = {
    "application/json": JsonCodec(),
    "application/proto": ProtoCodec(),
    "application/protobuf": ProtoCodec(),
    "application/octet-stream": ProtoCodec(),
    "application/grpc": ProtoCodec(),
    "application/grpc+json": JsonCodec(),
    "application/grpc+proto": ProtoCodec(),
    "application/grpc+bytes": BytesCodec(),
}


class GRPCCodec:
    """GRPC codec implementation."""
    
    def __init__(self, stream: Any, codec: Any, id_: str = "", target: str = "", 
                 method: str = "", endpoint: str = ""):
        self.stream = stream
        self.codec = codec
        self.id = id_
        self.target = target
        self.method = method
        self.endpoint = endpoint
    
    def read_header(self, m: Optional[Message], mt: MessageType) -> None:
        """Read header from GRPC stream."""
        if not grpc:
            raise RuntimeError("grpc not available")
        
        # Get metadata from stream
        try:
            md = self.stream.initial_metadata()
        except Exception as e:
            raise e
        
        if m is None:
            m = Message()
        
        if m.header is None:
            m.header = {}
        
        # Convert metadata to header
        for key, value in md:
            if isinstance(value, (list, tuple)):
                m.header[key] = ",".join(str(v) for v in value)
            else:
                m.header[key] = str(value)
        
        m.id = self.id
        m.target = self.target
        m.method = self.method
        m.endpoint = self.endpoint
    
    def read_body(self, v: Any) -> None:
        """Read body from GRPC stream."""
        if isinstance(v, Frame):
            # For Frame objects, receive message directly
            msg = next(self.stream)
            v.data = msg
        else:
            # For other objects, receive message
            msg = next(self.stream)
            if hasattr(v, 'ParseFromString'):
                v.ParseFromString(msg)
            else:
                return msg
    
    def write(self, m: Optional[Message], v: Any) -> None:
        """Write message to GRPC stream."""
        if v is not None:
            # Send the value directly
            if hasattr(self.stream, 'send'):
                self.stream.send(v)
            else:
                # For unary calls
                return v
        else:
            # Write body using framing
            if m and m.body:
                frame = Frame(data=m.body)
                if hasattr(self.stream, 'send'):
                    self.stream.send(frame)
                else:
                    return frame
    
    def close(self) -> None:
        """Close the GRPC stream."""
        if hasattr(self.stream, 'close'):
            self.stream.close()
    
    def __str__(self) -> str:
        return self.codec.name() if hasattr(self.codec, 'name') else str(self.codec)