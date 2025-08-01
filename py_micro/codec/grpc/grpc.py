"""gRPC codec implementation.

This module provides the main gRPC codec functionality,
corresponding to go-micro/codec/grpc/grpc.go.
"""

import json
from typing import Any, Optional, Union, BinaryIO
import io
from .. import Message, MessageType
from ..codec import BaseCodec
from .util import read_frame, write_frame, COMPRESSION_NONE

import grpc
from google.protobuf import message as proto_message
from google.protobuf.json_format import MessageToJson, Parse
# Import protobuf support
from google.protobuf.message import Message as ProtoMessage
import google.protobuf.message as proto
PROTOBUF_AVAILABLE = True


class Codec(BaseCodec):
    """gRPC codec for handling gRPC protocol messages.
    
    This corresponds to the Codec struct in go-micro/codec/grpc/grpc.go
    """
    
    def __init__(self, conn: Union[BinaryIO, io.BytesIO], content_type: str = "application/grpc"):
        """Initialize gRPC codec.
        
        Args:
            conn: Read/write/close connection
            content_type: Content type for the codec
        """
        super().__init__(conn)
        self.conn = conn
        self.content_type = content_type
    
    def read_header(self, message: Message, message_type: MessageType) -> Optional[Exception]:
        """Read message header from gRPC stream.
        
        Args:
            message: Message object to populate with header data
            message_type: Type of message being read
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            # Extract content type from headers
            if "Content-Type" in message.header:
                self.content_type = message.header["Content-Type"]
            elif "content-type" in message.header:
                self.content_type = message.header["content-type"]
            
            # Extract service method from path
            path = message.header.get(":path", "")
            if not path or not path.startswith("/"):
                # Fallback to direct headers
                message.target = message.header.get("micro-target", "")
                message.endpoint = message.header.get("micro-endpoint", "")
            else:
                # Parse gRPC path: /package.Service/Method
                parts = path.split("/")
                if len(parts) != 3:
                    return Exception("Unknown request path")
                
                service_parts = parts[1].split(".")
                if len(service_parts) < 2:
                    return Exception("Invalid service path")
                
                # Extract service and method
                service_name = service_parts[-1]
                method_name = parts[2]
                message.endpoint = f"{service_name}.{method_name}"
                message.target = ".".join(service_parts[:-1])
            
            return None
            
        except Exception as e:
            return e
    
    def read_body(self, body: Any) -> Optional[Exception]:
        """Read message body from gRPC stream.
        
        Args:
            body: Object to populate with body data
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            # Handle empty body
            if body is None:
                return None
            
            # Read gRPC frame
            compression_flag, buf = read_frame(self.conn)
            
            # Handle empty buffer
            if not buf:
                return None
            
            # Unmarshal based on content type
            if self.content_type == "application/grpc+json":
                # JSON unmarshaling
                data = json.loads(buf.decode('utf-8'))
                if hasattr(body, '__dict__'):
                    for key, value in data.items():
                        setattr(body, key, value)
                elif isinstance(body, dict):
                    body.update(data)
                elif isinstance(body, list) and len(body) == 1:
                    body[0] = data
                return None
                
            elif self.content_type in ["application/grpc+proto", "application/grpc"]:
                # Protocol Buffers unmarshaling
                if PROTOBUF_AVAILABLE and isinstance(body, ProtoMessage):
                    body.ParseFromString(buf)
                    return None
                else:
                    return Exception("Protobuf support not available or invalid message type")
            
            return Exception(f"Unsupported Content-Type: {self.content_type}")
            
        except Exception as e:
            return e
    
    def write(self, message: Message, body: Any) -> Optional[Exception]:
        """Write message and body to gRPC stream.
        
        Args:
            message: Message header to write
            body: Message body to write
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            # Update content type from headers
            if "Content-Type" in message.header:
                self.content_type = message.header["Content-Type"]
            elif "content-type" in message.header:
                self.content_type = message.header["content-type"]
            
            # Set headers based on message type
            if message.type == MessageType.REQUEST:
                # Parse endpoint to get service and method
                parts = message.endpoint.split(".")
                if len(parts) >= 2:
                    service = parts[0]
                    method = parts[1]
                    message.header[":method"] = "POST"
                    message.header[":path"] = f"/{message.target}.{service}/{method}"
                    message.header[":proto"] = "HTTP/2.0"
                    message.header["te"] = "trailers"
                    message.header["user-agent"] = "grpc-python/1.0.0"
                    message.header[":authority"] = message.target
                    message.header["content-type"] = self.content_type
                    
            elif message.type == MessageType.RESPONSE:
                message.header["Trailer"] = "grpc-status"
                message.header["content-type"] = self.content_type
                message.header[":status"] = "200"
                message.header["grpc-status"] = "0"
                
            elif message.type == MessageType.ERROR:
                message.header["Trailer"] = "grpc-status, grpc-message"
                # Handle end of stream
                if message.error == "EOS":
                    message.header["grpc-status"] = "0"
                else:
                    message.header["grpc-message"] = message.error
                    message.header["grpc-status"] = "13"  # INTERNAL error
                return None
            
            # Marshal content based on content type
            buf = b''
            if self.content_type == "application/grpc+json":
                # JSON marshaling
                json_str = json.dumps(body, ensure_ascii=False, separators=(',', ':'))
                buf = json_str.encode('utf-8')
                
            elif self.content_type in ["application/grpc+proto", "application/grpc"]:
                # Protocol Buffers marshaling
                if PROTOBUF_AVAILABLE and isinstance(body, ProtoMessage):
                    buf = body.SerializeToString()
                else:
                    return Exception("Protobuf support not available or invalid message type")
            else:
                return Exception(f"Unsupported Content-Type: {self.content_type}")
            
            # Handle empty buffer
            if not buf:
                return None
            
            # Write gRPC frame
            write_frame(self.conn, COMPRESSION_NONE, buf)
            
            # Flush if possible
            if hasattr(self.conn, 'flush'):
                self.conn.flush()
            
            return None
            
        except Exception as e:
            # Set error status in headers
            message.header["grpc-status"] = "8"  # RESOURCE_EXHAUSTED
            message.header["grpc-message"] = str(e)
            return e
    
    def close(self) -> Optional[Exception]:
        """Close the gRPC codec.
        
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            if hasattr(self.conn, 'close'):
                self.conn.close()
            return None
        except Exception as e:
            return e
    
    def string(self) -> str:
        """Return string representation of codec.
        
        Returns:
            String representation
        """
        return "grpc"


def new_codec(conn: Union[BinaryIO, io.BytesIO]) -> Codec:
    """Create a new gRPC codec.
    
    This corresponds to the NewCodec function in go-micro/codec/grpc/grpc.go
    
    Args:
        conn: Read/write/close connection
        
    Returns:
        gRPC codec instance
    """
    return Codec(conn, "application/grpc")