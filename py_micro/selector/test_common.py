"""Common test data and utilities for selector tests."""

from typing import List
from ..registry import Service, Node, Endpoint


def create_test_service(name: str, version: str = "latest", node_count: int = 3) -> Service:
    """Create a test service with specified nodes.
    
    Args:
        name: Service name
        version: Service version
        node_count: Number of nodes to create
        
    Returns:
        Test service instance
    """
    nodes = []
    for i in range(node_count):
        node = Node(
            id=f"{name}-{i}",
            address=f"127.0.0.{i+1}",
            port=8080 + i,
            metadata={"weight": str(i + 1)}
        )
        nodes.append(node)
    
    endpoints = [
        Endpoint(
            name="TestEndpoint",
            request={"name": "string"},
            response={"message": "string"},
            metadata={}
        )
    ]
    
    return Service(
        name=name,
        version=version,
        metadata={"test": "true"},
        endpoints=endpoints,
        nodes=nodes
    )


def create_test_services() -> List[Service]:
    """Create a list of test services.
    
    Returns:
        List of test services
    """
    return [
        create_test_service("test.service.1", "v1.0.0", 3),
        create_test_service("test.service.2", "v1.1.0", 2),
        create_test_service("test.service.3", "v2.0.0", 4),
    ]


def create_test_nodes(count: int = 5) -> List[Node]:
    """Create a list of test nodes.
    
    Args:
        count: Number of nodes to create
        
    Returns:
        List of test nodes
    """
    nodes = []
    for i in range(count):
        node = Node(
            id=f"node-{i}",
            address=f"127.0.0.{i+1}",
            port=8080 + i,
            metadata={
                "weight": str(i + 1),
                "zone": f"zone-{i % 2}",
                "version": "v1.0.0" if i < 3 else "v2.0.0"
            }
        )
        nodes.append(node)
    return nodes