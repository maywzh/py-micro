"""NoOp profile implementation for py-micro.

Provides a no-operation profiling implementation.
"""

import asyncio
from typing import Any, Dict, List, Optional
from .profile import Profile, ProfileType, ProfileData


class NoOpProfile(Profile):
    """No-operation profile implementation."""
    
    def __init__(self, **kwargs):
        self._running = False
    
    async def start(self) -> None:
        """Start the profiler (no-op)."""
        self._running = True
    
    async def stop(self) -> None:
        """Stop the profiler (no-op)."""
        self._running = False
    
    async def profile(self, profile_type: ProfileType, duration: Optional[float] = None) -> ProfileData:
        """Generate a dummy profile."""
        # Generate profile type specific dummy data
        if profile_type == ProfileType.CPU:
            data = b"# No-op CPU profile\n# Duration: {duration or 0.0}s\n"
        elif profile_type == ProfileType.HEAP:
            data = b"# No-op heap profile\n# No memory allocations tracked\n"
        elif profile_type == ProfileType.GOROUTINE:
            data = b"# No-op goroutine profile\n# No goroutines tracked\n"
        elif profile_type == ProfileType.BLOCK:
            data = b"# No-op block profile\n# No blocking operations tracked\n"
        elif profile_type == ProfileType.MUTEX:
            data = b"# No-op mutex profile\n# No mutex contention tracked\n"
        else:
            data = b"# No-op profile\n# Unknown profile type\n"
        
        return ProfileData(
            profile_type=profile_type,
            data=data,
            duration=duration or 0.0,
            metadata={
                "profiler": "noop",
                "running": self._running
            }
        )
    
    def string(self) -> str:
        """Return string representation."""
        return "noop"


def New(**kwargs) -> NoOpProfile:
    """Create a new NoOp Profile instance."""
    return NoOpProfile(**kwargs)