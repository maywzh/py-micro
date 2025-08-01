"""HTTP profile implementation for py-micro.

Provides HTTP-based profiling endpoints.
"""

import asyncio
import cProfile
import io
import pstats
import threading
import time
from typing import Any, Dict, List, Optional
from aiohttp import web
from .profile import Profile, ProfileType, ProfileData


class HTTPProfile(Profile):
    """HTTP-based profile implementation."""
    
    def __init__(self, host: str = "localhost", port: int = 6060):
        self.host = host
        self.port = port
        self.app: Optional[web.Application] = None
        self.runner: Optional[web.AppRunner] = None
        self.site: Optional[web.TCPSite] = None
        self._running = False
        self._profiler: Optional[cProfile.Profile] = None
        self._profile_lock = threading.Lock()
    
    async def start(self) -> None:
        """Start the HTTP profiling server."""
        if self._running:
            return
        
        self.app = web.Application()
        self._setup_routes()
        
        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        
        self.site = web.TCPSite(self.runner, self.host, self.port)
        await self.site.start()
        
        self._running = True
        print(f"Profile server started on http://{self.host}:{self.port}")
    
    async def stop(self) -> None:
        """Stop the HTTP profiling server."""
        if not self._running:
            return
        
        if self.site:
            await self.site.stop()
        
        if self.runner:
            await self.runner.cleanup()
        
        self._running = False
        print("Profile server stopped")
    
    def _setup_routes(self) -> None:
        """Setup HTTP routes for profiling endpoints."""
        if not self.app:
            return
        
        self.app.router.add_get('/debug/pprof/', self._index_handler)
        self.app.router.add_get('/debug/pprof/profile', self._cpu_profile_handler)
        self.app.router.add_get('/debug/pprof/heap', self._heap_profile_handler)
        self.app.router.add_get('/debug/pprof/goroutine', self._goroutine_profile_handler)
        self.app.router.add_get('/debug/pprof/block', self._block_profile_handler)
        self.app.router.add_get('/debug/pprof/mutex', self._mutex_profile_handler)
    
    async def _index_handler(self, request: web.Request) -> web.Response:
        """Handle index page."""
        html = """
        <html>
        <head><title>Profile Index</title></head>
        <body>
        <h1>Profile Index</h1>
        <ul>
        <li><a href="/debug/pprof/profile">CPU Profile</a></li>
        <li><a href="/debug/pprof/heap">Heap Profile</a></li>
        <li><a href="/debug/pprof/goroutine">Goroutine Profile</a></li>
        <li><a href="/debug/pprof/block">Block Profile</a></li>
        <li><a href="/debug/pprof/mutex">Mutex Profile</a></li>
        </ul>
        </body>
        </html>
        """
        return web.Response(text=html, content_type='text/html')
    
    async def _cpu_profile_handler(self, request: web.Request) -> web.Response:
        """Handle CPU profile request."""
        duration = float(request.query.get('seconds', '30'))
        profile_data = await self.profile(ProfileType.CPU, duration)
        return web.Response(
            body=profile_data.data,
            content_type='application/octet-stream',
            headers={'Content-Disposition': 'attachment; filename="profile.prof"'}
        )
    
    async def _heap_profile_handler(self, request: web.Request) -> web.Response:
        """Handle heap profile request."""
        profile_data = await self.profile(ProfileType.HEAP)
        return web.Response(
            body=profile_data.data,
            content_type='application/octet-stream',
            headers={'Content-Disposition': 'attachment; filename="heap.prof"'}
        )
    
    async def _goroutine_profile_handler(self, request: web.Request) -> web.Response:
        """Handle goroutine profile request."""
        profile_data = await self.profile(ProfileType.GOROUTINE)
        return web.Response(
            body=profile_data.data,
            content_type='text/plain'
        )
    
    async def _block_profile_handler(self, request: web.Request) -> web.Response:
        """Handle block profile request."""
        profile_data = await self.profile(ProfileType.BLOCK)
        return web.Response(
            body=profile_data.data,
            content_type='application/octet-stream'
        )
    
    async def _mutex_profile_handler(self, request: web.Request) -> web.Response:
        """Handle mutex profile request."""
        profile_data = await self.profile(ProfileType.MUTEX)
        return web.Response(
            body=profile_data.data,
            content_type='application/octet-stream'
        )
    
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
        """Generate CPU profile."""
        profiler = cProfile.Profile()
        
        # Start profiling
        profiler.enable()
        
        # Wait for the specified duration
        await asyncio.sleep(duration)
        
        # Stop profiling
        profiler.disable()
        
        # Convert to bytes
        s = io.StringIO()
        ps = pstats.Stats(profiler, stream=s)
        ps.sort_stats('cumulative')
        ps.print_stats()
        
        return ProfileData(
            profile_type=ProfileType.CPU,
            data=s.getvalue().encode('utf-8'),
            duration=duration,
            metadata={"profiler": "cProfile"}
        )
    
    async def _heap_profile(self) -> ProfileData:
        """Generate heap profile."""
        import tracemalloc
        if not tracemalloc.is_tracing():
            tracemalloc.start()
        
        snapshot = tracemalloc.take_snapshot()
        top_stats = snapshot.statistics('lineno')
        
        output = ["Heap Profile (Top 20 allocations):\n"]
        for index, stat in enumerate(top_stats[:20], 1):
            output.append(f"{index}. {stat}\n")
        
        data = "".join(output).encode('utf-8')
        
        return ProfileData(
            profile_type=ProfileType.HEAP,
            data=data,
            metadata={"profiler": "tracemalloc"}
        )
    
    async def _goroutine_profile(self) -> ProfileData:
        """Generate goroutine profile (thread equivalent in Python)."""
        import threading
        
        threads = threading.enumerate()
        output = [f"Thread Profile ({len(threads)} threads):\n\n"]
        
        for i, thread in enumerate(threads, 1):
            output.append(f"Thread {i}: {thread.name} (ID: {thread.ident})\n")
            output.append(f"  Alive: {thread.is_alive()}\n")
            output.append(f"  Daemon: {thread.daemon}\n\n")
        
        return ProfileData(
            profile_type=ProfileType.GOROUTINE,
            data="".join(output).encode('utf-8'),
            metadata={"profiler": "threading"}
        )
    
    async def _block_profile(self) -> ProfileData:
        """Generate block profile."""
        # Python doesn't have direct equivalent to Go's block profiling
        # This is a placeholder implementation
        data = b"Block profiling not directly supported in Python\n"
        
        return ProfileData(
            profile_type=ProfileType.BLOCK,
            data=data,
            metadata={"profiler": "placeholder"}
        )
    
    async def _mutex_profile(self) -> ProfileData:
        """Generate mutex profile."""
        # Python doesn't have direct equivalent to Go's mutex profiling
        # This is a placeholder implementation
        data = b"Mutex profiling not directly supported in Python\n"
        
        return ProfileData(
            profile_type=ProfileType.MUTEX,
            data=data,
            metadata={"profiler": "placeholder"}
        )
    
    def string(self) -> str:
        """Return string representation."""
        return f"http://{self.host}:{self.port}"


def New(**kwargs) -> HTTPProfile:
    """Create a new HTTP Profile instance."""
    return HTTPProfile(**kwargs)