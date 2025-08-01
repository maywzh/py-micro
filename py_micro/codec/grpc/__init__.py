"""gRPC codec module.

This module provides gRPC encoding and decoding functionality,
corresponding to go-micro/codec/grpc.
"""

from .grpc import Codec, new_codec
from .util import (
    frame_data,
    read_frame,
    write_frame,
    is_compressed,
    compress_data,
    decompress_data
)

__all__ = [
    'Codec', 
    'new_codec',
    'frame_data',
    'read_frame', 
    'write_frame',
    'is_compressed',
    'compress_data',
    'decompress_data'
]