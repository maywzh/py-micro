"""Hello World example using py-micro."""

import asyncio
import py_micro as micro


class HelloService:
    """Hello service implementation."""
    
    def __init__(self):
        """Initialize hello service."""
        self.name = "hello-service"
        self.version = "1.0.0"
        self.handlers = {}
    
    async def init(self):
        """Initialize service."""
        self.handlers["hello"] = self.hello
        self.handlers["greet"] = self.greet
        micro.logger.info("Hello service initialized")
    
    def handle(self, method: str, handler):
        """Register handler."""
        self.handlers[method] = handler
    
    async def start(self):
        """Start service."""
        micro.logger.info(f"Starting {self.name}")
    
    async def stop(self):
        """Stop service."""
        micro.logger.info(f"Stopping {self.name}")
    
    async def hello(self, request: dict) -> dict:
        """Say hello."""
        name = request.get("name", "World")
        return {"message": f"Hello, {name}!"}
    
    async def greet(self, request: dict) -> dict:
        """Greet someone."""
        name = request.get("name", "World")
        greeting = request.get("greeting", "Hello")
        return {"message": f"{greeting}, {name}!"}


class HelloClient:
    """Hello client implementation."""
    
    async def call(self, service: str, method: str, request: dict) -> dict:
        """Call service method."""
        if service == "hello-service":
            if method == "hello":
                name = request.get("name", "World")
                return {"message": f"Hello, {name}!"}
            elif method == "greet":
                name = request.get("name", "World")
                greeting = request.get("greeting", "Hello")
                return {"message": f"{greeting}, {name}!"}
        return {"error": "Service or method not found"}


async def main():
    """Run hello world example."""
    # Create and start service
    service = HelloService()
    await service.init()
    
    # Start service in background
    asyncio.create_task(service.start())
    
    # Wait a bit for service to start
    await asyncio.sleep(1)
    
    # Create client
    client = HelloClient()
    
    # Test hello method
    response = await client.call("hello-service", "hello", {"name": "Alice"})
    print("Hello response:", response)
    
    # Test greet method
    response = await client.call("hello-service", "greet", {
        "name": "Bob",
        "greeting": "Hi"
    })
    print("Greet response:", response)
    
    # Test default greeting
    response = await client.call("hello-service", "hello", {})
    print("Default response:", response)
    
    # Keep service running briefly
    await asyncio.sleep(2)
    print("Example completed")
    await service.stop()


if __name__ == "__main__":
    asyncio.run(main())
