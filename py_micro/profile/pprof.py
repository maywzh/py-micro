"""Pprof profile implementation for py-micro.

Provides pprof-compatible profiling.
"""

import asyncio
import cProfile
import io
import pstats
import tempfile
import os
from typing import Any, Dict, List, Optional
from .profile import Profile, ProfileType, ProfileData


class PprofProfile(Profile):
    """Pprof-compatible profile implementation."""
    
    def __init__(self, output_dir: Optional[str] = None, **kwargs):
        self.output_dir = output_dir or tempfile.gettempdir()
        self._running = False
        self._profiler: Optional[cProfile.Profile] = None
    
    async def start(self) -> None:
        """Start the profiler."""
        if self._running:
            return
        
        self._profiler = cProfile.Profile()
        self._profiler.enable()
        self._running = True
    
    async def stop(self) -> None:
        """Stop the profiler."""
        if not self._running or not self._profiler:
            return
        
        self._profiler.disable()
        self._running = False
    
    async def profile(self, profile_type: ProfileType, duration: Optional[float] = None) -> ProfileData:
        """Generate a profile of the specified type."""
        if profile_type == ProfileType.CPU:
            return await self._cpu_profile(duration or 30.0)
        elif profile_type == ProfileType.HEAP:
            return await self._heap_profile()
        elif profile_type == ProfileType.GOROUTINE:
            return await self._goroutine_profile()
        elif profile_type == ProfileType.BLOCK:
            return await self._block_profile()
        elif profile_type == ProfileType.MUTEX:
            return await self._mutex_profile()
        else:
            raise ValueError(f"Unsupported profile type: {profile_type}")
    
    async def _cpu_profile(self, duration: float) -> ProfileData:
        """Generate CPU profile in pprof format."""
        profiler = cProfile.Profile()
        
        # Start profiling
        profiler.enable()
        
        # Wait for the specified duration
        await asyncio.sleep(duration)
        
        # Stop profiling
        profiler.disable()
        
        # Save to temporary file
        temp_file = os.path.join(self.output_dir, f"cpu_profile_{int(asyncio.get_event_loop().time())}.prof")
        profiler.dump_stats(temp_file)
        
        # Read the profile data
        with open(temp_file, 'rb') as f:
            data = f.read()
        
        # Clean up temporary file
        try:
            os.remove(temp_file)
        except OSError:
            pass
        
        return ProfileData(
            profile_type=ProfileType.CPU,
            data=data,
            duration=duration,
            metadata={
                "profiler": "cProfile",
                "format": "pprof",
                "temp_file": temp_file
            }
        )
    
    async def _heap_profile(self) -> ProfileData:
        """Generate heap profile."""
        import tracemalloc
        if not tracemalloc.is_tracing():
            tracemalloc.start()
        
        snapshot = tracemalloc.take_snapshot()
        
        # Convert to pprof-like format
        output = []
        output.append("heap profile:\n")
        
        top_stats = snapshot.statistics('lineno')
        for stat in top_stats[:50]:  # Top 50 allocations
            output.append(f"{stat.size} bytes in {stat.count} objects at {stat.traceback.format()[0]}\n")
        
        data = "".join(output).encode('utf-8')
        
        return ProfileData(
            profile_type=ProfileType.HEAP,
            data=data,
            metadata={
                "profiler": "tracemalloc",
                "format": "pprof-like"
            }
        )
    
    async def _goroutine_profile(self) -> ProfileData:
        """Generate goroutine profile (thread equivalent)."""
        import threading
        import sys
        
        threads = threading.enumerate()
        
        output = []
        output.append(f"goroutine profile: total {len(threads)}\n")
        
        for thread in threads:
            output.append(f"\n# {thread.name} (ID: {thread.ident})\n")
            
            # Get thread frame if possible
            frame = sys._current_frames().get(thread.ident)
            if frame:
                output.append(f"1 @ {frame.f_code.co_filename}:{frame.f_lineno}\n")
                output.append(f"#\t{frame.f_code.co_name}\n")
            else:
                output.append("1 @ <unknown>\n")
        
        return ProfileData(
            profile_type=ProfileType.GOROUTINE,
            data="".join(output).encode('utf-8'),
            metadata={
                "profiler": "threading",
                "format": "pprof-like"
            }
        )
    
    async def _block_profile(self) -> ProfileData:
        """Generate block profile."""
        # Python doesn't have direct equivalent to Go's block profiling
        output = [
            "block profile: total 0\n",
            "# Block profiling not directly supported in Python\n",
            "# This would require custom instrumentation\n"
        ]
        
        return ProfileData(
            profile_type=ProfileType.BLOCK,
            data="".join(output).encode('utf-8'),
            metadata={
                "profiler": "placeholder",
                "format": "pprof-like"
            }
        )
    
    async def _mutex_profile(self) -> ProfileData:
        """Generate mutex profile."""
        # Python doesn't have direct equivalent to Go's mutex profiling
        output = [
            "mutex profile: total 0\n",
            "# Mutex profiling not directly supported in Python\n",
            "# This would require custom lock instrumentation\n"
        ]
        
        return ProfileData(
            profile_type=ProfileType.MUTEX,
            data="".join(output).encode('utf-8'),
            metadata={
                "profiler": "placeholder",
                "format": "pprof-like"
            }
        )
    
    def string(self) -> str:
        """Return string representation."""
        return f"pprof (output_dir: {self.output_dir})"


def New(**kwargs) -> PprofProfile:
    """Create a new Pprof Profile instance."""
    return PprofProfile(**kwargs)