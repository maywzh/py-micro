"""Protocol Buffers codec module for py-micro

This module provides Protocol Buffers encoding/decoding capabilities
for the py-micro framework, compatible with go-micro's proto codec.
"""

from .proto import Codec, new_codec
from .marshaler import Marshaler
from .message import Message, new_message, NewMessage

__all__ = ['Codec', 'new_codec', 'Marshaler', 'Message', 'new_message', 'NewMessage']