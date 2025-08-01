# Package nats utilities
# This file corresponds to go-micro/registry/nats/nats_util.go

from typing import List
from ..registry import Service, Node, Endpoint

def cp(current: List[Service]) -> List[Service]:
    """Copy services list with deep copy of all nested objects"""
    services = []
    
    for service in current:
        # Copy service
        new_service = Service(
            name=service.name,
            version=service.version,
            metadata=service.metadata.copy() if service.metadata else {},
            endpoints=[],
            nodes=[]
        )
        
        # Copy nodes
        for node in service.nodes:
            new_node = Node(
                id=node.id,
                address=node.address,
                metadata=node.metadata.copy() if node.metadata else {}
            )
            new_service.nodes.append(new_node)
        
        # Copy endpoints
        for endpoint in service.endpoints:
            new_endpoint = Endpoint(
                name=endpoint.name,
                request=endpoint.request,  # Value objects are immutable
                response=endpoint.response,  # Value objects are immutable
                metadata=endpoint.metadata.copy() if endpoint.metadata else {}
            )
            new_service.endpoints.append(new_endpoint)
        
        services.append(new_service)
    
    return services