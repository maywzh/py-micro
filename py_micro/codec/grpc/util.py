"""gRPC utility functions.

This module provides utility functions for gRPC frame handling,
corresponding to go-micro/codec/grpc/util.go.
"""

import struct
import gzip
import zlib
from typing import Tuple, Optional, BinaryIO
import io

# Constants
MAX_MESSAGE_SIZE = 1024 * 1024 * 4  # 4MB
MAX_INT = (1 << 31) - 1  # Maximum 32-bit signed integer

# Compression flags
COMPRESSION_NONE = 0
COMPRESSION_GZIP = 1
COMPRESSION_DEFLATE = 2


def read_frame(reader: BinaryIO) -> Tuple[int, bytes]:
    """Read a gRPC frame from the reader.
    
    This corresponds to the decode function in go-micro/codec/grpc/util.go
    
    Args:
        reader: Binary reader to read from
        
    Returns:
        Tuple of (compression_flag, message_data)
        
    Raises:
        ValueError: If frame is invalid or too large
        EOFError: If unexpected end of file
    """
    # Read 5-byte header
    header = reader.read(5)
    if len(header) != 5:
        if len(header) == 0:
            raise EOFError("No more data to read")
        raise EOFError("Unexpected end of file while reading header")
    
    # Extract compression flag and message length
    compression_flag = header[0]
    message_length = struct.unpack('>I', header[1:])[0]  # Big-endian uint32
    
    # Handle empty message
    if message_length == 0:
        return compression_flag, b''
    
    # Check message size limits
    if message_length > MAX_INT:
        raise ValueError(f"Message larger than max length allowed ({message_length} vs. {MAX_INT})")
    
    if message_length > MAX_MESSAGE_SIZE:
        raise ValueError(f"Message larger than max size ({message_length} vs. {MAX_MESSAGE_SIZE})")
    
    # Read message data
    message_data = reader.read(message_length)
    if len(message_data) != message_length:
        raise EOFError("Unexpected end of file while reading message data")
    
    return compression_flag, message_data


def write_frame(writer: BinaryIO, compression_flag: int, data: bytes) -> None:
    """Write a gRPC frame to the writer.
    
    This corresponds to the encode function in go-micro/codec/grpc/util.go
    
    Args:
        writer: Binary writer to write to
        compression_flag: Compression flag (0 = none, 1 = gzip, etc.)
        data: Message data to write
        
    Raises:
        ValueError: If compression flag is invalid
        IOError: If write operation fails
    """
    if compression_flag < 0 or compression_flag > 255:
        raise ValueError(f"Invalid compression flag: {compression_flag}")
    
    # Create 5-byte header
    header = struct.pack('>BI', compression_flag, len(data))
    
    # Write header and data
    writer.write(header)
    writer.write(data)


def frame_data(data: bytes, compression_flag: int = COMPRESSION_NONE) -> bytes:
    """Frame data with gRPC header.
    
    Args:
        data: Data to frame
        compression_flag: Compression flag
        
    Returns:
        Framed data with header
    """
    header = struct.pack('>BI', compression_flag, len(data))
    return header + data


def is_compressed(compression_flag: int) -> bool:
    """Check if compression flag indicates compressed data.
    
    Args:
        compression_flag: Compression flag to check
        
    Returns:
        True if data is compressed, False otherwise
    """
    return compression_flag != COMPRESSION_NONE


def compress_data(data: bytes, compression_type: int = COMPRESSION_GZIP) -> bytes:
    """Compress data using specified compression type.
    
    Args:
        data: Data to compress
        compression_type: Type of compression to use
        
    Returns:
        Compressed data
        
    Raises:
        ValueError: If compression type is not supported
    """
    if compression_type == COMPRESSION_NONE:
        return data
    elif compression_type == COMPRESSION_GZIP:
        return gzip.compress(data)
    elif compression_type == COMPRESSION_DEFLATE:
        return zlib.compress(data)
    else:
        raise ValueError(f"Unsupported compression type: {compression_type}")


def decompress_data(data: bytes, compression_type: int) -> bytes:
    """Decompress data using specified compression type.
    
    Args:
        data: Compressed data to decompress
        compression_type: Type of compression used
        
    Returns:
        Decompressed data
        
    Raises:
        ValueError: If compression type is not supported
    """
    if compression_type == COMPRESSION_NONE:
        return data
    elif compression_type == COMPRESSION_GZIP:
        return gzip.decompress(data)
    elif compression_type == COMPRESSION_DEFLATE:
        return zlib.decompress(data)
    else:
        raise ValueError(f"Unsupported compression type: {compression_type}")