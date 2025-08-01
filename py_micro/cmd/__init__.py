"""Command line interface for py-micro services.

This module provides a unified command line interface similar to go-micro's cmd package,
allowing users to manage services, configurations, registry, broker, and clients.

File mapping to go-micro/cmd:
- cmd.py ← go-micro/cmd/cmd.go (main interface implementation)
- options.py ← go-micro/cmd/options.go (options and factory functions)
"""

from .cmd import (
    Cmd,
    DefaultCmd,
    Flag,
    Options,
    DefaultOptions,
    Register,
    newCmd,
    DefaultFlags,
    # Component factories
    DefaultAuths,
    DefaultBrokers,
    DefaultCaches,
    DefaultClients,
    DefaultConfigs,
    DefaultEvents,
    DefaultGenAIs,
    DefaultProfiles,
    DefaultRegistries,
    DefaultSelectors,
    DefaultServers,
    DefaultStores,
    DefaultTracers,
    DefaultTransports,
    # Component getters
    GetAuths,
    GetBrokers,
    GetCaches,
    GetClients,
    GetConfigs,
    GetEvents,
    GetGenAIs,
    GetProfiles,
    GetRegistries,
    GetSelectors,
    GetServers,
    GetStores,
    GetTracers,
    GetTransports,
)

# TODO: Add these imports once the new cmd system is implemented
# from .cmd import (
#     # Core interfaces
#     Cmd,
#     cmd,
#     Option,
#     
#     # Default instances
#     DefaultCmd,
#     DefaultFlags,
#     
#     # Component factory maps
#     DefaultBrokers,
#     DefaultClients,
#     DefaultRegistries,
#     DefaultSelectors,
#     DefaultServers,
#     DefaultTransports,
#     DefaultStores,
#     DefaultTracers,
#     DefaultAuths,
#     DefaultDebugProfiles,
#     DefaultConfigs,
#     DefaultCaches,
#     DefaultStreams,
#     DefaultGenAI,
#     
#     # Factory functions
#     newCmd,
#     NewCmd,
#     
#     # Global functions
#     App,
#     Init,
#     Register,
#     DefaultOptions,
# )

# from .options import (
#     # Options class
#     Options,
#     
#     # Option functions
#     Name,
#     Description,
#     Version,
#     Broker,
#     Cache,
#     Config,
#     Selector,
#     Registry,
#     Transport,
#     Client,
#     Server,
#     Store,
#     Stream,
#     Tracer,
#     Auth,
#     Profile,
#     
#     # Factory registration functions
#     NewBroker,
#     NewStream,
#     NewCache,
#     NewClient,
#     NewRegistry,
#     NewSelector,
#     NewServer,
#     NewTransport,
#     NewTracer,
#     NewAuth,
#     NewConfig,
#     NewProfile,
# )

__all__ = [
    "Cmd",
    "DefaultCmd",
    "Flag",
    "Options",
    "DefaultOptions",
    "Register",
    "newCmd",
    "DefaultFlags",
    # Component factories
    "DefaultAuths",
    "DefaultBrokers",
    "DefaultCaches",
    "DefaultClients",
    "DefaultConfigs",
    "DefaultEvents",
    "DefaultGenAIs",
    "DefaultProfiles",
    "DefaultRegistries",
    "DefaultSelectors",
    "DefaultServers",
    "DefaultStores",
    "DefaultTracers",
    "DefaultTransports",
    # Component getters
    "GetAuths",
    "GetBrokers",
    "GetCaches",
    "GetClients",
    "GetConfigs",
    "GetEvents",
    "GetGenAIs",
    "GetProfiles",
    "GetRegistries",
    "GetSelectors",
    "GetServers",
    "GetStores",
    "GetTracers",
    "GetTransports",
]
