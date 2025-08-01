"""Netstring implementation for protorpc codec.

This module provides functions to read and write netstring format data
with big-endian encoding, compatible with go-micro's netstring implementation.
"""

import struct
from typing import Tuple, Optional


def write_netstring(data: bytes) -> bytes:
    """Write data to a big-endian netstring format.
    
    Size is always a 32-bit unsigned int in big-endian format,
    followed by the data bytes.
    
    Args:
        data: The data bytes to encode
        
    Returns:
        The netstring formatted bytes (4-byte size + data)
    """
    if not isinstance(data, bytes):
        raise TypeError("data must be bytes")
    
    size = len(data)
    # Pack size as big-endian 32-bit unsigned int
    size_bytes = struct.pack('>I', size)
    return size_bytes + data


def read_netstring(data: bytes, offset: int = 0) -> Tuple[Optional[bytes], int]:
    """Read data from a big-endian netstring format.
    
    Args:
        data: The bytes to read from
        offset: Starting offset in the data
        
    Returns:
        A tuple of (decoded_data, bytes_consumed)
        decoded_data is None if size is 0
        
    Raises:
        ValueError: If data is too short or malformed
        struct.error: If size bytes cannot be unpacked
    """
    if not isinstance(data, bytes):
        raise TypeError("data must be bytes")
    
    if len(data) < offset + 4:
        raise ValueError("data too short for size header")
    
    # Read 4-byte size header in big-endian format
    size_bytes = data[offset:offset + 4]
    size = struct.unpack('>I', size_bytes)[0]
    
    if size == 0:
        return None, 4
    
    if len(data) < offset + 4 + size:
        raise ValueError(f"data too short for payload: expected {size} bytes, got {len(data) - offset - 4}")
    
    payload = data[offset + 4:offset + 4 + size]
    return payload, 4 + size


def read_netstring_from_buffer(buffer: bytes) -> Tuple[Optional[bytes], int]:
    """Read a single netstring from the beginning of a buffer.
    
    This is a convenience function that calls read_netstring with offset=0.
    
    Args:
        buffer: The buffer to read from
        
    Returns:
        A tuple of (decoded_data, bytes_consumed)
    """
    return read_netstring(buffer, 0)