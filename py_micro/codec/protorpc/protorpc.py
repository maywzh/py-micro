import io
import struct
import threading
from typing import Any, Optional, Union
from enum import Enum
from ...codec.codec import BaseCodec
from .netstring import write_netstring, read_netstring_from_buffer

from google.protobuf.message import Message as ProtoMessage


class MessageType(Enum):
    """Message types for protorpc codec"""
    REQUEST = "request"
    RESPONSE = "response"
    ERROR = "error"
    EVENT = "event"


class Request:
    """Protocol Buffers RPC request envelope"""
    
    def __init__(self, service_method: str = "", seq: int = 0):
        self.service_method = service_method
        self.seq = seq
    
    def serialize(self) -> bytes:
        """Serialize request to protobuf format"""
        # Simple protobuf encoding for the request structure
        # Field 1: service_method (string)
        # Field 2: seq (fixed64)
        data = b""
        if self.service_method:
            method_bytes = self.service_method.encode('utf-8')
            data += b"\x0a" + self._encode_varint(len(method_bytes)) + method_bytes
        if self.seq:
            data += b"\x11" + struct.pack('<Q', self.seq)
        return data
    
    def deserialize(self, data: bytes):
        """Deserialize request from protobuf format"""
        pos = 0
        while pos < len(data):
            if pos >= len(data):
                break
            tag = data[pos]
            pos += 1
            
            if tag == 0x0a:  # Field 1: service_method
                length, pos = self._decode_varint(data, pos)
                self.service_method = data[pos:pos+length].decode('utf-8')
                pos += length
            elif tag == 0x11:  # Field 2: seq
                self.seq = struct.unpack('<Q', data[pos:pos+8])[0]
                pos += 8
            else:
                break
    
    def _encode_varint(self, value: int) -> bytes:
        """Encode varint"""
        result = b""
        while value >= 0x80:
            result += bytes([value & 0x7f | 0x80])
            value >>= 7
        result += bytes([value & 0x7f])
        return result
    
    def _decode_varint(self, data: bytes, pos: int) -> tuple[int, int]:
        """Decode varint"""
        result = 0
        shift = 0
        while pos < len(data):
            byte = data[pos]
            pos += 1
            result |= (byte & 0x7f) << shift
            if not (byte & 0x80):
                break
            shift += 7
        return result, pos


class Response:
    """Protocol Buffers RPC response envelope"""
    
    def __init__(self, service_method: str = "", seq: int = 0, error: str = ""):
        self.service_method = service_method
        self.seq = seq
        self.error = error
    
    def serialize(self) -> bytes:
        """Serialize response to protobuf format"""
        data = b""
        if self.service_method:
            method_bytes = self.service_method.encode('utf-8')
            data += b"\x0a" + self._encode_varint(len(method_bytes)) + method_bytes
        if self.seq:
            data += b"\x11" + struct.pack('<Q', self.seq)
        if self.error:
            error_bytes = self.error.encode('utf-8')
            data += b"\x1a" + self._encode_varint(len(error_bytes)) + error_bytes
        return data
    
    def deserialize(self, data: bytes):
        """Deserialize response from protobuf format"""
        pos = 0
        while pos < len(data):
            if pos >= len(data):
                break
            tag = data[pos]
            pos += 1
            
            if tag == 0x0a:  # Field 1: service_method
                length, pos = self._decode_varint(data, pos)
                self.service_method = data[pos:pos+length].decode('utf-8')
                pos += length
            elif tag == 0x11:  # Field 2: seq
                self.seq = struct.unpack('<Q', data[pos:pos+8])[0]
                pos += 8
            elif tag == 0x1a:  # Field 3: error
                length, pos = self._decode_varint(data, pos)
                self.error = data[pos:pos+length].decode('utf-8')
                pos += length
            else:
                break
    
    def _encode_varint(self, value: int) -> bytes:
        """Encode varint"""
        result = b""
        while value >= 0x80:
            result += bytes([value & 0x7f | 0x80])
            value >>= 7
        result += bytes([value & 0x7f])
        return result
    
    def _decode_varint(self, data: bytes, pos: int) -> tuple[int, int]:
        """Decode varint"""
        result = 0
        shift = 0
        while pos < len(data):
            byte = data[pos]
            pos += 1
            result |= (byte & 0x7f) << shift
            if not (byte & 0x80):
                break
            shift += 7
        return result, pos


def _write_netstring_to_writer(writer: io.IOBase, data: bytes) -> int:
    """Write data as a big-endian netstring to a writer"""
    netstring_data = write_netstring(data)
    return writer.write(netstring_data)


def _read_netstring_from_reader(reader: io.IOBase) -> bytes:
    """Read data from a big-endian netstring from a reader"""
    # Read size header first
    size_buf = reader.read(4)
    if len(size_buf) != 4:
        raise EOFError("Failed to read netstring size")
    
    size = struct.unpack('>I', size_buf)[0]
    if size == 0:
        return b""
    
    # Read payload
    data = reader.read(size)
    if len(data) != size:
        raise EOFError(f"Expected {size} bytes, got {len(data)}")
    
    return data


class Codec(BaseCodec):
    """Protocol Buffers RPC codec implementation"""
    
    def __init__(self, conn: io.IOBase):
        super().__init__(conn)
        self.buf = io.BytesIO()
        self.message_type: Optional[MessageType] = None
        self.lock = threading.Lock()
    
    def _parse_id(self, id_str: str) -> int:
        """Parse string ID to integer"""
        try:
            return int(id_str)
        except (ValueError, TypeError):
            return 0
    
    def read_header(self, message, message_type: MessageType):
        """Read message header based on message type"""
        self.buf = io.BytesIO()
        self.message_type = message_type
        
        try:
            if message_type == MessageType.REQUEST:
                data = _read_netstring_from_reader(self.conn)
                request = Request()
                request.deserialize(data)
                message.method = request.service_method
                message.id = str(request.seq)
                
            elif message_type == MessageType.RESPONSE:
                data = _read_netstring_from_reader(self.conn)
                response = Response()
                response.deserialize(data)
                message.method = response.service_method
                message.id = str(response.seq)
                message.error = response.error
                
            elif message_type == MessageType.EVENT:
                # For events, copy all data to buffer
                while True:
                    chunk = self.conn.read(1024)
                    if not chunk:
                        break
                    self.buf.write(chunk)
                self.buf.seek(0)
                
            else:
                return f"Unrecognized message type: {message_type}"
            
            return None
            
        except Exception as e:
            return f"Read header error: {e}"
    
    def read_body(self, body):
        """Read message body based on message type"""
        if body is None:
            return None
        
        if ProtoMessage is None:
            return "google.protobuf is required for protorpc codec"
        
        try:
            if self.message_type in [MessageType.REQUEST, MessageType.RESPONSE]:
                data = _read_netstring_from_reader(self.conn)
            elif self.message_type == MessageType.EVENT:
                data = self.buf.getvalue()
            else:
                return f"Unrecognized message type: {self.message_type}"
            
            if data and isinstance(body, ProtoMessage):
                body.ParseFromString(data)
            
            return None
            
        except Exception as e:
            return f"Read body error: {e}"
    
    def write(self, message, body):
        """Write message based on message type"""
        if ProtoMessage is None:
            return "google.protobuf is required for protorpc codec"
        
        try:
            msg_type = getattr(message, 'type', MessageType.REQUEST)
            
            with self.lock:
                if msg_type == MessageType.REQUEST:
                    # Write request header
                    request = Request(message.method, self._parse_id(message.id))
                    header_data = request.serialize()
                    _write_netstring_to_writer(self.conn, header_data)
                    
                    # Write request body
                    if body and isinstance(body, ProtoMessage):
                        body_data = body.SerializeToString()
                        _write_netstring_to_writer(self.conn, body_data)
                    
                    # Flush if possible
                    if hasattr(self.conn, 'flush'):
                        self.conn.flush()
                        
                elif msg_type in [MessageType.RESPONSE, MessageType.ERROR]:
                    # Write response header
                    response = Response(message.method, self._parse_id(message.id), message.error)
                    header_data = response.serialize()
                    _write_netstring_to_writer(self.conn, header_data)
                    
                    # Write response body
                    if body and isinstance(body, ProtoMessage):
                        body_data = body.SerializeToString()
                    else:
                        body_data = b""
                    _write_netstring_to_writer(self.conn, body_data)
                    
                    # Flush if possible
                    if hasattr(self.conn, 'flush'):
                        self.conn.flush()
                        
                elif msg_type == MessageType.EVENT:
                    # Write event directly
                    if body and isinstance(body, ProtoMessage):
                        data = body.SerializeToString()
                        self.conn.write(data)
                        
                else:
                    return f"Unrecognized message type: {msg_type}"
            
            return None
            
        except Exception as e:
            return f"Write error: {e}"
    
    def close(self):
        """Close the codec and connection"""
        self.buf.close()
        return super().close()
    
    def string(self) -> str:
        """Return codec name"""
        return "proto-rpc"


def new_codec(conn: io.IOBase) -> Codec:
    """Create a new Protocol Buffers RPC codec
    
    Args:
        conn: The I/O connection
        
    Returns:
        Codec: A new protorpc codec instance
    """
    return Codec(conn)