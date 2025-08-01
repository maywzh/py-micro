"""Message implementation for proto codec.

This module provides a Message class that corresponds to go-micro's proto.Message struct,
offering compatible serialization and marshaling functionality.
"""

import json
from typing import Optional, Union


class Message:
    """Protocol Buffers message wrapper.
    
    This class provides a simple wrapper around byte data that is compatible
    with go-micro's proto.Message struct. It supports JSON marshaling/unmarshaling
    and basic protobuf-style operations.
    """
    
    def __init__(self, data: Optional[bytes] = None):
        """Initialize a new Message.
        
        Args:
            data: The byte data to wrap. Defaults to empty bytes.
        """
        self.data = data if data is not None else b''
    
    def marshal_json(self) -> bytes:
        """Marshal the message data as JSON.
        
        Returns:
            The raw data bytes (not JSON-encoded, matching go-micro behavior)
        """
        return self.data
    
    def unmarshal_json(self, data: bytes) -> None:
        """Unmarshal JSON data into the message.
        
        Args:
            data: The JSON data bytes to unmarshal
        """
        self.data = data
    
    def proto_message(self) -> None:
        """Mark this as a protobuf message (compatibility method).
        
        This method exists for compatibility with protobuf interfaces
        but doesn't perform any actual operation.
        """
        pass
    
    def reset(self) -> None:
        """Reset the message to its zero value."""
        self.data = b''
    
    def __str__(self) -> str:
        """Return string representation of the message data.
        
        Returns:
            The message data decoded as UTF-8 string, or repr of bytes if not valid UTF-8
        """
        try:
            return self.data.decode('utf-8')
        except UnicodeDecodeError:
            return repr(self.data)
    
    def __repr__(self) -> str:
        """Return detailed string representation."""
        return f"Message(data={self.data!r})"
    
    def marshal(self) -> bytes:
        """Marshal the message data.
        
        Returns:
            The raw message data bytes
        """
        return self.data
    
    def unmarshal(self, data: bytes) -> None:
        """Unmarshal data into the message.
        
        Args:
            data: The data bytes to unmarshal
        """
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")
        self.data = data
    
    def __eq__(self, other) -> bool:
        """Check equality with another Message."""
        if not isinstance(other, Message):
            return False
        return self.data == other.data
    
    def __len__(self) -> int:
        """Return the length of the message data."""
        return len(self.data)
    
    def __bool__(self) -> bool:
        """Return True if the message contains data."""
        return bool(self.data)


def new_message(data: Optional[bytes] = None) -> Message:
    """Create a new Message instance.
    
    This function provides a factory method for creating Message instances,
    matching the go-micro NewMessage function signature.
    
    Args:
        data: The byte data to wrap. Defaults to empty bytes.
        
    Returns:
        A new Message instance
    """
    return Message(data)


# Alias for compatibility
NewMessage = new_message