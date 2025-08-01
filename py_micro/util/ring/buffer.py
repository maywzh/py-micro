"""Package ring provides a simple ring buffer for storing local data"""

import threading
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from queue import Queue, Empty


class Entry:
    """Entry is ring buffer data entry."""
    
    def __init__(self, value: Any, timestamp: Optional[datetime] = None):
        """
        Initialize a new entry.
        
        Args:
            value: The value to store
            timestamp: Timestamp of the entry, defaults to current time
        """
        self.value = value
        self.timestamp = timestamp or datetime.now()


class Stream:
    """Stream is used to stream the buffer."""
    
    def __init__(self, stream_id: str):
        """
        Initialize a new stream.
        
        Args:
            stream_id: Unique identifier for the stream
        """
        self.id = stream_id
        self.entries = Queue(maxsize=128)  # Buffered entries
        self.stop = threading.Event()  # Stop event
        self._closed = False
    
    def close(self):
        """Close the stream."""
        if not self._closed:
            self.stop.set()
            self._closed = True
    
    def is_stopped(self) -> bool:
        """Check if the stream is stopped."""
        return self.stop.is_set()
    
    def put_entry(self, entry: Entry) -> bool:
        """
        Put an entry into the stream.
        
        Args:
            entry: Entry to put
            
        Returns:
            True if entry was put successfully, False if stream is stopped
        """
        if self.is_stopped():
            return False
        
        try:
            self.entries.put_nowait(entry)
            return True
        except:
            return False
    
    def get_entry(self, timeout: Optional[float] = None) -> Optional[Entry]:
        """
        Get an entry from the stream.
        
        Args:
            timeout: Timeout in seconds
            
        Returns:
            Entry if available, None if timeout or stream closed
        """
        try:
            return self.entries.get(timeout=timeout)
        except Empty:
            return None


class Buffer:
    """Buffer is ring buffer."""
    
    def __init__(self, size: int):
        """
        Initialize a new ring buffer.
        
        Args:
            size: Maximum size of the buffer
        """
        self.size = size
        self.streams: Dict[str, Stream] = {}
        self.vals: List[Entry] = []
        self._lock = threading.RWLock()
    
    def put(self, value: Any) -> None:
        """
        Put adds a new value to ring buffer.
        
        Args:
            value: Value to add to the buffer
        """
        with self._lock.gen_wlock():
            # Create new entry
            entry = Entry(value)
            self.vals.append(entry)
            
            # Trim if bigger than size required
            if len(self.vals) > self.size:
                self.vals = self.vals[1:]
            
            # Send to every stream
            streams_to_remove = []
            for stream_id, stream in self.streams.items():
                if stream.is_stopped():
                    streams_to_remove.append(stream_id)
                else:
                    stream.put_entry(entry)
            
            # Remove stopped streams
            for stream_id in streams_to_remove:
                if stream_id in self.streams:
                    del self.streams[stream_id]
    
    def get(self, n: int) -> List[Entry]:
        """
        Get returns the last n entries.
        
        Args:
            n: Number of entries to return
            
        Returns:
            List of the last n entries
        """
        with self._lock.gen_rlock():
            # Reset any invalid values
            if n > len(self.vals) or n < 0:
                n = len(self.vals)
            
            # Create a delta
            delta = len(self.vals) - n
            
            # Return the delta set
            return self.vals[delta:]
    
    def since(self, timestamp: datetime) -> List[Entry]:
        """
        Return the entries since a specific time.
        
        Args:
            timestamp: Timestamp to filter from
            
        Returns:
            List of entries since the given timestamp
        """
        with self._lock.gen_rlock():
            # Return all values if timestamp is None or epoch
            if timestamp is None or timestamp == datetime.fromtimestamp(0):
                return self.vals[:]
            
            # If it's in the future return nothing
            if timestamp > datetime.now():
                return []
            
            for i, entry in enumerate(self.vals):
                # Find the starting point
                if entry.timestamp >= timestamp:
                    return self.vals[i:]
            
            return []
    
    def stream(self) -> Tuple[Stream, str]:
        """
        Stream logs from the buffer.
        
        Returns:
            Tuple of (stream, stream_id) for reading entries
        """
        with self._lock.gen_wlock():
            stream_id = str(uuid.uuid4())
            stream = Stream(stream_id)
            self.streams[stream_id] = stream
            return stream, stream_id
    
    def get_size(self) -> int:
        """
        Size returns the size of the ring buffer.
        
        Returns:
            Maximum size of the buffer
        """
        return self.size


# Simple RWLock implementation for Python
class RWLock:
    """Simple read-write lock implementation."""
    
    def __init__(self):
        self._read_ready = threading.Condition(threading.RLock())
        self._readers = 0
    
    def gen_rlock(self):
        """Generate read lock context manager."""
        return self._ReadLock(self)
    
    def gen_wlock(self):
        """Generate write lock context manager."""
        return self._WriteLock(self)
    
    class _ReadLock:
        def __init__(self, rwlock):
            self.rwlock = rwlock
        
        def __enter__(self):
            self.rwlock._read_ready.acquire()
            try:
                self.rwlock._readers += 1
            finally:
                self.rwlock._read_ready.release()
        
        def __exit__(self, exc_type, exc_val, exc_tb):
            self.rwlock._read_ready.acquire()
            try:
                self.rwlock._readers -= 1
                if self.rwlock._readers == 0:
                    self.rwlock._read_ready.notifyAll()
            finally:
                self.rwlock._read_ready.release()
    
    class _WriteLock:
        def __init__(self, rwlock):
            self.rwlock = rwlock
        
        def __enter__(self):
            self.rwlock._read_ready.acquire()
            while self.rwlock._readers > 0:
                self.rwlock._read_ready.wait()
        
        def __exit__(self, exc_type, exc_val, exc_tb):
            self.rwlock._read_ready.release()


# Monkey patch threading module if RWLock doesn't exist
if not hasattr(threading, 'RWLock'):
    threading.RWLock = RWLock


def new(size: int) -> Buffer:
    """
    New returns a new buffer of the given size.
    
    Args:
        size: Maximum size of the ring buffer
        
    Returns:
        New Buffer instance
    """
    return Buffer(size)