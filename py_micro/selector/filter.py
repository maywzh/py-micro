"""Service filters for the selector."""

from typing import List

from ..registry import Service
from .selector import Filter


def filter_endpoint(name: str) -> Filter:
    """FilterEndpoint is an endpoint based Select Filter which will
    only return services with the endpoint specified.
    
    Args:
        name: Endpoint name to filter by
        
    Returns:
        Filter function that filters services by endpoint
    """
    def _filter(services: List[Service]) -> List[Service]:
        filtered = []
        for service in services:
            if service.endpoints:
                for endpoint in service.endpoints:
                    if endpoint.name == name:
                        filtered.append(service)
                        break
        return filtered
    
    return _filter


def filter_label(key: str, val: str) -> Filter:
    """FilterLabel is a label based Select Filter which will
    only return services with the label specified.
    
    Args:
        key: Label key to filter by
        val: Label value to filter by
        
    Returns:
        Filter function that filters services by label
    """
    def _filter(services: List[Service]) -> List[Service]:
        filtered = []
        for service in services:
            if service.metadata and service.metadata.get(key) == val:
                filtered.append(service)
        return filtered
    
    return _filter


def filter_version(version: str) -> Filter:
    """FilterVersion is a version based Select Filter which will
    only return services with the version specified.
    
    Args:
        version: Version to filter by
        
    Returns:
        Filter function that filters services by version
    """
    def _filter(services: List[Service]) -> List[Service]:
        filtered = []
        for service in services:
            if service.version == version:
                filtered.append(service)
        return filtered
    
    return _filter


# Aliases for Go-style naming
FilterEndpoint = filter_endpoint
FilterLabel = filter_label
FilterVersion = filter_version