#!/usr/bin/env python3
"""Client usage examples for py-micro.

This example demonstrates how to use the py-micro client components:
- Creating different types of clients
- Using middleware
- Connection pooling
- Making requests
- Error handling
"""

import asyncio
import logging
from datetime import timedelta
from typing import Dict, Any

# Import client components
from py_micro.client import (
    # Factory functions
    create_http_client, create_websocket_client, create_client_pool,
    create_client_with_middleware, new_http_client,
    
    # Middleware
    create_logging_middleware, create_metrics_middleware, create_retry_middleware,
    create_timeout_middleware, create_auth_middleware,
    
    # Options
    Options, CallOptions, new_options, content_type, retries, request_timeout,
    with_retries, with_request_timeout,
    
    # Utilities
    create_get_request, create_post_request, build_url, is_success_response,
    get_response_json, validate_url
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def basic_http_client_example():
    """Basic HTTP client usage example."""
    print("\n=== Basic HTTP Client Example ===")
    
    # Create a simple HTTP client
    client = create_http_client(
        base_url="https://httpbin.org",
        timeout=30.0
    )
    
    try:
        # Make a GET request
        request = create_get_request("/get", params={"key": "value"})
        response = await client.send(request)
        
        if is_success_response(response):
            data = get_response_json(response)
            print(f"GET Response: {data}")
        
        # Make a POST request
        post_request = create_post_request(
            "/post",
            json_data={"message": "Hello from py-micro!"}
        )
        post_response = await client.send(post_request)
        
        if is_success_response(post_response):
            post_data = get_response_json(post_response)
            print(f"POST Response: {post_data}")
            
    except Exception as e:
        logger.error(f"Request failed: {e}")
    finally:
        await client.close()


async def client_with_middleware_example():
    """Client with middleware example."""
    print("\n=== Client with Middleware Example ===")
    
    # Create middleware
    logging_middleware = create_logging_middleware(logger=logger)
    retry_middleware = create_retry_middleware(max_retries=3)
    timeout_middleware = create_timeout_middleware(timeout=10.0)
    
    # Create client with middleware
    client = create_client_with_middleware(
        base_url="https://httpbin.org",
        middleware=[
            logging_middleware,
            retry_middleware,
            timeout_middleware
        ]
    )
    
    try:
        # This request will be logged and have retry/timeout protection
        request = create_get_request("/delay/2")  # 2 second delay
        response = await client.send(request)
        
        if is_success_response(response):
            data = get_response_json(response)
            print(f"Delayed response received: {data}")
            
    except Exception as e:
        logger.error(f"Request with middleware failed: {e}")
    finally:
        await client.close()


async def connection_pool_example():
    """Connection pool example."""
    print("\n=== Connection Pool Example ===")
    
    # Create multiple clients for the pool
    clients = [
        create_http_client(base_url="https://httpbin.org"),
        create_http_client(base_url="https://httpbin.org"),
        create_http_client(base_url="https://httpbin.org")
    ]
    
    # Create a round-robin client pool
    pool = create_client_pool(
        clients=clients,
        pool_type="round_robin"
    )
    
    try:
        # Make multiple requests using the pool
        for i in range(5):
            request = create_get_request(f"/get?request={i}")
            response = await pool.send(request)
            
            if is_success_response(response):
                data = get_response_json(response)
                print(f"Pool request {i}: {data.get('args', {})}")
                
    except Exception as e:
        logger.error(f"Pool request failed: {e}")
    finally:
        await pool.close()


async def options_example():
    """Client options example."""
    print("\n=== Client Options Example ===")
    
    # Create options using the options system
    options = new_options(
        content_type("application/json"),
        retries(5),
        request_timeout(timedelta(seconds=30))
    )
    
    print(f"Client options: content_type={options.content_type}, "
          f"retries={options.call_options.retries}, "
          f"timeout={options.call_options.request_timeout}")
    
    # Create call options
    call_opts = CallOptions()
    with_retries(3)(call_opts)
    with_request_timeout(timedelta(seconds=15))(call_opts)
    
    print(f"Call options: retries={call_opts.retries}, "
          f"timeout={call_opts.request_timeout}")


async def websocket_client_example():
    """WebSocket client example."""
    print("\n=== WebSocket Client Example ===")
    
    # Note: This is a demonstration of the API
    # You would need a real WebSocket server for this to work
    try:
        client = create_websocket_client(
            url="wss://echo.websocket.org",
            timeout=30.0
        )
        
        # Connect to WebSocket
        await client.connect()
        
        # Send a message
        await client.send_message({"type": "ping", "data": "Hello WebSocket!"})
        
        # Note: In a real implementation, you would handle incoming messages
        print("WebSocket message sent successfully")
        
    except Exception as e:
        logger.error(f"WebSocket example failed: {e}")
    finally:
        if 'client' in locals():
            await client.close()


async def error_handling_example():
    """Error handling example."""
    print("\n=== Error Handling Example ===")
    
    client = create_http_client(
        base_url="https://httpbin.org",
        timeout=5.0
    )
    
    try:
        # Test different error scenarios
        
        # 1. Invalid URL
        try:
            invalid_request = create_get_request("/status/404")
            response = await client.send(invalid_request)
            print(f"404 Response status: {response.status_code}")
        except Exception as e:
            logger.error(f"404 request error: {e}")
        
        # 2. Timeout scenario
        try:
            timeout_request = create_get_request("/delay/10")  # 10 second delay
            response = await client.send(timeout_request)
        except Exception as e:
            logger.error(f"Timeout error: {e}")
        
        # 3. Server error
        try:
            error_request = create_get_request("/status/500")
            response = await client.send(error_request)
            print(f"500 Response status: {response.status_code}")
        except Exception as e:
            logger.error(f"Server error: {e}")
            
    finally:
        await client.close()


async def utility_functions_example():
    """Utility functions example."""
    print("\n=== Utility Functions Example ===")
    
    # URL utilities
    base_url = "https://api.example.com"
    endpoint = "/users/123"
    params = {"include": "profile", "format": "json"}
    
    full_url = build_url(base_url, endpoint, params)
    print(f"Built URL: {full_url}")
    
    # Validate URL
    is_valid = validate_url(full_url)
    print(f"URL is valid: {is_valid}")
    
    # Create different types of requests
    get_req = create_get_request("/users", params={"page": 1})
    post_req = create_post_request("/users", json_data={"name": "John"})
    
    print(f"GET request: {get_req.method} {get_req.url}")
    print(f"POST request: {post_req.method} {post_req.url}")


async def main():
    """Run all examples."""
    print("Running py-micro client examples...")
    
    try:
        await basic_http_client_example()
        await client_with_middleware_example()
        await connection_pool_example()
        await options_example()
        await websocket_client_example()
        await error_handling_example()
        await utility_functions_example()
        
        print("\n=== All examples completed successfully! ===")
        
    except Exception as e:
        logger.error(f"Example execution failed: {e}")
        raise


if __name__ == "__main__":
    # Run the examples
    asyncio.run(main())