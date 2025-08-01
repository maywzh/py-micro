"""Profile core implementation for py-micro.

Provides profiling and debugging interface.
"""

import asyncio
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass
from enum import Enum


class ProfileType(Enum):
    """Supported profile types."""
    CPU = "cpu"
    MEMORY = "memory"
    GOROUTINE = "goroutine"
    HEAP = "heap"
    BLOCK = "block"
    MUTEX = "mutex"


@dataclass
class ProfileData:
    """Profile data container."""
    profile_type: ProfileType
    data: bytes
    metadata: Optional[Dict[str, Any]] = None
    duration: Optional[float] = None


class Profile(ABC):
    """Profile interface for debugging and profiling."""
    
    @abstractmethod
    async def start(self) -> None:
        """Start the profiler."""
        pass
    
    @abstractmethod
    async def stop(self) -> None:
        """Stop the profiler."""
        pass
    
    @abstractmethod
    async def profile(self, profile_type: ProfileType, duration: Optional[float] = None) -> ProfileData:
        """Generate a profile of the specified type."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return string representation."""
        pass


class NoOpProfile(Profile):
    """No-operation profile implementation."""
    
    def __init__(self):
        self._running = False
    
    async def start(self) -> None:
        """Start the profiler."""
        self._running = True
    
    async def stop(self) -> None:
        """Stop the profiler."""
        self._running = False
    
    async def profile(self, profile_type: ProfileType, duration: Optional[float] = None) -> ProfileData:
        """Generate a dummy profile."""
        # Return empty profile data
        return ProfileData(
            profile_type=profile_type,
            data=b"# No-op profile data\n",
            duration=duration or 0.0,
            metadata={"profiler": "noop"}
        )
    
    def string(self) -> str:
        """Return string representation."""
        return "noop"


# Type alias for options
Option = Callable[[Profile], None]


def New(profile_type: str = "noop", **kwargs) -> Profile:
    """Create a new Profile instance."""
    if profile_type == "noop":
        return NoOpProfile()
    elif profile_type == "http":
        from .http import HTTPProfile
        return HTTPProfile(**kwargs)
    elif profile_type == "pprof":
        from .pprof import PprofProfile
        return PprofProfile(**kwargs)
    else:
        raise ValueError(f"Unknown profile type: {profile_type}")


# Default profile instance
DefaultProfile: Optional[Profile] = None


def get_default_profile() -> Profile:
    """Get or create the default profile."""
    global DefaultProfile
    if DefaultProfile is None:
        DefaultProfile = New("noop")
    return DefaultProfile


def set_default_profile(profile: Profile) -> None:
    """Set the default profile."""
    global DefaultProfile
    DefaultProfile = profile