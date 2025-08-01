"""Client factory for creating clients with middleware."""

from typing import List, Callable

from py_micro.client.client import Client
from py_micro.client.wrapper import ClientWrapper, WrappedClient


def create_client_with_middleware(
    client: Client,
    middleware: List[Callable[[Client], Client]]
) -> Client:
    """Create a new client with the given middleware applied."""
    if not middleware:
        return client

    # Apply middleware in reverse order so they are executed in the order they are provided
    wrapped_client = client
    for mw in reversed(middleware):
        wrapped_client = mw(wrapped_client)

    return wrapped_client