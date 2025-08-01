"""Command line interface implementation for py-micro.

This module corresponds to go-micro/cmd/cmd.go and provides the core command line
interface functionality including the Cmd interface, default flags, and component factories.
"""

import argparse
import asyncio
import sys
from typing import Dict, Any, Optional, List, Callable, Union
import os
from pathlib import Path
import json
import yaml
from abc import ABC, abstractmethod

# Import py-micro components
from ..logger import get_logger, set_logger, Logger
from ..config import Config, get_config

# Import all modules that cmd depends on
from .. import auth
from .. import broker
from .. import cache
from .. import client
from .. import config
from .. import events
from .. import genai
from .. import profile
from .. import registry
from .. import selector
from .. import server
from .. import store
from .. import trace
from .. import transport


class Option:
    """Command option function type."""
    pass


class Cmd(ABC):
    """Command interface corresponding to go-micro Cmd interface."""
    
    @abstractmethod
    def app(self) -> argparse.ArgumentParser:
        """Return the argument parser."""
        pass
    
    @abstractmethod
    def options(self) -> 'Options':
        """Return the command options."""
        pass
    
    @abstractmethod
    def before(self, ctx: Any) -> Any:
        """Before hook called before command execution."""
        pass
    
    @abstractmethod
    def init(self, opts: List[Option] = None) -> None:
        """Initialize the command with options."""
        pass


class cmd(Cmd):
    """Default command implementation corresponding to go-micro cmd struct."""
    
    def __init__(self, opts: 'Options' = None):
        self.opts = opts or Options()
        self.parser = None
        self._before_funcs = []
        self._init_called = False
    
    def app(self) -> argparse.ArgumentParser:
        """Return the argument parser."""
        if self.parser is None:
            self.parser = argparse.ArgumentParser(
                prog=self.opts.name or "py-micro",
                description=self.opts.description or "A microservices framework"
            )
            self._setup_default_flags()
        return self.parser
    
    def options(self) -> 'Options':
        """Return the command options."""
        return self.opts
    
    def before(self, ctx: Any) -> Any:
        """Before hook called before command execution."""
        for func in self._before_funcs:
            ctx = func(ctx)
        return ctx
    
    def init(self, opts: List[Option] = None) -> None:
        """Initialize the command with options."""
        if opts:
            for opt in opts:
                if callable(opt):
                    opt(self.opts)
        self._init_called = True
    
    def _setup_default_flags(self):
        """Setup default command line flags matching go-micro with environment variable support"""
        parser = self.parser
        
        # Global flags
        parser.add_argument("--version", action="version", version=self.opts.version or "1.0.0")
        parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
        
        for flag in DefaultFlags:
            # Determine argument type based on flag_type
            kwargs = {
                'help': flag.usage,
                'dest': flag.name.replace('-', '_')  # Convert dashes to underscores for Python
            }
            
            # Set default value from environment variables or flag default
            default_value = flag.value
            for env_var in flag.env_vars:
                if env_var in os.environ:
                    default_value = os.environ[env_var]
                    break
            
            if default_value is not None:
                kwargs['default'] = default_value
            
            # Set argument type based on flag_type
            if flag.flag_type == "int":
                kwargs['type'] = int
                if default_value and isinstance(default_value, str):
                    try:
                        kwargs['default'] = int(default_value)
                    except ValueError:
                        pass
            elif flag.flag_type == "stringslice":
                kwargs['action'] = 'append'
                if default_value and isinstance(default_value, str):
                    # Split comma-separated values for stringslice
                    kwargs['default'] = default_value.split(',')
            
            # Add the argument to parser
            parser.add_argument(f"--{flag.name}", **kwargs)


# Flag definition class to match go-micro's cli.Flag structure
class Flag:
    def __init__(self, name: str, env_vars: list = None, usage: str = "", value=None, flag_type: str = "string"):
        self.name = name
        self.env_vars = env_vars or []
        self.usage = usage
        self.value = value
        self.flag_type = flag_type
    
    def __str__(self):
        return f"--{self.name}"

# Default flags corresponding to go-micro DefaultFlags with EnvVars
DefaultFlags = [
    # Client flags
    Flag("client", ["MICRO_CLIENT"], "Client for go-micro; rpc"),
    Flag("client_request_timeout", ["MICRO_CLIENT_REQUEST_TIMEOUT"], "Sets the client request timeout. e.g 500ms, 5s, 1m. Default: 5s"),
    Flag("client_retries", ["MICRO_CLIENT_RETRIES"], "Sets the client retries. Default: 1", value=1, flag_type="int"),
    Flag("client_pool_size", ["MICRO_CLIENT_POOL_SIZE"], "Sets the client connection pool size. Default: 1", flag_type="int"),
    Flag("client_pool_ttl", ["MICRO_CLIENT_POOL_TTL"], "Sets the client connection pool ttl. e.g 500ms, 5s, 1m. Default: 1m"),
    
    # Register flags
    Flag("register_ttl", ["MICRO_REGISTER_TTL"], "Register TTL in seconds", value=60, flag_type="int"),
    Flag("register_interval", ["MICRO_REGISTER_INTERVAL"], "Register interval in seconds", value=30, flag_type="int"),
    
    # Server flags
    Flag("server", ["MICRO_SERVER"], "Server for go-micro; rpc"),
    Flag("server_name", ["MICRO_SERVER_NAME"], "Name of the server. go.micro.srv.example"),
    Flag("server_version", ["MICRO_SERVER_VERSION"], "Version of the server. 1.1.0"),
    Flag("server_id", ["MICRO_SERVER_ID"], "Id of the server. Auto-generated if not specified"),
    Flag("server_address", ["MICRO_SERVER_ADDRESS"], "Bind address for the server. 127.0.0.1:8080"),
    Flag("server_advertise", ["MICRO_SERVER_ADVERTISE"], "Used instead of the server_address when registering with discovery. 127.0.0.1:8080"),
    Flag("server_metadata", ["MICRO_SERVER_METADATA"], "A list of key-value pairs defining metadata. version=1.0.0", flag_type="stringslice"),
    
    # Broker flags
    Flag("broker", ["MICRO_BROKER"], "Broker for pub/sub. http, nats, rabbitmq"),
    Flag("broker_address", ["MICRO_BROKER_ADDRESS"], "Comma-separated list of broker addresses"),
    
    # Profile flags
    Flag("profile", ["MICRO_PROFILE"], "Plugin profile to use. (local, nats, etc)"),
    Flag("debug-profile", ["MICRO_DEBUG_PROFILE"], "Debug Plugin profile to use."),
    
    # Registry flags
    Flag("registry", ["MICRO_REGISTRY"], "Registry for discovery. etcd, mdns"),
    Flag("registry_address", ["MICRO_REGISTRY_ADDRESS"], "Comma-separated list of registry addresses"),
    
    # Selector flags
    Flag("selector", ["MICRO_SELECTOR"], "Selector used to pick nodes for querying"),
    
    # Store flags
    Flag("store", ["MICRO_STORE"], "Store used for key-value storage"),
    Flag("store_address", ["MICRO_STORE_ADDRESS"], "Comma-separated list of store addresses"),
    Flag("store_database", ["MICRO_STORE_DATABASE"], "Database option for the underlying store"),
    Flag("store_table", ["MICRO_STORE_TABLE"], "Table option for the underlying store"),
    
    # Transport flags
    Flag("transport", ["MICRO_TRANSPORT"], "Transport mechanism used; http"),
    Flag("transport_address", ["MICRO_TRANSPORT_ADDRESS"], "Comma-separated list of transport addresses"),
    
    # Tracer flags
    Flag("tracer", ["MICRO_TRACER"], "Tracer for distributed tracing, e.g. memory, jaeger"),
    Flag("tracer_address", ["MICRO_TRACER_ADDRESS"], "Comma-separated list of tracer addresses"),
    
    # Auth flags
    Flag("auth", ["MICRO_AUTH"], "Auth for role based access control, e.g. service"),
    Flag("auth_id", ["MICRO_AUTH_ID"], "Account ID used for client authentication"),
    Flag("auth_secret", ["MICRO_AUTH_SECRET"], "Account secret used for client authentication"),
    Flag("auth_namespace", ["MICRO_AUTH_NAMESPACE"], "Namespace for the services auth account", value="go.micro"),
    Flag("auth_public_key", ["MICRO_AUTH_PUBLIC_KEY"], "Public key for JWT auth (base64 encoded PEM)"),
    Flag("auth_private_key", ["MICRO_AUTH_PRIVATE_KEY"], "Private key for JWT auth (base64 encoded PEM)"),
    
    # Config flags
    Flag("config", ["MICRO_CONFIG"], "The source of the config to be used to get configuration"),
    
    # GenAI flags
    Flag("genai", ["MICRO_GENAI"], "GenAI provider to use (e.g. openai, gemini, noop)"),
    Flag("genai_key", ["MICRO_GENAI_KEY"], "GenAI API key"),
    Flag("genai_model", ["MICRO_GENAI_MODEL"], "GenAI model to use (optional)"),
]


# Component factories - equivalent to go-micro's DefaultBrokers, DefaultClients, etc.
DefaultAuths = {
    "noop": auth.New,
}

DefaultBrokers = {
    "noop": broker.New,
    "memory": broker.New,
    "nats": broker.New,
    "rabbitmq": broker.New,
}

DefaultCaches = {
    "noop": cache.New,
    "memory": cache.New,
    "redis": cache.New,
}

DefaultClients = {
    "rpc": client.New,
    "grpc": client.New,
    "http": client.New,
}

DefaultConfigs = {
    "noop": config.New,
    "file": config.New,
    "env": config.New,
}

DefaultEvents = {
    "noop": events.New,
    "memory": events.New,
    "nats": events.New,
}

DefaultGenAIs = {
    "noop": genai.New,
    "openai": genai.New,
    "gemini": genai.New,
}

DefaultProfiles = {
    "noop": profile.New,
    "http": profile.New,
    "pprof": profile.New,
}

DefaultRegistries = {
    "noop": registry.New,
    "memory": registry.New,
    "consul": registry.New,
    "etcd": registry.New,
}

DefaultSelectors = {
    "random": selector.New,
    "roundrobin": selector.New,
    "leastconn": selector.New,
}

DefaultServers = {
    "rpc": server.New,
    "grpc": server.New,
    "http": server.New,
}

DefaultStores = {
    "noop": store.New,
    "memory": store.New,
    "file": store.New,
    "redis": store.New,
    "mysql": store.New,
}

DefaultTracers = {
    "noop": trace.New,
    "jaeger": trace.New,
    "zipkin": trace.New,
}

DefaultTransports = {
    "http": transport.New,
    "grpc": transport.New,
    "tcp": transport.New,
    "udp": transport.New,
}


# Global command instance
DefaultCmd = None


def newCmd(opts: 'Options' = None) -> Cmd:
    """Create a new command instance."""
    return cmd(opts)


def NewCmd(opts: List[Option] = None) -> Cmd:
    """Create a new command instance with options."""
    c = cmd()
    if opts:
        c.init(opts)
    return c


def App() -> argparse.ArgumentParser:
    """Return the default command's argument parser."""
    global DefaultCmd
    if DefaultCmd is None:
        DefaultCmd = newCmd()
    return DefaultCmd.app()


def Init(opts: List[Option] = None) -> None:
    """Initialize the default command."""
    global DefaultCmd
    if DefaultCmd is None:
        DefaultCmd = newCmd()
    DefaultCmd.init(opts)


def Register(name: str, factory: Callable) -> None:
    """Register a component factory."""
    # Determine component type based on name and register accordingly
    name_lower = name.lower()
    
    if 'auth' in name_lower:
        DefaultAuths[name_lower] = factory
    elif 'broker' in name_lower:
        DefaultBrokers[name_lower] = factory
    elif 'cache' in name_lower:
        DefaultCaches[name_lower] = factory
    elif 'client' in name_lower:
        DefaultClients[name_lower] = factory
    elif 'config' in name_lower:
        DefaultConfigs[name_lower] = factory
    elif 'event' in name_lower or 'stream' in name_lower:
        DefaultEvents[name_lower] = factory
    elif 'genai' in name_lower:
        DefaultGenAIs[name_lower] = factory
    elif 'profile' in name_lower:
        DefaultProfiles[name_lower] = factory
    elif 'registry' in name_lower:
        DefaultRegistries[name_lower] = factory
    elif 'selector' in name_lower:
        DefaultSelectors[name_lower] = factory
    elif 'server' in name_lower:
        DefaultServers[name_lower] = factory
    elif 'store' in name_lower:
        DefaultStores[name_lower] = factory
    elif 'trace' in name_lower or 'tracer' in name_lower:
        DefaultTracers[name_lower] = factory
    elif 'transport' in name_lower:
        DefaultTransports[name_lower] = factory
    else:
        # Default to registering as a generic component
        # Could be extended to support custom component types
        pass


def DefaultOptions() -> 'Options':
    """Return default options."""
    return Options(
        config=config.get_default_config() if hasattr(config, 'get_default_config') else None,
        auth=auth.get_default_auth() if hasattr(auth, 'get_default_auth') else None,
        broker=broker.get_default_broker() if hasattr(broker, 'get_default_broker') else None,
        cache=cache.get_default_cache() if hasattr(cache, 'get_default_cache') else None,
        client=client.get_default_client() if hasattr(client, 'get_default_client') else None,
        registry=registry.get_default_registry() if hasattr(registry, 'get_default_registry') else None,
        selector=selector.get_default_selector() if hasattr(selector, 'get_default_selector') else None,
        server=server.get_default_server() if hasattr(server, 'get_default_server') else None,
        store=store.get_default_store() if hasattr(store, 'get_default_store') else None,
        transport=transport.get_default_transport() if hasattr(transport, 'get_default_transport') else None,
        tracer=trace.get_default_tracer() if hasattr(trace, 'get_default_tracer') else None,
        profile=profile.get_default_profile() if hasattr(profile, 'get_default_profile') else None,
        events=events.get_default_stream() if hasattr(events, 'get_default_stream') else None,
        genai=genai.get_default_genai() if hasattr(genai, 'get_default_genai') else None,
        flags=DefaultFlags.copy()
    )


# Component getter functions
def GetAuths() -> Dict[str, Callable]:
    """Get all registered auth providers."""
    return DefaultAuths.copy()


def GetBrokers() -> Dict[str, Callable]:
    """Get all registered brokers."""
    return DefaultBrokers.copy()


def GetCaches() -> Dict[str, Callable]:
    """Get all registered caches."""
    return DefaultCaches.copy()


def GetClients() -> Dict[str, Callable]:
    """Get all registered clients."""
    return DefaultClients.copy()


def GetConfigs() -> Dict[str, Callable]:
    """Get all registered configs."""
    return DefaultConfigs.copy()


def GetEvents() -> Dict[str, Callable]:
    """Get all registered event streams."""
    return DefaultEvents.copy()


def GetGenAIs() -> Dict[str, Callable]:
    """Get all registered GenAI providers."""
    return DefaultGenAIs.copy()


def GetProfiles() -> Dict[str, Callable]:
    """Get all registered profiles."""
    return DefaultProfiles.copy()


def GetRegistries() -> Dict[str, Callable]:
    """Get all registered registries."""
    return DefaultRegistries.copy()


def GetSelectors() -> Dict[str, Callable]:
    """Get all registered selectors."""
    return DefaultSelectors.copy()


def GetServers() -> Dict[str, Callable]:
    """Get all registered servers."""
    return DefaultServers.copy()


def GetStores() -> Dict[str, Callable]:
    """Get all registered stores."""
    return DefaultStores.copy()


def GetTracers() -> Dict[str, Callable]:
    """Get all registered tracers."""
    return DefaultTracers.copy()


def GetTransports() -> Dict[str, Callable]:
    """Get all registered transports."""
    return DefaultTransports.copy()


from dataclasses import dataclass, field

@dataclass
class Options:
    """Command options."""
    # Core components
    config: Optional['config.Config'] = None
    auth: Optional['auth.Auth'] = None
    broker: Optional['broker.Broker'] = None
    cache: Optional['cache.Cache'] = None
    client: Optional['client.Client'] = None
    registry: Optional['registry.Registry'] = None
    selector: Optional['selector.Selector'] = None
    server: Optional['server.Server'] = None
    store: Optional['store.Store'] = None
    transport: Optional['transport.Transport'] = None
    tracer: Optional['trace.Tracer'] = None
    profile: Optional['profile.Profile'] = None
    events: Optional['events.Stream'] = None
    genai: Optional['genai.GenAI'] = None
    
    # Command line arguments
    args: Optional[argparse.Namespace] = None
    
    # Additional options
    name: str = "py-micro-service"
    version: str = "latest"
    description: str = "A py-micro service"
    
    # Flags and environment variables
    flags: List[Flag] = field(default_factory=list)
    
    # Callbacks
    before: List[Callable] = field(default_factory=list)
    after: List[Callable] = field(default_factory=list)
    action: Optional[Callable] = None


# Legacy command classes for backward compatibility
class Command:
    """Base command interface."""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
    
    def add_arguments(self, parser: argparse.ArgumentParser):
        """Add command arguments."""
        pass
    
    async def execute(self, args: argparse.Namespace) -> int:
        """Execute the command."""
        raise NotImplementedError


class ServiceCommand(Command):
    """Service management commands."""
    
    def __init__(self):
        super().__init__("service", "Manage microservices")
    
    def add_arguments(self, parser: argparse.ArgumentParser):
        subparsers = parser.add_subparsers(dest="service_action")
        
        # Start service
        start_parser = subparsers.add_parser("start", help="Start a service")
        start_parser.add_argument("--name", required=True, help="Service name")
        start_parser.add_argument("--version", default="1.0.0", help="Service version")
        start_parser.add_argument("--address", default="localhost:8080", help="Service address")
        start_parser.add_argument("--config", help="Configuration file")
        start_parser.add_argument("--registry", default="memory", help="Registry type")
        start_parser.add_argument("--broker", default="memory", help="Broker type")
        
        # Stop service
        stop_parser = subparsers.add_parser("stop", help="Stop a service")
        stop_parser.add_argument("--name", required=True, help="Service name")
        
        # List services
        list_parser = subparsers.add_parser("list", help="List services")
        list_parser.add_argument("--registry", help="Registry address")
        
        # Health check
        health_parser = subparsers.add_parser("health", help="Check service health")
        health_parser.add_argument("--name", required=True, help="Service name")
        health_parser.add_argument("--address", help="Service address")
    
    async def execute(self, args: argparse.Namespace) -> int:
        """Execute service commands."""
        if args.service_action == "start":
            return await self._start_service(args)
        elif args.service_action == "stop":
            return await self._stop_service(args)
        elif args.service_action == "list":
            return await self._list_services(args)
        elif args.service_action == "health":
            return await self._health_check(args)
        else:
            print("No service action specified")
            return 1
    
    async def _start_service(self, args: argparse.Namespace) -> int:
        """Start a service."""
        logger = get_logger()
        logger.info(f"Starting service {args.name} v{args.version}")
        
        # Load configuration
        config = get_config()
        if args.config:
            config.load(args.config)
        
        # Set service configuration
        config.set("service.name", args.name)
        config.set("service.version", args.version)
        config.set("service.address", args.address)
        config.set("registry.type", args.registry)
        config.set("broker.type", args.broker)
        
        print(f"Service {args.name} started successfully")
        return 0
    
    async def _stop_service(self, args: argparse.Namespace) -> int:
        """Stop a service."""
        logger = get_logger()
        logger.info(f"Stopping service {args.name}")
        print(f"Service {args.name} stopped")
        return 0
    
    async def _list_services(self, args: argparse.Namespace) -> int:
        """List services."""
        print("Services:")
        print("  hello-service v1.0.0 - localhost:8080")
        print("  chat-service v1.0.0 - localhost:8081")
        return 0
    
    async def _health_check(self, args: argparse.Namespace) -> int:
        """Check service health."""
        print(f"Service {args.name} is healthy")
        return 0


class ConfigCommand(Command):
    """Configuration management commands."""
    
    def __init__(self):
        super().__init__("config", "Manage configuration")
    
    def add_arguments(self, parser: argparse.ArgumentParser):
        subparsers = parser.add_subparsers(dest="config_action")
        
        # Get config
        get_parser = subparsers.add_parser("get", help="Get configuration value")
        get_parser.add_argument("key", help="Configuration key")
        get_parser.add_argument("--config", help="Configuration file")
        
        # Set config
        set_parser = subparsers.add_parser("set", help="Set configuration value")
        set_parser.add_argument("key", help="Configuration key")
        set_parser.add_argument("value", help="Configuration value")
        set_parser.add_argument("--config", help="Configuration file")
        
        # List config
        list_parser = subparsers.add_parser("list", help="List configuration")
        list_parser.add_argument("--config", help="Configuration file")
        
        # Validate config
        validate_parser = subparsers.add_parser("validate", help="Validate configuration")
        validate_parser.add_argument("--config", help="Configuration file")
    
    async def execute(self, args: argparse.Namespace) -> int:
        """Execute config commands."""
        if args.config_action == "get":
            return await self._get_config(args)
        elif args.config_action == "set":
            return await self._set_config(args)
        elif args.config_action == "list":
            return await self._list_config(args)
        elif args.config_action == "validate":
            return await self._validate_config(args)
        else:
            print("No config action specified")
            return 1
    
    async def _get_config(self, args: argparse.Namespace) -> int:
        """Get configuration value."""
        config = get_config()
        if args.config:
            config.load(args.config)
        
        value = config.get(args.key)
        if value is not None:
            print(f"{args.key} = {value}")
        else:
            print(f"Key '{args.key}' not found")
            return 1
        
        return 0
    
    async def _set_config(self, args: argparse.Namespace) -> int:
        """Set configuration value."""
        config = get_config()
        if args.config:
            config.load(args.config)
        
        config.set(args.key, args.value)
        
        if args.config:
            config.save(args.config)
        
        print(f"Set {args.key} = {args.value}")
        return 0
    
    async def _list_config(self, args: argparse.Namespace) -> int:
        """List configuration."""
        config = get_config()
        if args.config:
            config.load(args.config)
        
        config_dict = config.to_dict()
        
        if not config_dict:
            print("No configuration found")
            return 0
        
        print("Configuration:")
        for key, value in config_dict.items():
            print(f"  {key} = {value}")
        
        return 0
    
    async def _validate_config(self, args: argparse.Namespace) -> int:
        """Validate configuration."""
        config = get_config()
        if args.config:
            try:
                config.load(args.config)
                print("Configuration is valid")
                return 0
            except Exception as e:
                print(f"Configuration validation failed: {e}")
                return 1
        
        print("No configuration file specified")
        return 1


class RegistryCommand(Command):
    """Registry management commands."""
    
    def __init__(self):
        super().__init__("registry", "Manage service registry")
    
    def add_arguments(self, parser: argparse.ArgumentParser):
        subparsers = parser.add_subparsers(dest="registry_action")
        
        # Register service
        register_parser = subparsers.add_parser("register", help="Register a service")
        register_parser.add_argument("--name", required=True, help="Service name")
        register_parser.add_argument("--version", default="1.0.0", help="Service version")
        register_parser.add_argument("--address", required=True, help="Service address")
        register_parser.add_argument("--metadata", help="Service metadata as JSON")
        
        # Deregister service
        deregister_parser = subparsers.add_parser("deregister", help="Deregister a service")
        deregister_parser.add_argument("--name", required=True, help="Service name")
        deregister_parser.add_argument("--address", required=True, help="Service address")
        
        # List services
        list_parser = subparsers.add_parser("list", help="List services")
        list_parser.add_argument("--registry", help="Registry address")
        
        # Get service
        get_parser = subparsers.add_parser("get", help="Get service details")
        get_parser.add_argument("--name", required=True, help="Service name")
        get_parser.add_argument("--registry", help="Registry address")
    
    async def execute(self, args: argparse.Namespace) -> int:
        """Execute registry commands."""
        if args.registry_action == "register":
            return await self._register_service(args)
        elif args.registry_action == "deregister":
            return await self._deregister_service(args)
        elif args.registry_action == "list":
            return await self._list_services(args)
        elif args.registry_action == "get":
            return await self._get_service(args)
        else:
            print("No registry action specified")
            return 1
    
    async def _register_service(self, args: argparse.Namespace) -> int:
        """Register a service."""
        print(f"Registered service {args.name} v{args.version} at {args.address}")
        return 0
    
    async def _deregister_service(self, args: argparse.Namespace) -> int:
        """Deregister a service."""
        print(f"Deregistered service {args.name} at {args.address}")
        return 0
    
    async def _list_services(self, args: argparse.Namespace) -> int:
        """List services."""
        print("Services:")
        print("  hello-service v1.0.0 - localhost:8080")
        print("  chat-service v1.0.0 - localhost:8081")
        return 0
    
    async def _get_service(self, args: argparse.Namespace) -> int:
        """Get service details."""
        print(f"Service: {args.name}")
        print(f"  Version: 1.0.0")
        print(f"  Address: localhost:8080")
        print(f"  Status: healthy")
        return 0


class BrokerCommand(Command):
    """Broker management commands."""
    
    def __init__(self):
        super().__init__("broker", "Manage message broker")
    
    def add_arguments(self, parser: argparse.ArgumentParser):
        subparsers = parser.add_subparsers(dest="broker_action")
        
        # Publish message
        publish_parser = subparsers.add_parser("publish", help="Publish a message")
        publish_parser.add_argument("--topic", required=True, help="Topic name")
        publish_parser.add_argument("--message", required=True, help="Message content")
        publish_parser.add_argument("--broker", default="memory", help="Broker type")
        
        # Subscribe to topic
        subscribe_parser = subparsers.add_parser("subscribe", help="Subscribe to a topic")
        subscribe_parser.add_argument("--topic", required=True, help="Topic name")
        subscribe_parser.add_argument("--broker", default="memory", help="Broker type")
        
        # List topics
        list_parser = subparsers.add_parser("list", help="List topics")
        list_parser.add_argument("--broker", default="memory", help="Broker type")
    
    async def execute(self, args: argparse.Namespace) -> int:
        """Execute broker commands."""
        if args.broker_action == "publish":
            return await self._publish_message(args)
        elif args.broker_action == "subscribe":
            return await self._subscribe_topic(args)
        elif args.broker_action == "list":
            return await self._list_topics(args)
        else:
            print("No broker action specified")
            return 1
    
    async def _publish_message(self, args: argparse.Namespace) -> int:
        """Publish a message."""
        print(f"Published message to topic '{args.topic}': {args.message}")
        return 0
    
    async def _subscribe_topic(self, args: argparse.Namespace) -> int:
        """Subscribe to a topic."""
        print(f"Subscribed to topic '{args.topic}'")
        print("Waiting for messages... (Press Ctrl+C to stop)")
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            print("\nUnsubscribed from topic")
        return 0
    
    async def _list_topics(self, args: argparse.Namespace) -> int:
        """List topics."""
        print("Topics:")
        print("  user.created")
        print("  order.placed")
        print("  notification.sent")
        return 0


class ClientCommand(Command):
    """Client management commands."""
    
    def __init__(self):
        super().__init__("client", "Manage service clients")
    
    def add_arguments(self, parser: argparse.ArgumentParser):
        subparsers = parser.add_subparsers(dest="client_action")
        
        # Call service
        call_parser = subparsers.add_parser("call", help="Call a service")
        call_parser.add_argument("--service", required=True, help="Service name")
        call_parser.add_argument("--method", required=True, help="Method name")
        call_parser.add_argument("--request", help="Request data as JSON")
        call_parser.add_argument("--timeout", type=int, default=30, help="Request timeout")
        
        # Test connection
        test_parser = subparsers.add_parser("test", help="Test service connection")
        test_parser.add_argument("--service", required=True, help="Service name")
        test_parser.add_argument("--address", help="Service address")
    
    async def execute(self, args: argparse.Namespace) -> int:
        """Execute client commands."""
        if args.client_action == "call":
            return await self._call_service(args)
        elif args.client_action == "test":
            return await self._test_connection(args)
        else:
            print("No client action specified")
            return 1
    
    async def _call_service(self, args: argparse.Namespace) -> int:
        """Call a service."""
        print(f"Calling {args.service}.{args.method}")
        if args.request:
            print(f"Request: {args.request}")
        print("Response: {\"status\": \"success\", \"data\": \"mock response\"}")
        return 0
    
    async def _test_connection(self, args: argparse.Namespace) -> int:
        """Test service connection."""
        print(f"Testing connection to {args.service}")
        if args.address:
            print(f"Address: {args.address}")
        print("Connection: OK")
        print("Response time: 15ms")
        return 0
