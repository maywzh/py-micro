"""JSON codec implementation.

This module provides the main JSON codec functionality,
corresponding to go-micro/codec/json/json.go.
"""

import json
from typing import Any, Optional, Union, BinaryIO
import io
from .. import Message, MessageType
from ..codec import BaseCodec
from .marshaler import Marshaler

# Import protobuf support
from google.protobuf.message import Message as ProtoMessage
PROTOBUF_AVAILABLE = True


class Codec(BaseCodec):
    """JSON codec for handling JSON data.
    
    This corresponds to the Codec struct in go-micro/codec/json/json.go
    """
    
    def __init__(self, rwc: Union[BinaryIO, io.BytesIO]):
        """Initialize JSON codec.
        
        Args:
            rwc: Read/write/close stream
        """
        super().__init__(rwc)
        self.marshaler = Marshaler()
        self.decoder = json.JSONDecoder()
        self.encoder = json.JSONEncoder(ensure_ascii=False, separators=(',', ':'))
    
    def read_header(self, message: Message, message_type: MessageType) -> Optional[Exception]:
        """Read message header from JSON.
        
        Args:
            message: Message object to populate with header data
            message_type: Type of message being read
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            # For JSON codec, we typically don't have separate headers
            # The message type is usually embedded in the JSON structure
            message.type = message_type
            return None
        except Exception as e:
            return e
    
    def read_body(self, body: Any) -> Optional[Exception]:
        """Read message body from JSON.
        
        Args:
            body: Object to populate with body data
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            # Read all available data from the stream
            data = self.rwc.read()
            if not data:
                return None
            
            # Handle protobuf messages if available
            if PROTOBUF_AVAILABLE and isinstance(body, ProtoMessage):
                return self.marshaler.unmarshal(data, body)
            
            # Parse JSON data
            json_str = data.decode('utf-8') if isinstance(data, bytes) else data
            parsed_data = self.decoder.decode(json_str)
            
            # Populate the body object
            if hasattr(body, '__dict__'):
                # For objects with attributes
                if isinstance(parsed_data, dict):
                    for key, value in parsed_data.items():
                        setattr(body, key, value)
                else:
                    if hasattr(body, 'value'):
                        body.value = parsed_data
                    else:
                        raise ValueError("Cannot unmarshal non-dict JSON to object without 'value' attribute")
            elif isinstance(body, dict):
                # For dict objects
                body.clear()
                body.update(parsed_data)
            elif isinstance(body, list) and len(body) == 1:
                # Handle mutable reference pattern
                body[0] = parsed_data
            else:
                # Try using marshaler
                return self.marshaler.unmarshal(data, body)
            
            return None
            
        except Exception as e:
            return e
    
    def write(self, message: Message, body: Any) -> Optional[Exception]:
        """Write message and body as JSON.
        
        Args:
            message: Message header to write
            body: Message body to write
            
        Returns:
            Exception if error occurred, None otherwise
        """
        try:
            # Handle protobuf messages if available
            if PROTOBUF_AVAILABLE and isinstance(body, ProtoMessage):
                data = self.marshaler.marshal(body)
            else:
                # Create a combined message structure
                msg_data = {
                    'header': {
                        'id': message.id,
                        'type': int(message.type),
                        'target': message.target,
                        'method': message.method,
                        'endpoint': message.endpoint,
                        'error': message.error,
                        **message.header
                    },
                    'body': body
                }
                
                # Marshal to JSON
                json_str = self.encoder.encode(msg_data)
                data = json_str.encode('utf-8')
            
            # Write data to stream
            self.rwc.write(data)
            
            # Flush if possible
            if hasattr(self.rwc, 'flush'):
                self.rwc.flush()
                
            return None
            
        except Exception as e:
            return e
    
    def string(self) -> str:
        """Return string representation of codec.
        
        Returns:
            String representation
        """
        return "json"


def new_codec(rwc: Union[BinaryIO, io.BytesIO]) -> Codec:
    """Create a new JSON codec.
    
    This corresponds to the NewCodec function in go-micro/codec/json/json.go
    
    Args:
        rwc: Read/write/close stream
        
    Returns:
        JSON codec instance
    """
    return Codec(rwc)