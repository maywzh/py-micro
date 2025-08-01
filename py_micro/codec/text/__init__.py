"""Text codec module for py-micro

This module provides text encoding/decoding capabilities
for the py-micro framework, compatible with go-micro's text codec.
"""

from .text import Codec, new_codec
from .marshaler import Marshaler

__all__ = ['Codec', 'new_codec', 'Marshaler']