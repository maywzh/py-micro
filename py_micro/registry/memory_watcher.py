"""
Memory registry watcher implementation.

This file corresponds to the go-micro registry/memory_watcher.go implementation.
"""

import asyncio
import uuid
from typing import Optional

# Import interfaces and types without circular imports
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .types import Service
    from .options import WatchOptions
    from .watcher import Result, Watcher
else:
    # Placeholders to avoid circular imports
    Service = None
    WatchOptions = None
    Result = None
    Watcher = object


class MemoryWatcher:
    """
    Memory registry watcher implementation.
    
    This corresponds to memWatcher in go-micro.
    """
    
    def __init__(self, wo: 'WatchOptions', res: asyncio.Queue, exit_event: asyncio.Event, id: str = None):
        """Initialize memory watcher."""
        self.wo = wo  # Watch options
        self.res = res  # Results queue
        self.exit = exit_event  # Exit event
        self.id = id or str(uuid.uuid4())  # Unique ID
    
    async def next(self) -> Optional['Result']:
        """
        Get the next result. Blocks until a result is available or watcher is stopped.
        
        This corresponds to Next() in go-micro.
        """
        while True:
            # Wait for either a result or exit signal
            exit_task = asyncio.create_task(self.exit.wait())
            res_task = asyncio.create_task(self.res.get())
            
            done, pending = await asyncio.wait(
                [exit_task, res_task],
                return_when=asyncio.FIRST_COMPLETED
            )
            
            # Cancel pending tasks
            for task in pending:
                task.cancel()
            
            # Exit signal received
            if exit_task in done and exit_task.result():
                from .types import Errors
                raise Errors.ErrWatcherStopped
            
            # Result received
            if res_task in done:
                r = res_task.result()
                # Filter service if specified in watch options
                if self.wo.service and r.service and r.service.name != self.wo.service:
                    continue
                return r
    
    async def stop(self) -> None:
        """
        Stop the watcher.
        
        This corresponds to Stop() in go-micro.
        """
        # Check if already stopped
        if self.exit.is_set():
            return
        
        # Signal stop
        self.exit.set()