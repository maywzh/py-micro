#!/usr/bin/env python3
"""Complete example demonstrating py-micro features.

This example shows how to use:
- gRPC transport
- NATS broker
- Consul registry
- OpenTelemetry tracing
- Service discovery and load balancing
"""

import logging
import asyncio
import json
from typing import Any, Dict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

from py_micro.service import Service, new_service
from py_micro.server import Server
from py_micro.client import Client
from py_micro.registry import get_registry, RegistryFactory
from py_micro.broker import get_broker, BrokerFactory
from py_micro.transport import get_transport, TransportFactory
from py_micro.selector import get_selector
from py_micro.wrapper.trace import TracingConfig, TracingWrapper, init_tracing
from py_micro.cmd.cli import PyMicroCLI as CLI

logger = logging.getLogger(__name__)


class GreeterService:
    """Example greeter service."""
    
    async def say_hello(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Say hello to the user."""
        name = request.get('name', 'World')
        message = f"Hello, {name}!"
        
        logger.info(f"Greeting: {message}")
        
        return {
            'message': message,
            'timestamp': asyncio.get_event_loop().time()
        }
    
    async def say_goodbye(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Say goodbye to the user."""
        name = request.get('name', 'World')
        message = f"Goodbye, {name}!"
        
        logger.info(f"Farewell: {message}")
        
        return {
            'message': message,
            'timestamp': asyncio.get_event_loop().time()
        }


class UserService:
    """Example user service."""
    
    def __init__(self):
        self.users = {
            '1': {'id': '1', 'name': 'Alice', 'email': 'alice@example.com'},
            '2': {'id': '2', 'name': 'Bob', 'email': 'bob@example.com'},
        }
    
    async def get_user(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Get user by ID."""
        user_id = request.get('id')
        user = self.users.get(user_id)
        
        if not user:
            return {
                'error': 'User not found',
                'code': 404
            }
        
        logger.info(f"Retrieved user: {user['name']}")
        return {'user': user}
    
    async def create_user(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new user."""
        user_data = request.get('user', {})
        user_id = str(len(self.users) + 1)
        
        user = {
            'id': user_id,
            'name': user_data.get('name'),
            'email': user_data.get('email')
        }
        
        self.users[user_id] = user
        logger.info(f"Created user: {user['name']}")
        
        return {'user': user}


async def create_greeter_service():
    """Create and start the greeter service."""
    # Initialize tracing
    tracing_config = TracingConfig(
        service_name="greeter-service",
        service_version="1.0.0",
        exporter_type="console"
    )
    init_tracing(tracing_config)
    
    # Create service instance
    service = new_service(
        name="greeter",
        version="1.0.0",
        address="localhost:8081"
    )
    logger.info(f"Greeter service created with address: {service.opts.address}")
    
    # Configure components
    await service.init(
        transport_type="grpc",
        registry_type="memory",  # Use "consul" if Consul is available
        broker_type="memory",    # Use "nats" if NATS is available
        selector_type="round_robin"
    )
    
    # Register handlers
    greeter = GreeterService()
    service.server().register("Greeter", "SayHello", greeter.say_hello)
    service.server().register("Greeter", "SayGoodbye", greeter.say_goodbye)
    
    # Start service
    await service.start()
    logger.info("Greeter service started on localhost:8081")
    
    return service


async def create_user_service():
    """Create and start the user service."""
    # Initialize tracing
    tracing_config = TracingConfig(
        service_name="user-service",
        service_version="1.0.0",
        exporter_type="console"
    )
    init_tracing(tracing_config)

    # Create service instance
    service = new_service(
        name="user",
        version="1.0.0",
        address="localhost:8082"
    )
    logger.info(f"User service created with address: {service.opts.address}")

    # Configure components
    await service.init(
        transport_type="grpc",
        registry_type="memory",  # Use "consul" if Consul is available
        broker_type="memory",    # Use "nats" if NATS is available
        selector_type="random"
    )

    # Register handlers
    user_svc = UserService()
    service.server().register("User", "GetUser", user_svc.get_user)
    service.server().register("User", "CreateUser", user_svc.create_user)
    
    # Start service
    await service.start()
    logger.info("User service started on localhost:8082")
    
    return service


async def create_client():
    """Create a client to call services."""
    # Create client
    client = Client()
    await client.init(
        client_type="grpc",
        registry_type="memory",  # Use "consul" if Consul is available
        selector_type="round_robin"
    )
    
    return client


async def demo_service_calls():
    """Demonstrate service calls."""
    logger.info("Starting service call demonstration...")
    
    # Create client
    client = await create_client()
    
    try:
        # Call greeter service
        logger.info("Calling Greeter.SayHello...")
        response = await client.call(
            service="greeter",
            method="SayHello",
            request={'name': 'Alice'}
        )
        logger.info(f"Greeter response: {response.body}")
        
        # Call user service
        logger.info("Calling User.GetUser...")
        response = await client.call(
            service="user",
            method="GetUser",
            request={'id': '1'}
        )
        logger.info(f"User response: {response.body}")
        
        # Create a new user
        logger.info("Calling User.CreateUser...")
        response = await client.call(
            service="user",
            method="CreateUser",
            request={
                'user': {
                    'name': 'Charlie',
                    'email': 'charlie@example.com'
                }
            }
        )
        logger.info(f"Create user response: {response.body}")
        
    except Exception as e:
        logger.error(f"Error during service calls: {e}")
    
    finally:
        await client.close()


async def demo_broker():
    """Demonstrate broker functionality."""
    logger.info("Starting broker demonstration...")
    
    # Get broker
    broker = get_broker()
    await broker.connect()
    
    # Subscribe to events
    async def handle_user_created(message):
        logger.info(f"Received user.created event: {message.body}")
    
    await broker.subscribe("user.created", handle_user_created)
    
    # Publish an event
    await broker.publish("user.created", {
        'user_id': '3',
        'name': 'David',
        'email': 'david@example.com'
    })
    
    # Wait a bit for message processing
    await asyncio.sleep(1)
    
    await broker.disconnect()


async def main():
    """Main function to run the complete example."""
    logger.info("Starting py-micro complete example...")
    
    # Start services
    greeter_service = await create_greeter_service()
    await asyncio.sleep(1)
    user_service = await create_user_service()
    
    # Wait a bit for services to be ready
    await asyncio.sleep(2)
    
    try:
        # Demonstrate service calls
        await demo_service_calls()
        
        # Demonstrate broker
        await demo_broker()
        
        # Keep services running for a while
        logger.info("Services are running. Press Ctrl+C to stop.")
        await asyncio.sleep(30)
        
    except KeyboardInterrupt:
        logger.info("Shutting down services...")
    
    finally:
        # Stop services
        await greeter_service.stop()
        await user_service.stop()
        logger.info("Services stopped.")


if __name__ == "__main__":
    # Run the example
    asyncio.run(main())