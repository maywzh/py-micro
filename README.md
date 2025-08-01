# py-micro

A Python microservices framework inspired by go-micro, providing a comprehensive toolkit for building distributed systems with support for multiple transports, brokers, registries, and observability features.

## Features

- **Multiple Transports**: TCP, UDP, gRPC, Memory
- **Message Brokers**: Memory, NATS
- **Service Discovery**: Memory, Consul
- **Load Balancing**: Random, Round-robin, Weighted, Least connections
- **Distributed Tracing**: OpenTelemetry integration
- **Configuration Management**: File, environment variables
- **Command Line Interface**: Comprehensive CLI tools
- **Async/Await Support**: Built for Python's asyncio

## Installation

```bash
pip install py-micro
```

### Optional Dependencies

For gRPC support:
```bash
pip install grpcio grpcio-tools protobuf
```

For NATS broker:
```bash
pip install nats-py
```

For Consul registry:
```bash
pip install python-consul
```

For OpenTelemetry tracing:
```bash
pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-jaeger
```

## Quick Start

### Hello World Service

```python
import asyncio
import py_micro as micro


class HelloService:
    def __init__(self):
        self.name = "hello-service"
        self.handlers = {}
    
    async def init(self):
        self.handlers["hello"] = self.hello
        await micro.logger.info("Hello service initialized")
    
    async def hello(self, request: dict) -> dict:
        name = request.get("name", "World")
        return {"message": f"Hello, {name}!"}


async def main():
    service = HelloService()
    await service.init()
    
    # Start service
    await service.start()
    
    # Create client
    client = micro.Client()
    response = await client.call("hello-service", "hello", {"name": "Alice"})
    print(response)  # {"message": "Hello, Alice!"}


if __name__ == "__main__":
    asyncio.run(main())
```

### Chat Service Example

```python
import asyncio
import py_micro as micro


class ChatService:
    def __init__(self):
        self.name = "chat-service"
        self.rooms = {}
        self.messages = {}
    
    async def init(self):
        self.handlers["join_room"] = self.join_room
        self.handlers["send_message"] = self.send_message
        # ... more handlers
    
    async def join_room(self, request: dict) -> dict:
        user_id = request["user_id"]
        room_id = request["room_id"]
        # Implementation...
        return {"success": True}


async def main():
    service = ChatService()
    await service.init()
    await service.start()


if __name__ == "__main__":
    asyncio.run(main())
```

## Architecture

### Core Components

- **Service**: The main service interface
- **Client**: Service client for making requests
- **Server**: HTTP/gRPC server implementation
- **Registry**: Service discovery and registration
- **Broker**: Message broker for pub/sub
- **Transport**: Network transport layer
- **Codec**: Data encoding/decoding
- **Selector**: Load balancing and node selection
- **Wrapper**: Middleware support

### Directory Structure

```
py-micro/
├── py_micro/
│   ├── __init__.py          # Main package
│   ├── service/             # Service implementation
│   ├── client/              # Client implementation
│   ├── server/              # Server implementation
│   ├── registry/            # Service registry
│   ├── broker/              # Message broker
│   ├── transport/           # Transport layer
│   ├── codec/               # Encoding/decoding
│   ├── selector/            # Load balancing
│   ├── config/              # Configuration
│   ├── logger/              # Logging
│   ├── metadata/            # Metadata
│   ├── auth/                # Authentication
│   └── wrapper/             # Middleware
├── examples/
│   ├── hello_world.py       # Simple example
│   └── chat_service.py      # Chat service example
├── tests/
├── pyproject.toml
└── README.md
```

## Configuration

### Basic Configuration

```python
import py_micro as micro

# Configure service
config = micro.Config()
config.set("service.name", "my-service")
config.set("service.version", "1.0.0")
config.set("registry.address", "localhost:8500")
```

### Environment Variables

```bash
export PY_MICRO_SERVICE_NAME=my-service
export PY_MICRO_SERVICE_VERSION=1.0.0
export PY_MICRO_REGISTRY_ADDRESS=localhost:8500
```

## Service Discovery

### Register Service

```python
import py_micro as micro

registry = micro.Registry()
await registry.register(
    name="my-service",
    version="1.0.0",
    address="localhost:8080",
    metadata={"env": "production"}
)
```

### Discover Services

```python
services = await registry.get_service("my-service")
nodes = await registry.list_nodes()
```

## Load Balancing

### Available Strategies

- **random**: Random selection
- **round_robin**: Round-robin selection
- **first**: First available node
- **weighted**: Weight-based selection

### Usage

```python
import py_micro as micro

# Select nodes using random strategy
nodes = await micro.select_nodes(available_nodes, "random")

# Select with options
nodes = await micro.select_nodes(
    available_nodes,
    "weighted",
    options=micro.SelectorOptions(max_nodes=3)
)
```

## Message Broker

### Publish/Subscribe

```python
import py_micro as micro

# Create broker
broker = micro.Broker()
await broker.init()
await broker.connect()

# Subscribe
async def handler(message: micro.Message):
    print(f"Received: {message.body.decode()}")

await broker.subscribe("chat.general", handler)

# Publish
message = micro.Message(
    topic="chat.general",
    body=b"Hello subscribers!"
)
await broker.publish("chat.general", message)
```

## Transport Layer

### TCP Transport

```python
from py_micro.transport import TCPTransport, TransportOptions

transport = TCPTransport()
await transport.init(TransportOptions(
    host="localhost",
    port=8080,
    secure=True
))
```

### UDP Transport

```python
from py_micro.transport import UDPTransport, TransportOptions

transport = UDPTransport()
await transport.init(TransportOptions(
    host="localhost",
    port=8081
))
```

## Codec System

### Available Codecs

- **json**: JSON encoding (default)
- **pickle**: Python pickle
- **bytes**: Raw bytes
- **base64**: Base64 encoding

### Usage

```python
import py_micro as micro

# Encode data
encoded = micro.encode({"key": "value"}, "json")

# Decode data
decoded = micro.decode(encoded, "json")
```

## Middleware

### Creating Middleware

```python
import py_micro as micro

class LoggingWrapper(micro.Wrapper):
    async def wrap(self, handler, request):
        micro.logger.info(f"Handling request: {request}")
        response = await handler(request)
        micro.logger.info(f"Response: {response}")
        return response

# Apply middleware
service = micro.Service()
service.use(LoggingWrapper())
```

## Development

### Setup Development Environment

```bash
git clone https://github.com/py-micro/py-micro.git
cd py-micro
pip install -e .
```

### Running Tests

```bash
pytest tests/
```

### Examples

```bash
# Run hello world example
python examples/hello_world.py

# Run chat service example
python examples/chat_service.py
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

MIT License - see LICENSE file for details.

## Support

- GitHub Issues: https://github.com/py-micro/py-micro/issues
- Documentation: https://py-micro.readthedocs.io
- Discord: https://discord.gg/py-micro
