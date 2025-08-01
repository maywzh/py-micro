"""JSON codec module.

This module provides JSON encoding and decoding functionality,
corresponding to go-micro/codec/json.
"""

from .json import Codec, new_codec
from .marshaler import Marshaler

__all__ = ['Codec', 'new_codec', 'Marshaler']