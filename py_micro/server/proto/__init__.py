"""Protocol Buffers definitions for py-micro server.

This module provides Protocol Buffers definitions that align with
go-micro/server proto definitions for 1:1 compatibility.
"""

__version__ = "1.0.0"
__author__ = "py-micro team"

# Import main proto definitions
from .server_pb2 import *

__all__ = [
    "ServerRequest",
    "ServerResponse", 
    "ServerOptions",
    "HandlerOptions",
    "SubscriberOptions"
]