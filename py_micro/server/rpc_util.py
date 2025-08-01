"""RPC utility functions for py-micro server."""

import threading
from typing import Optional


class WaitGroup:
    """Waitgroup for global management of connections."""
    
    def __init__(self, global_wg: Optional['WaitGroup'] = None):
        """Initialize waitgroup.
        
        Args:
            global_wg: Global waitgroup for process management
        """
        # global waitgroup
        self.gg: Optional['WaitGroup'] = global_wg
        # local waitgroup
        self.lg = threading.Event()
        self._count = 0
        self._lock = threading.Lock()
    
    def add(self, i: int) -> None:
        """Add to waitgroup counter.
        
        Args:
            i: Number to add to counter
        """
        with self._lock:
            self._count += i
            if self._count > 0:
                self.lg.clear()
        
        if self.gg is not None:
            self.gg.add(i)
    
    def done(self) -> None:
        """Mark one item as done."""
        with self._lock:
            self._count -= 1
            if self._count <= 0:
                self._count = 0
                self.lg.set()
        
        if self.gg is not None:
            self.gg.done()
    
    def wait(self) -> None:
        """Wait for all items to be done.
        
        Only waits on local group.
        """
        self.lg.wait()


def new_wait_group(global_wg: Optional[WaitGroup] = None) -> WaitGroup:
    """Create a new double waitgroup for global management of processes.
    
    Args:
        global_wg: Global waitgroup for process management
        
    Returns:
        New waitgroup instance
    """
    return WaitGroup(global_wg)


# Alias for compatibility
def wait(global_wg: Optional[WaitGroup] = None) -> WaitGroup:
    """Create a new waitgroup (alias for new_wait_group).
    
    Args:
        global_wg: Global waitgroup for process management
        
    Returns:
        New waitgroup instance
    """
    return new_wait_group(global_wg)