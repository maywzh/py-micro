#!/usr/bin/env python3
"""
Test script for Cache Registry implementation.

This script tests the Cache Registry functionality including:
- Service caching with TTL
- Cache invalidation
- Registry passthrough operations
- Error handling
"""

import asyncio
import time
from typing import List

from py_micro.registry.memory import MemoryRegistry
from py_micro.registry.registry import Service, Node
from py_micro.registry.cache import new_cache, with_ttl
from py_micro.logger import info, error


def create_test_service(name: str, version: str = "1.0.0") -> Service:
    """Create a test service."""
    node = Node(
        id=f"{name}-node-1",
        address="127.0.0.1:8080",
        metadata={"version": version}
    )
    
    return Service(
        name=name,
        version=version,
        nodes=[node],
        metadata={"type": "test"}
    )


async def test_cache_basic_operations():
    """Test basic cache operations."""
    info("Testing cache basic operations...")
    
    # Create memory registry and cache
    memory_registry = MemoryRegistry()
    await memory_registry.init()
    
    cache_registry = new_cache(memory_registry, with_ttl(2.0))  # 2 second TTL
    
    # Create test service
    test_service = create_test_service("test-service")
    
    # Register service
    err = await cache_registry.register(test_service)
    if err:
        raise Exception(f"Failed to register service: {err}")
    info("✓ Service registered successfully")
    
    # Get service (should be cached)
    services, err = await cache_registry.get_service("test-service")
    if err:
        raise Exception(f"Failed to get service: {err}")
    if not services or len(services) != 1:
        raise Exception("Expected 1 service, got {}".format(len(services) if services else 0))
    info("✓ Service retrieved from cache")
    
    # Wait for cache to expire
    info("Waiting for cache TTL to expire...")
    time.sleep(3)
    
    # Get service again (should fetch from registry)
    services, err = await cache_registry.get_service("test-service")
    if err:
        raise Exception(f"Failed to get service after TTL: {err}")
    if not services or len(services) != 1:
        raise Exception("Expected 1 service after TTL, got {}".format(len(services) if services else 0))
    info("✓ Service retrieved after cache expiry")
    
    # Deregister service
    err = await cache_registry.deregister(test_service)
    if err:
        raise Exception(f"Failed to deregister service: {err}")
    info("✓ Service deregistered successfully")
    
    # Stop cache
    cache_registry.stop()
    info("✓ Cache stopped successfully")


async def test_cache_list_services():
    """Test cache list services functionality."""
    info("Testing cache list services...")
    
    # Create memory registry and cache
    memory_registry = MemoryRegistry()
    await memory_registry.init()
    
    cache_registry = new_cache(memory_registry, with_ttl(5.0))
    
    # Register multiple services
    services_to_register = [
        create_test_service("service-1", "1.0.0"),
        create_test_service("service-2", "1.1.0"),
        create_test_service("service-3", "2.0.0")
    ]
    
    for service in services_to_register:
        err = await cache_registry.register(service)
        if err:
            raise Exception(f"Failed to register service {service.name}: {err}")
    
    info("✓ Multiple services registered")
    
    # List services
    services, err = await cache_registry.list_services()
    if err:
        raise Exception(f"Failed to list services: {err}")
    
    if len(services) != 3:
        raise Exception(f"Expected 3 services, got {len(services)}")
    
    service_names = {s.name for s in services}
    expected_names = {"service-1", "service-2", "service-3"}
    if service_names != expected_names:
        raise Exception(f"Expected services {expected_names}, got {service_names}")
    
    info("✓ All services listed correctly")
    
    # Clean up
    for service in services_to_register:
        await cache_registry.deregister(service)
    
    cache_registry.stop()
    info("✓ Cache list services test completed")


async def test_cache_error_handling():
    """Test cache error handling."""
    info("Testing cache error handling...")
    
    # Create memory registry and cache
    memory_registry = MemoryRegistry()
    await memory_registry.init()
    
    cache_registry = new_cache(memory_registry, with_ttl(1.0))
    
    # Try to get non-existent service
    services, err = await cache_registry.get_service("non-existent-service")
    if not err:
        raise Exception("Expected error for non-existent service")
    
    info("✓ Error handling for non-existent service works")
    
    # Stop cache
    cache_registry.stop()
    info("✓ Cache error handling test completed")


async def main():
    """Run all cache tests."""
    info("Starting Cache Registry tests...")
    
    try:
        await test_cache_basic_operations()
        await test_cache_list_services()
        await test_cache_error_handling()
        
        info("🎉 All Cache Registry tests passed!")
        
    except Exception as e:
        error(f"❌ Cache Registry test failed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())