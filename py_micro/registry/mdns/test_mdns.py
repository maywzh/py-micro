#!/usr/bin/env python3
"""Test script for MDNS registry implementation."""

import asyncio
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../..'))

from py_micro.registry.mdns import MDNSRegistry, new_mdns_registry
from py_micro.registry import Service, Node, Endpoint
from py_micro.logger import get_default_logger


async def test_mdns_registry():
    """Test basic MDNS registry functionality."""
    print("Testing MDNS Registry...")
    
    # Create registry
    registry = new_mdns_registry()
    print(f"Created registry: {registry.string()}")
    
    # Create a test service
    service = Service(
        name="test-service",
        version="1.0.0",
        nodes=[
            Node(
                id="node-1",
                address="127.0.0.1:8080",
                metadata={"env": "test"}
            )
        ],
        endpoints=[
            Endpoint(
                name="TestEndpoint",
                metadata={"method": "GET"}
            )
        ]
    )
    
    try:
        # Register service
        print("Registering service...")
        registry.register(service)
        print("Service registered successfully")
        
        # Get service
        print("Getting service...")
        services, err = registry.get_service("test-service")
        if err:
            print(f"Error getting service: {err}")
        else:
            print(f"Found {len(services)} services")
            for svc in services:
                print(f"  Service: {svc.name} v{svc.version}")
                for node in svc.nodes:
                    print(f"    Node: {node.id} @ {node.address}")
        
        # List services
        print("Listing services...")
        services, err = registry.list_services()
        if err:
            print(f"Error listing services: {err}")
        else:
            print(f"Total services: {len(services)}")
            for svc in services:
                print(f"  Service: {svc.name}")
        
        # Test watcher
        print("Testing watcher...")
        watcher, err = registry.watch()
        if err:
            print(f"Error creating watcher: {err}")
        else:
            print("Watcher created successfully")
            watcher.stop()
            print("Watcher stopped")
        
        # Deregister service
        print("Deregistering service...")
        registry.deregister(service)
        print("Service deregistered successfully")
        
    except Exception as e:
        print(f"Test failed with error: {e}")
        import traceback
        traceback.print_exc()
    
    print("MDNS Registry test completed")


if __name__ == "__main__":
    asyncio.run(test_mdns_registry())