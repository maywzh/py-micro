#!/usr/bin/env python3
"""Example demonstrating the use of server factory in py-micro."""

import logging
from py_micro.server.server_factory import (
    ServerFactory,
    MiddlewareFactory,
    ServerBuilder,
    create_development_server,
    create_production_server,
    create_api_server
)
from py_micro.server.server_base import Request, Response, create_json_response


def hello_handler(request: Request) -> Response:
    """Simple hello world handler."""
    return create_json_response({"message": "Hello, World!"})


def user_handler(request: Request) -> Response:
    """User info handler."""
    user_id = request.path_params.get("user_id", "unknown")
    return create_json_response({
        "user_id": user_id,
        "name": f"User {user_id}",
        "email": f"user{user_id}@example.com"
    })


def auth_function(request: Request) -> bool:
    """Simple authentication function."""
    auth_header = request.headers.get("Authorization")
    return auth_header is not None and auth_header.startswith("Bearer ")


def main():
    """Main function demonstrating different server creation methods."""
    
    # Method 1: Using factory methods directly
    print("=== Method 1: Direct Factory Usage ===")
    
    # Create a basic server
    basic_server = ServerFactory.create_basic_server(
        host="localhost",
        port=8000
    )
    print(f"Created basic server: {basic_server}")
    
    # Create a development server with debugging features
    dev_server = create_development_server(
        host="localhost",
        port=8001,
        debug=True
    )
    print(f"Created development server: {dev_server}")
    
    # Create a production server with optimizations
    prod_server = create_production_server(
        host="0.0.0.0",
        port=8002,
        workers=4
    )
    print(f"Created production server: {prod_server}")
    
    # Create an API server with CORS and rate limiting
    api_server = create_api_server(
        host="localhost",
        port=8003,
        cors_origins=["http://localhost:3000", "https://example.com"],
        rate_limit=100
    )
    print(f"Created API server: {api_server}")
    
    # Method 2: Using middleware factory
    print("\n=== Method 2: Middleware Factory Usage ===")
    
    # Create individual middlewares
    logging_middleware = MiddlewareFactory.create_logging(
        level=logging.INFO,
        include_body=True
    )
    
    cors_middleware = MiddlewareFactory.create_cors(
        allowed_origins=["*"],
        allowed_methods=["GET", "POST", "PUT", "DELETE"]
    )
    
    rate_limit_middleware = MiddlewareFactory.create_rate_limit(
        max_requests=50,
        window_seconds=60
    )
    
    auth_middleware = MiddlewareFactory.create_auth(
        auth_func=auth_function,
        skip_paths=["/health", "/metrics"]
    )
    
    # Create server and add middlewares
    custom_server = ServerFactory.create_basic_server(
        host="localhost",
        port=8004
    )
    
    custom_server.add_middleware(logging_middleware)
    custom_server.add_middleware(cors_middleware)
    custom_server.add_middleware(rate_limit_middleware)
    custom_server.add_middleware(auth_middleware)
    
    print(f"Created custom server with middlewares: {custom_server}")
    
    # Method 3: Using ServerBuilder (Builder Pattern)
    print("\n=== Method 3: Builder Pattern Usage ===")
    
    # Build a comprehensive server using the builder pattern
    builder_server = (
        ServerBuilder("api")
        .with_host("localhost")
        .with_port(8005)
        .with_debug(True)
        .with_log_level("DEBUG")
        .with_logging(
            level=logging.DEBUG,
            include_body=True,
            include_headers=True
        )
        .with_metrics(max_response_times=500)
        .with_cors(
            allowed_origins=["http://localhost:3000"],
            allowed_methods=["GET", "POST"],
            allow_credentials=True
        )
        .with_rate_limit(
            max_requests=200,
            window_seconds=60
        )
        .with_auth(auth_function, skip_paths=["/health"])
        .with_timeout_middleware(30.0)
        .with_request_id()
        .with_compression(min_size=512)
        .with_security_headers()
        .build()
    )
    
    print(f"Created builder server: {builder_server}")
    
    # Register handlers on one of the servers
    print("\n=== Registering Handlers ===")
    
    # Add handlers to the development server
    dev_server.add_handler("GET", "/hello", hello_handler)
    dev_server.add_handler("GET", "/users/{user_id}", user_handler)
    
    print("Registered handlers:")
    print("  GET /hello -> hello_handler")
    print("  GET /users/{user_id} -> user_handler")
    
    # Display server information
    print("\n=== Server Information ===")
    print(f"Development server options: {dev_server.options}")
    print(f"Development server stats: {dev_server.stats}")
    
    print("\n=== Example Complete ===")
    print("Servers created but not started. To start a server, call server.start()")
    print("To stop a server, call server.stop()")
    
    # Example of starting and stopping (commented out to avoid blocking)
    # print("\nStarting development server...")
    # dev_server.start()
    # 
    # # Server would run here...
    # 
    # print("Stopping development server...")
    # dev_server.stop()


if __name__ == "__main__":
    main()