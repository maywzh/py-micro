"""Selection strategies for the selector."""

import random
import threading
from typing import List, Optional

from ..registry import Service, Node
from .selector import Next, Strategy


def random_strategy(services: List[Service]) -> Next:
    """Random is a random strategy algorithm for node selection.
    
    Args:
        services: List of services to select from
        
    Returns:
        Next function that returns a random node
    """
    nodes = []
    for service in services:
        if service.nodes:
            nodes.extend(service.nodes)
    
    if not nodes:
        def _empty_next() -> Optional[Node]:
            return None
        return _empty_next
    
    def _random_next() -> Optional[Node]:
        if not nodes:
            return None
        return random.choice(nodes)
    
    return _random_next


def round_robin_strategy(services: List[Service]) -> Next:
    """RoundRobin is a round robin strategy algorithm for node selection.
    
    Args:
        services: List of services to select from
        
    Returns:
        Next function that returns nodes in round robin fashion
    """
    nodes = []
    for service in services:
        if service.nodes:
            nodes.extend(service.nodes)
    
    if not nodes:
        def _empty_next() -> Optional[Node]:
            return None
        return _empty_next
    
    # Use a closure to maintain state
    state = {'index': 0, 'lock': threading.Lock()}
    
    def _round_robin_next() -> Optional[Node]:
        if not nodes:
            return None
        
        with state['lock']:
            node = nodes[state['index']]
            state['index'] = (state['index'] + 1) % len(nodes)
            return node
    
    return _round_robin_next


# Aliases for Go-style naming
Random = random_strategy
RoundRobin = round_robin_strategy