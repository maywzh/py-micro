#!/usr/bin/env python3
"""Complete microservice example using py-micro.

This example demonstrates:
- Creating a microservice with the new server factory
- Using middleware for logging, metrics, and authentication
- Creating a client to communicate with the service
- Error handling and graceful shutdown
"""

import asyncio
import logging
import signal
import sys
from datetime import datetime
from typing import Dict, Any, Optional

# Import server components
from py_micro.server import (
    create_development_server, create_production_server, create_server_builder,
    new_logging_middleware as create_logging_middleware,
    new_metrics_middleware as create_metrics_middleware,
    new_cors_middleware as create_cors_middleware,
    new_auth_middleware as create_auth_middleware,
    new_request_id_middleware as create_request_id_middleware
)

# Import client components
from py_micro.client import (
    create_http_client, create_client_with_middleware,
    create_logging_middleware as create_client_logging_middleware,
    create_retry_middleware, create_timeout_middleware,
    create_get_request, create_post_request, is_success_response, get_response_json
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class UserService:
    """Simple user service for demonstration."""
    
    def __init__(self):
        self.users: Dict[str, Dict[str, Any]] = {
            "1": {"id": "1", "name": "Alice", "email": "alice@example.com"},
            "2": {"id": "2", "name": "Bob", "email": "bob@example.com"},
        }
        self.next_id = 3
    
    async def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        return self.users.get(user_id)
    
    async def list_users(self) -> Dict[str, Any]:
        """List all users."""
        return {
            "users": list(self.users.values()),
            "total": len(self.users)
        }
    
    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new user."""
        user_id = str(self.next_id)
        self.next_id += 1
        
        user = {
            "id": user_id,
            "name": user_data.get("name", ""),
            "email": user_data.get("email", ""),
            "created_at": datetime.now().isoformat()
        }
        
        self.users[user_id] = user
        return user
    
    async def update_user(self, user_id: str, user_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update an existing user."""
        if user_id not in self.users:
            return None
        
        user = self.users[user_id]
        user.update(user_data)
        user["updated_at"] = datetime.now().isoformat()
        
        return user
    
    async def delete_user(self, user_id: str) -> bool:
        """Delete a user."""
        if user_id in self.users:
            del self.users[user_id]
            return True
        return False


class UserServiceServer:
    """HTTP server for the user service."""
    
    def __init__(self):
        self.user_service = UserService()
        self.server = None
    
    async def setup_routes(self, app):
        """Setup HTTP routes."""
        # Health check endpoint
        app.router.add_get('/health', self.health_check)
        
        # User endpoints
        app.router.add_get('/users', self.list_users)
        app.router.add_get('/users/{user_id}', self.get_user)
        app.router.add_post('/users', self.create_user)
        app.router.add_put('/users/{user_id}', self.update_user)
        app.router.add_delete('/users/{user_id}', self.delete_user)
    
    async def health_check(self, request):
        """Health check endpoint."""
        from aiohttp import web
        return web.json_response({
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "service": "user-service"
        })
    
    async def list_users(self, request):
        """List all users."""
        from aiohttp import web
        try:
            result = await self.user_service.list_users()
            return web.json_response(result)
        except Exception as e:
            logger.error(f"Error listing users: {e}")
            return web.json_response(
                {"error": "Internal server error"}, 
                status=500
            )
    
    async def get_user(self, request):
        """Get user by ID."""
        from aiohttp import web
        user_id = request.match_info['user_id']
        
        try:
            user = await self.user_service.get_user(user_id)
            if user:
                return web.json_response(user)
            else:
                return web.json_response(
                    {"error": "User not found"}, 
                    status=404
                )
        except Exception as e:
            logger.error(f"Error getting user {user_id}: {e}")
            return web.json_response(
                {"error": "Internal server error"}, 
                status=500
            )
    
    async def create_user(self, request):
        """Create a new user."""
        from aiohttp import web
        try:
            data = await request.json()
            user = await self.user_service.create_user(data)
            return web.json_response(user, status=201)
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            return web.json_response(
                {"error": "Internal server error"}, 
                status=500
            )
    
    async def update_user(self, request):
        """Update an existing user."""
        from aiohttp import web
        user_id = request.match_info['user_id']
        
        try:
            data = await request.json()
            user = await self.user_service.update_user(user_id, data)
            if user:
                return web.json_response(user)
            else:
                return web.json_response(
                    {"error": "User not found"}, 
                    status=404
                )
        except Exception as e:
            logger.error(f"Error updating user {user_id}: {e}")
            return web.json_response(
                {"error": "Internal server error"}, 
                status=500
            )
    
    async def delete_user(self, request):
        """Delete a user."""
        from aiohttp import web
        user_id = request.match_info['user_id']
        
        try:
            deleted = await self.user_service.delete_user(user_id)
            if deleted:
                return web.json_response({"message": "User deleted"})
            else:
                return web.json_response(
                    {"error": "User not found"}, 
                    status=404
                )
        except Exception as e:
            logger.error(f"Error deleting user {user_id}: {e}")
            return web.json_response(
                {"error": "Internal server error"}, 
                status=500
            )
    
    async def start_development_server(self, host: str = "localhost", port: int = 8080):
        """Start development server with middleware."""
        logger.info("Starting development server...")
        
        # Create server with middleware
        self.server = create_development_server(
            host=host,
            port=port,
            debug=True,
            middleware=[
                create_logging_middleware(logger=logger),
                create_request_id_middleware(),
                create_cors_middleware(allow_origins=["*"])
            ]
        )
        
        # Setup routes
        await self.setup_routes(self.server.app)
        
        # Start server
        await self.server.start()
        logger.info(f"Development server started on http://{host}:{port}")
    
    async def start_production_server(self, host: str = "0.0.0.0", port: int = 8080):
        """Start production server with full middleware stack."""
        logger.info("Starting production server...")
        
        # Create production server with comprehensive middleware
        self.server = create_production_server(
            host=host,
            port=port,
            workers=4,
            middleware=[
                create_logging_middleware(logger=logger),
                create_metrics_middleware(),
                create_request_id_middleware(),
                create_cors_middleware(allow_origins=["https://yourdomain.com"]),
                create_auth_middleware(secret_key="your-secret-key")
            ]
        )
        
        # Setup routes
        await self.setup_routes(self.server.app)
        
        # Start server
        await self.server.start()
        logger.info(f"Production server started on http://{host}:{port}")
    
    async def start_custom_server(self, host: str = "localhost", port: int = 8080):
        """Start server using the builder pattern."""
        logger.info("Starting custom server using builder pattern...")
        
        # Use server builder for custom configuration
        builder = create_server_builder()
        
        self.server = (builder
                      .with_host(host)
                      .with_port(port)
                      .with_debug(True)
                      .with_workers(2)
                      .with_logging_middleware(logger=logger)
                      .with_metrics_middleware()
                      .with_cors_middleware(allow_origins=["*"])
                      .with_request_id_middleware()
                      .build())
        
        # Setup routes
        await self.setup_routes(self.server.app)
        
        # Start server
        await self.server.start()
        logger.info(f"Custom server started on http://{host}:{port}")
    
    async def stop(self):
        """Stop the server."""
        if self.server:
            await self.server.stop()
            logger.info("Server stopped")


class UserServiceClient:
    """Client for the user service."""
    
    def __init__(self, base_url: str = "http://localhost:8080"):
        # Create client with middleware
        self.client = create_client_with_middleware(
            base_url=base_url,
            middleware=[
                create_client_logging_middleware(logger=logger),
                create_retry_middleware(max_retries=3),
                create_timeout_middleware(timeout=10.0)
            ]
        )
    
    async def health_check(self) -> Dict[str, Any]:
        """Check service health."""
        request = create_get_request("/health")
        response = await self.client.send(request)
        
        if is_success_response(response):
            return get_response_json(response)
        else:
            raise Exception(f"Health check failed: {response.status_code}")
    
    async def list_users(self) -> Dict[str, Any]:
        """List all users."""
        request = create_get_request("/users")
        response = await self.client.send(request)
        
        if is_success_response(response):
            return get_response_json(response)
        else:
            raise Exception(f"Failed to list users: {response.status_code}")
    
    async def get_user(self, user_id: str) -> Dict[str, Any]:
        """Get user by ID."""
        request = create_get_request(f"/users/{user_id}")
        response = await self.client.send(request)
        
        if is_success_response(response):
            return get_response_json(response)
        else:
            raise Exception(f"Failed to get user {user_id}: {response.status_code}")
    
    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new user."""
        request = create_post_request("/users", json_data=user_data)
        response = await self.client.send(request)
        
        if response.status_code == 201:
            return get_response_json(response)
        else:
            raise Exception(f"Failed to create user: {response.status_code}")
    
    async def close(self):
        """Close the client."""
        await self.client.close()


async def run_server_example(server_type: str = "development"):
    """Run the server example."""
    server = UserServiceServer()
    
    # Setup graceful shutdown
    shutdown_event = asyncio.Event()
    
    def signal_handler():
        logger.info("Received shutdown signal")
        shutdown_event.set()
    
    # Register signal handlers
    for sig in [signal.SIGTERM, signal.SIGINT]:
        signal.signal(sig, lambda s, f: signal_handler())
    
    try:
        # Start the appropriate server type
        if server_type == "development":
            await server.start_development_server()
        elif server_type == "production":
            await server.start_production_server()
        elif server_type == "custom":
            await server.start_custom_server()
        else:
            raise ValueError(f"Unknown server type: {server_type}")
        
        # Wait for shutdown signal
        await shutdown_event.wait()
        
    except Exception as e:
        logger.error(f"Server error: {e}")
        raise
    finally:
        await server.stop()


async def run_client_example():
    """Run the client example."""
    client = UserServiceClient()
    
    try:
        # Wait a bit for server to start
        await asyncio.sleep(2)
        
        # Health check
        health = await client.health_check()
        logger.info(f"Health check: {health}")
        
        # List users
        users = await client.list_users()
        logger.info(f"Users: {users}")
        
        # Get specific user
        user = await client.get_user("1")
        logger.info(f"User 1: {user}")
        
        # Create new user
        new_user = await client.create_user({
            "name": "Charlie",
            "email": "charlie@example.com"
        })
        logger.info(f"Created user: {new_user}")
        
        # List users again
        users = await client.list_users()
        logger.info(f"Users after creation: {users}")
        
    except Exception as e:
        logger.error(f"Client error: {e}")
        raise
    finally:
        await client.close()


async def run_complete_example():
    """Run both server and client together."""
    # Start server in background
    server_task = asyncio.create_task(run_server_example("development"))
    
    # Give server time to start
    await asyncio.sleep(3)
    
    try:
        # Run client example
        await run_client_example()
        
    finally:
        # Cancel server task
        server_task.cancel()
        try:
            await server_task
        except asyncio.CancelledError:
            pass


async def main():
    """Main function."""
    import sys
    
    if len(sys.argv) > 1:
        mode = sys.argv[1]
    else:
        mode = "complete"
    
    logger.info(f"Running py-micro example in {mode} mode")
    
    try:
        if mode == "server":
            server_type = sys.argv[2] if len(sys.argv) > 2 else "development"
            await run_server_example(server_type)
        elif mode == "client":
            await run_client_example()
        elif mode == "complete":
            await run_complete_example()
        else:
            print("Usage: python complete_microservice_example.py [server|client|complete] [development|production|custom]")
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Example failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())