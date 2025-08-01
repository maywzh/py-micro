"""Py-Micro: A Python microservices framework."""

__version__ = "0.1.0"
__author__ = "Py-Micro Team"
__email__ = "team@py-micro.dev"

from .service import Service, Options as ServiceOptions
from .client import Client
from .server import Server
from .registry import Registry, Node, Service as RegistryService
from .broker import Broker, Message
from .config import Config, get_config
from .logger import Logger, get_logger, set_logger
from .transport import Transport, TransportMessage
from .codec import Codec, CodecOptions, get_codec
from .selector import Selector, SelectOptions
from .metadata import Metadata
from .auth import Auth
from .wrapper import Wrapper

__all__ = [
    # Core components
    "Service",
    "ServiceOptions",
    "Client",
    "Server",
    
    # Registry
    "Registry",
    "Node",
    "RegistryService",
    
    # Broker
    "Broker",
    "Message",
    
    # Configuration
    "Config",
    "get_config",
    
    # Logging
    "Logger",
    "get_logger",
    "set_logger",
    
    # Transport
    "Transport",
    "TransportMessage",
    
    # Codec
    "Codec",
    "CodecOptions",
    "get_codec",
    
    # Selector
    "Selector",
    "SelectOptions",
    
    # Metadata
    "Metadata",
    
    # Auth
    "Auth",
    
    # Wrapper
    "Wrapper",
]


def init():
    """Initialize py-micro."""
    from .logger import info
    info("Py-Micro initialized", version=__version__)


def version():
    """Get version."""
    return __version__
