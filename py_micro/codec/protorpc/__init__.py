"""Protocol Buffers RPC codec module for py-micro

This module provides Protocol Buffers RPC encoding/decoding capabilities
for the py-micro framework, compatible with go-micro's protorpc codec.
"""

from .protorpc import Codec, new_codec

__all__ = ['Codec', 'new_codec']