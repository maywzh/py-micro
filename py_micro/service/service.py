from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union
import asyncio
import signal
import sys
import threading
from contextlib import asynccontextmanager
from ..client import Client, DefaultClient

# Import options and dependencies
from .options import Options, Option, new_options


from ..server import Server, DefaultServer

from ..cmd import Cmd, DefaultCmd
from ..debug.profile import Profile, DefaultProfile

# Placeholder if profile module doesn't exist
from ..logger import Logger, DefaultLogger


# Service interface - matches go-micro Service interface
class Service(ABC):
    """Service interface - matches go-micro Service interface"""

    @abstractmethod
    def name(self) -> str:
        """The service name"""
        pass

    @abstractmethod
    def init(self, *opts: Option) -> None:
        """Initialise options"""
        pass

    @abstractmethod
    def options(self) -> Options:
        """Returns the current options"""
        pass

    @abstractmethod
    def client(self) -> Client:
        """Client is used to call services"""
        pass

    @abstractmethod
    def server(self) -> Server:
        """Server is for handling requests and events"""
        pass

    @abstractmethod
    def string(self) -> str:
        """The service implementation"""
        pass

    @abstractmethod
    async def start(self) -> None:
        """Start the service"""
        pass

    @abstractmethod
    async def stop(self) -> None:
        """Stop the service"""
        pass

    @abstractmethod
    def handle(self, v: Any) -> None:
        """Handle is used to set a handler for the service"""
        pass

    @abstractmethod
    async def run(self) -> None:
        """Run the service"""
        pass


# service struct - matches go-micro service struct
class service(Service):
    """service struct - matches go-micro service struct"""

    def __init__(self, opts: Options):
        self.opts = opts
        self.once = threading.Lock()  # Python equivalent of sync.Once
        self._started = False

    def name(self) -> str:
        """The service name - matches go-micro Name method"""
        return self.opts.cmd.app().name if hasattr(self.opts.cmd.app(), "name") else ""

    def init(self, *opts: Option) -> None:
        """Initialise options - matches go-micro Init method"""
        # Process options
        for o in opts:
            o(self.opts)

        # Initialise the command flags, action, etc
        if hasattr(self.opts.cmd, "init"):
            self.opts.cmd.init(
                cmd_name(self.name()),
                cmd_description(f"a {self.name()} service"),
            )

    def options(self) -> Options:
        """Returns the current options - matches go-micro Options method"""
        return self.opts

    def client(self) -> Client:
        """Client is used to call services - matches go-micro Client method"""
        return self.opts.client

    def server(self) -> Server:
        """Server is for handling requests and events - matches go-micro Server method"""
        return self.opts.server

    def string(self) -> str:
        """The service implementation - matches go-micro String method"""
        return "service"

    async def start(self) -> None:
        """Start the service - matches go-micro Start method"""
        with self.once:
            if self._started:
                return

            # Execute before start functions
            for fn in self.opts.before_start:
                try:
                    if asyncio.iscoroutinefunction(fn):
                        await fn()
                    else:
                        fn()
                except Exception as e:
                    if hasattr(self.opts.logger, "logf"):
                        self.opts.logger.logf(
                            40, "Error executing before start function: %s", str(e)
                        )  # ERROR level

            # Start the server
            if hasattr(self.opts.server, "start"):
                if asyncio.iscoroutinefunction(self.opts.server.start):
                    await self.opts.server.start()
                else:
                    self.opts.server.start()

            # Execute after start functions
            for fn in self.opts.after_start:
                try:
                    if asyncio.iscoroutinefunction(fn):
                        await fn()
                    else:
                        fn()
                except Exception as e:
                    if hasattr(self.opts.logger, "logf"):
                        self.opts.logger.logf(
                            40, "Error executing after start function: %s", str(e)
                        )  # ERROR level

            self._started = True

    async def stop(self) -> None:
        """Stop the service - matches go-micro Stop method"""
        # Execute before stop functions
        for fn in self.opts.before_stop:
            try:
                if asyncio.iscoroutinefunction(fn):
                    await fn()
                else:
                    fn()
            except Exception as e:
                if hasattr(self.opts.logger, "logf"):
                    self.opts.logger.logf(
                        40, "Error executing before stop function: %s", str(e)
                    )  # ERROR level

        # Stop the server
        if hasattr(self.opts.server, "stop"):
            if asyncio.iscoroutinefunction(self.opts.server.stop):
                await self.opts.server.stop()
            else:
                self.opts.server.stop()

        # Execute after stop functions
        for fn in self.opts.after_stop:
            try:
                if asyncio.iscoroutinefunction(fn):
                    await fn()
                else:
                    fn()
            except Exception as e:
                if hasattr(self.opts.logger, "logf"):
                    self.opts.logger.logf(
                        40, "Error executing after stop function: %s", str(e)
                    )  # ERROR level

    def handle(self, v: Any) -> None:
        """Handle is used to set a handler for the service - matches go-micro Handle method"""
        if hasattr(self.opts.server, "handle"):
            self.opts.server.handle(v)

    async def run(self) -> None:
        """Run the service - matches go-micro Run method"""
        # Parse the command line
        if hasattr(self.opts.cmd, "app") and hasattr(self.opts.cmd.app(), "run"):
            # If cmd has custom action, run it
            if hasattr(self.opts.cmd.app(), "action") and self.opts.cmd.app().action:
                try:
                    if asyncio.iscoroutinefunction(self.opts.cmd.app().action):
                        await self.opts.cmd.app().action()
                    else:
                        self.opts.cmd.app().action()
                    return
                except Exception as e:
                    if hasattr(self.opts.logger, "logf"):
                        self.opts.logger.logf(
                            40, "Error executing cmd action: %s", str(e)
                        )  # ERROR level
                    return

        # Start profiler if enabled
        if hasattr(self.opts.profile, "start"):
            self.opts.profile.start()

        # Start the service
        await self.start()

        # Setup signal handling if enabled
        if self.opts.signal:
            self._setup_signal_handlers()

        # Wait for termination signal or context cancellation
        try:
            # Create a future that will be set when we need to stop
            stop_future = asyncio.Future()

            # Set up signal handlers to set the future
            def signal_handler(signum, frame):
                if not stop_future.done():
                    stop_future.set_result(signum)

            if self.opts.signal:
                signal.signal(signal.SIGINT, signal_handler)
                signal.signal(signal.SIGTERM, signal_handler)

            # Wait for stop signal
            await stop_future

        except KeyboardInterrupt:
            pass
        finally:
            # Stop profiler if enabled
            if hasattr(self.opts.profile, "stop"):
                self.opts.profile.stop()

            # Stop the service
            await self.stop()

    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""

        def signal_handler(signum, frame):
            if hasattr(self.opts.logger, "logf"):
                self.opts.logger.logf(
                    20, "Received signal %d, shutting down...", signum
                )  # INFO level
            # Create a task to stop the service
            asyncio.create_task(self.stop())

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)


# New creates and returns a new Service based on the packages within.
# matches go-micro New function
def new(*opts: Option) -> Service:
    """New creates and returns a new Service - matches go-micro New function"""
    options = new_options(*opts)
    return service(options)


# Placeholder functions for cmd options
# These would be implemented in the cmd module
def cmd_name(name: str):
    """Placeholder for cmd.Name option"""
    return lambda c: (
        setattr(c.app(), "name", name)
        if hasattr(c, "app") and hasattr(c.app(), "name")
        else None
    )


def cmd_description(desc: str):
    """Placeholder for cmd.Description option"""
    return lambda c: (
        setattr(c.app(), "description", desc)
        if hasattr(c, "app") and hasattr(c.app(), "description")
        else None
    )


# Legacy compatibility - matches existing py-micro interface
class RpcService(Service):
    """Legacy RpcService for backward compatibility"""

    def __init__(self, *opts: Option):
        self._service = new(*opts)

    def name(self) -> str:
        return self._service.name()

    def init(self, *opts: Option) -> None:
        self._service.init(*opts)

    def options(self) -> Options:
        return self._service.options()

    def client(self) -> Client:
        return self._service.client()

    def server(self) -> Server:
        return self._service.server()

    def string(self) -> str:
        return self._service.string()

    async def start(self) -> None:
        await self._service.start()

    async def stop(self) -> None:
        await self._service.stop()

    def handle(self, v: Any) -> None:
        self._service.handle(v)

    async def run(self) -> None:
        await self._service.run()


# Legacy function for backward compatibility
def new_service(*opts: Option) -> RpcService:
    """Legacy new_service function for backward compatibility"""
    return RpcService(*opts)
