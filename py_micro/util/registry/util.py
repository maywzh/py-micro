"""Registry utility functions for service management"""

from typing import List, Optional
from copy import deepcopy

from py_micro.registry import Service, Node, Endpoint


def _add_nodes(old: List[Node], new: List[Node]) -> List[Node]:
    """
    Add new nodes to existing nodes list, avoiding duplicates.
    
    Args:
        old: Existing nodes list
        new: New nodes to add
        
    Returns:
        Combined nodes list with duplicates removed
    """
    # Start with copies of all new nodes
    nodes = [deepcopy(node) for node in new]
    
    # Check old nodes for ones not in new list
    for old_node in old:
        exists = False
        
        # Check if old node exists in new nodes
        for new_node in nodes:
            if old_node.id == new_node.id:
                exists = True
                break
        
        # Keep old node if it doesn't exist in new list
        if not exists:
            nodes.append(deepcopy(old_node))
    
    return nodes


def _del_nodes(old: List[Node], delete: List[Node]) -> List[Node]:
    """
    Remove nodes from existing nodes list.
    
    Args:
        old: Existing nodes list
        delete: Nodes to remove
        
    Returns:
        Filtered nodes list with specified nodes removed
    """
    nodes = []
    
    for old_node in old:
        should_remove = False
        
        for del_node in delete:
            if old_node.id == del_node.id:
                should_remove = True
                break
        
        if not should_remove:
            nodes.append(old_node)
    
    return nodes


def copy_service(service: Service) -> Service:
    """
    Make a deep copy of a service.
    
    Args:
        service: Service to copy
        
    Returns:
        Deep copy of the service
    """
    # Create new service instance
    s = Service(
        name=service.name,
        version=service.version,
        metadata=deepcopy(service.metadata)
    )
    
    # Copy nodes
    s.nodes = [deepcopy(node) for node in service.nodes]
    
    # Copy endpoints
    s.endpoints = [deepcopy(endpoint) for endpoint in service.endpoints]
    
    return s


def copy(services: List[Service]) -> List[Service]:
    """
    Make a deep copy of services list.
    
    Args:
        services: List of services to copy
        
    Returns:
        Deep copy of the services list
    """
    return [copy_service(service) for service in services]


def merge(old_list: List[Service], new_list: List[Service]) -> List[Service]:
    """
    Merge two lists of services and return a new copy.
    
    Args:
        old_list: Existing services list
        new_list: New services list to merge
        
    Returns:
        Merged services list
    """
    services = []
    
    for new_service in new_list:
        seen = False
        
        for old_service in old_list:
            if old_service.version == new_service.version:
                # Create copy of old service
                sp = copy_service(old_service)
                # Merge nodes
                sp.nodes = _add_nodes(old_service.nodes, new_service.nodes)
                
                seen = True
                services.append(sp)
                break
            else:
                # Add copy of old service
                sp = copy_service(old_service)
                services.append(sp)
        
        if not seen:
            # Add new service if not seen
            services.extend(copy([new_service]))
    
    return services


def remove(old_list: List[Service], delete_list: List[Service]) -> List[Service]:
    """
    Remove services from list and return a new copy.
    
    Args:
        old_list: Existing services list
        delete_list: Services to remove
        
    Returns:
        Filtered services list with specified services removed
    """
    services = []
    
    for old_service in old_list:
        srv = copy_service(old_service)
        should_remove = False
        
        for del_service in delete_list:
            if srv.version == del_service.version:
                # Remove matching nodes
                srv.nodes = _del_nodes(srv.nodes, del_service.nodes)
                
                # If no nodes left, mark for removal
                if len(srv.nodes) == 0:
                    should_remove = True
        
        if not should_remove:
            services.append(srv)
    
    return services