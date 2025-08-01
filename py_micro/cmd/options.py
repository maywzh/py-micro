"""Command options and factory functions for py-micro.

This module corresponds to go-micro/cmd/options.go and provides the Options class
and various option functions for configuring command line behavior.
"""

import argparse
import asyncio
import sys
from typing import Dict, Any, Optional, List, Callable, Union, Type
import os
from pathlib import Path
import json
import yaml
from contextlib import contextmanager

# Import py-micro components
from ..logger import get_logger, set_logger, Logger
from ..config import Config, get_config

# TODO: Import these once implemented
# from ..auth import Auth
# from ..broker import Broker
# from ..cache import Cache
# from ..client import Client
# from ..registry import Registry
# from ..selector import Selector
# from ..server import Server
# from ..store import Store
# from ..stream import Stream
# from ..transport import Transport
# from ..tracer import Tracer


class Options:
    """Command options corresponding to go-micro Options struct."""
    
    def __init__(self):
        # Basic command info
        self.name: Optional[str] = None
        self.description: Optional[str] = None
        self.version: Optional[str] = None
        
        # Context for command execution
        self.context: Any = None
        
        # Core components (single instances)
        self.auth: Any = None
        self.selector: Any = None
        self.registry: Any = None
        self.broker: Any = None
        self.transport: Any = None
        self.cache: Any = None
        self.config: Any = None
        self.client: Any = None
        self.server: Any = None
        self.store: Any = None
        self.stream: Any = None
        self.tracer: Any = None
        self.debug_profile: Any = None
        
        # Component factory maps
        self.brokers: Dict[str, Callable] = {}
        self.clients: Dict[str, Callable] = {}
        self.registries: Dict[str, Callable] = {}
        self.selectors: Dict[str, Callable] = {}
        self.servers: Dict[str, Callable] = {}
        self.transports: Dict[str, Callable] = {}
        self.stores: Dict[str, Callable] = {}
        self.tracers: Dict[str, Callable] = {}
        self.auths: Dict[str, Callable] = {}
        self.configs: Dict[str, Callable] = {}
        self.caches: Dict[str, Callable] = {}
        self.streams: Dict[str, Callable] = {}
        self.profiles: Dict[str, Callable] = {}
        self.genai: Dict[str, Callable] = {}


# Option functions corresponding to go-micro option functions
def Name(name: str) -> Callable[[Options], None]:
    """Set command name."""
    def _option(opts: Options):
        opts.name = name
    return _option


def Description(description: str) -> Callable[[Options], None]:
    """Set command description."""
    def _option(opts: Options):
        opts.description = description
    return _option


def Version(version: str) -> Callable[[Options], None]:
    """Set command version."""
    def _option(opts: Options):
        opts.version = version
    return _option


def Broker(broker: Any) -> Callable[[Options], None]:
    """Set broker instance."""
    def _option(opts: Options):
        opts.broker = broker
    return _option


def Cache(cache: Any) -> Callable[[Options], None]:
    """Set cache instance."""
    def _option(opts: Options):
        opts.cache = cache
    return _option


def Config(config: Any) -> Callable[[Options], None]:
    """Set config instance."""
    def _option(opts: Options):
        opts.config = config
    return _option


def Selector(selector: Any) -> Callable[[Options], None]:
    """Set selector instance."""
    def _option(opts: Options):
        opts.selector = selector
    return _option


def Registry(registry: Any) -> Callable[[Options], None]:
    """Set registry instance."""
    def _option(opts: Options):
        opts.registry = registry
    return _option


def Transport(transport: Any) -> Callable[[Options], None]:
    """Set transport instance."""
    def _option(opts: Options):
        opts.transport = transport
    return _option


def Client(client: Any) -> Callable[[Options], None]:
    """Set client instance."""
    def _option(opts: Options):
        opts.client = client
    return _option


def Server(server: Any) -> Callable[[Options], None]:
    """Set server instance."""
    def _option(opts: Options):
        opts.server = server
    return _option


def Store(store: Any) -> Callable[[Options], None]:
    """Set store instance."""
    def _option(opts: Options):
        opts.store = store
    return _option


def Stream(stream: Any) -> Callable[[Options], None]:
    """Set stream instance."""
    def _option(opts: Options):
        opts.stream = stream
    return _option


def Tracer(tracer: Any) -> Callable[[Options], None]:
    """Set tracer instance."""
    def _option(opts: Options):
        opts.tracer = tracer
    return _option


def Auth(auth: Any) -> Callable[[Options], None]:
    """Set auth instance."""
    def _option(opts: Options):
        opts.auth = auth
    return _option


def Profile(profile: Any) -> Callable[[Options], None]:
    """Set debug profile instance."""
    def _option(opts: Options):
        opts.debug_profile = profile
    return _option


# Factory registration functions corresponding to go-micro NewXxx functions
def NewBroker(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new broker factory."""
    def _option(opts: Options):
        opts.brokers[name] = factory
    return _option


def NewStream(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new stream factory."""
    def _option(opts: Options):
        opts.streams[name] = factory
    return _option


def NewCache(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new cache factory."""
    def _option(opts: Options):
        opts.caches[name] = factory
    return _option


def NewClient(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new client factory."""
    def _option(opts: Options):
        opts.clients[name] = factory
    return _option


def NewRegistry(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new registry factory."""
    def _option(opts: Options):
        opts.registries[name] = factory
    return _option


def NewSelector(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new selector factory."""
    def _option(opts: Options):
        opts.selectors[name] = factory
    return _option


def NewServer(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new server factory."""
    def _option(opts: Options):
        opts.servers[name] = factory
    return _option


def NewTransport(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new transport factory."""
    def _option(opts: Options):
        opts.transports[name] = factory
    return _option


def NewTracer(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new tracer factory."""
    def _option(opts: Options):
        opts.tracers[name] = factory
    return _option


def NewAuth(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new auth factory."""
    def _option(opts: Options):
        opts.auths[name] = factory
    return _option


def NewConfig(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new config factory."""
    def _option(opts: Options):
        opts.configs[name] = factory
    return _option


def NewProfile(name: str, factory: Callable) -> Callable[[Options], None]:
    """Register a new profile factory."""
    def _option(opts: Options):
        opts.profiles[name] = factory
    return _option


# Legacy CLI implementation for backward compatibility
class PyMicroCLI:
    """Main command line interface for py-micro."""
    
    def __init__(self):
        self.commands = {}
        self.parser = None
        self._register_default_commands()
    
    def _register_default_commands(self):
        """Register default commands."""
        # Import legacy command classes
        from .cmd import (
            ServiceCommand,
            ConfigCommand,
            RegistryCommand,
            BrokerCommand,
            ClientCommand,
        )
        
        self.commands["service"] = ServiceCommand()
        self.commands["config"] = ConfigCommand()
        self.commands["registry"] = RegistryCommand()
        self.commands["broker"] = BrokerCommand()
        self.commands["client"] = ClientCommand()
    
    def create_parser(self) -> argparse.ArgumentParser:
        """Create the main argument parser."""
        parser = argparse.ArgumentParser(
            prog="py-micro",
            description="A microservices framework for Python"
        )
        
        # Global options
        parser.add_argument("--version", action="version", version="1.0.0")
        parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
        parser.add_argument("--config", help="Configuration file")
        parser.add_argument("--registry", default="memory", help="Registry type")
        parser.add_argument("--broker", default="memory", help="Broker type")
        parser.add_argument("--transport", default="grpc", help="Transport type")
        parser.add_argument("--tracer", help="Tracer type")
        
        # Subcommands
        subparsers = parser.add_subparsers(dest="command", help="Available commands")
        
        for name, command in self.commands.items():
            cmd_parser = subparsers.add_parser(name, help=command.description)
            command.add_arguments(cmd_parser)
        
        return parser
    
    async def run(self, args: List[str] = None) -> int:
        """Run the command line application."""
        if self.parser is None:
            self.parser = self.create_parser()
        
        parsed_args = self.parser.parse_args(args)
        
        # Setup logging
        if parsed_args.verbose:
            logger = get_logger()
            logger.setLevel("DEBUG")
        
        # Load configuration
        if hasattr(parsed_args, 'config') and parsed_args.config:
            config = get_config()
            config.load(parsed_args.config)
        
        # Execute command
        if parsed_args.command:
            command = self.commands.get(parsed_args.command)
            if command:
                return await command.execute(parsed_args)
            else:
                print(f"Unknown command: {parsed_args.command}")
                return 1
        else:
            self.parser.print_help()
            return 0
    
    def add_command(self, name: str, command):
        """Add a custom command."""
        self.commands[name] = command
        # Reset parser to force recreation with new command
        self.parser = None
    
    def remove_command(self, name: str):
        """Remove a command."""
        if name in self.commands:
            del self.commands[name]
            # Reset parser to force recreation without removed command
            self.parser = None


def main(args: List[str] = None) -> int:
    """Main entry point for the CLI."""
    cli = PyMicroCLI()
    
    try:
        return asyncio.run(cli.run(args))
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        return 130
    except Exception as e:
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())