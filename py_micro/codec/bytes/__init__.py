"""Bytes codec module.

This module provides byte-level encoding and decoding functionality,
corresponding to go-micro/codec/bytes.
"""

from .bytes import Codec, Frame, new_codec
from .marshaler import Marshaler

__all__ = ['Codec', 'Frame', 'new_codec', 'Marshaler']