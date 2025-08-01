"""Package test provides utilities for testing"""

from typing import Dict, List, Optional
from queue import Queue, Empty


# Fallback classes if registry module is not available
from py_micro.registry import Service, Node


# Data is a set of mock registry data
DATA: Dict[str, List[Service]] = {
    "foo": [
        Service(
            name="foo",
            version="1.0.0",
            nodes=[
                Node(
                    node_id="foo-1.0.0-123",
                    address="localhost:9999"
                ),
                Node(
                    node_id="foo-1.0.0-321",
                    address="localhost:9999"
                ),
            ]
        ),
        Service(
            name="foo",
            version="1.0.1",
            nodes=[
                Node(
                    node_id="foo-1.0.1-321",
                    address="localhost:6666"
                ),
            ]
        ),
        Service(
            name="foo",
            version="1.0.3",
            nodes=[
                Node(
                    node_id="foo-1.0.3-345",
                    address="localhost:8888"
                ),
            ]
        ),
    ]
}


def empty_channel(channel: Queue) -> Optional[Exception]:
    """
    EmptyChannel will empty out an error channel by checking if an error is
    present, and if so return the error.
    
    Args:
        channel: Queue to check for errors
        
    Returns:
        Error if present, None otherwise
    """
    try:
        error = channel.get_nowait()
        return error
    except Empty:
        return None