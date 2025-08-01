
import io
from typing import Optional

class Buffer:
    """Buffer wraps a BytesIO buffer and provides a close method that resets the buffer."""
    
    def __init__(self, buffer: Optional[io.BytesIO] = None) -> None:
        """Initialize a new Buffer.
        
        Args:
            buffer: Optional BytesIO buffer to wrap. If None, creates a new one.
        """
        if buffer is None:
            self._buffer = io.BytesIO()
        else:
            self._buffer = buffer

    def __getattr__(self, name):
        """Delegate attribute access to the underlying buffer."""
        return getattr(self._buffer, name)

    def close(self) -> None:
        """Close resets the buffer to be empty, but it retains the underlying storage for use by future writes.
        
        Returns:
            None: Always returns None (equivalent to Go's nil error)
        """
        self._buffer.seek(0)
        self._buffer.truncate(0)

def new(buffer: Optional[io.BytesIO] = None) -> Buffer:
    """New creates a new Buffer wrapping the given BytesIO buffer.
    
    Args:
        buffer: Optional BytesIO buffer to wrap. If None, creates a new one.
        
    Returns:
        Buffer: A new Buffer instance
    """
    return Buffer(buffer)


