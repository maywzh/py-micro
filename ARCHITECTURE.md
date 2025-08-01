# Py-Micro Architecture

This document describes the architecture and design of the py-micro framework after the recent refactoring.

## Overview

Py-micro is a Python microservices framework inspired by Go-Micro. It provides a modular, extensible architecture for building microservices with support for various protocols, middleware, service discovery, and more.

## Core Architecture

### Modular Design

The framework is organized into several core modules:

```
py_micro/
├── server/          # Server components
├── client/          # Client components
├── middleware/      # Middleware implementations
├── registry/        # Service discovery
├── broker/          # Message broker
├── transport/       # Transport layer
├── codec/           # Serialization/deserialization
├── config/          # Configuration management
├── logger/          # Logging utilities
└── examples/        # Usage examples
```

### Server Module

The server module provides a flexible factory pattern for creating different types of servers:

#### Components

- **ServerFactory**: Factory class for creating servers
- **MiddlewareFactory**: Factory for creating middleware instances
- **ServerBuilder**: Builder pattern for server configuration
- **Server Types**: Development, Production, API, and Basic servers

#### Key Features

1. **Factory Pattern**: Easy server creation with predefined configurations
2. **Builder Pattern**: Flexible server configuration
3. **Middleware Support**: Pluggable middleware architecture
4. **Multiple Server Types**: Different configurations for different environments

#### Usage Examples

```python
# Quick server creation
server = create_development_server(host="localhost", port=8080)

# Using builder pattern
server = (create_server_builder()
          .with_host("localhost")
          .with_port(8080)
          .with_debug(True)
          .with_logging_middleware()
          .with_cors_middleware()
          .build())

# Production server with full middleware stack
server = create_production_server(
    host="0.0.0.0",
    port=8080,
    workers=4,
    middleware=[
        create_logging_middleware(),
        create_metrics_middleware(),
        create_auth_middleware()
    ]
)
```

### Client Module

The client module provides comprehensive client functionality with support for different protocols and middleware:

#### Components

- **Client Interfaces**: Base client and pool interfaces
- **Client Implementations**: HTTP, WebSocket, and other protocol clients
- **Connection Pooling**: Round-robin, random, and weighted pools
- **Client Middleware**: Logging, retry, timeout, auth, etc.
- **Utility Functions**: Request/response handling, URL utilities

#### Key Features

1. **Protocol Support**: HTTP, WebSocket, and extensible for other protocols
2. **Connection Pooling**: Multiple pooling strategies
3. **Middleware Pipeline**: Request/response middleware chain
4. **Utility Functions**: Comprehensive helper functions
5. **Options System**: Go-Micro compatible options pattern

#### Usage Examples

```python
# Simple HTTP client
client = create_http_client(base_url="https://api.example.com")

# Client with middleware
client = create_client_with_middleware(
    base_url="https://api.example.com",
    middleware=[
        create_logging_middleware(),
        create_retry_middleware(max_retries=3),
        create_timeout_middleware(timeout=10.0)
    ]
)

# Connection pool
pool = create_client_pool(
    clients=[client1, client2, client3],
    pool_type="round_robin"
)

# Using options (Go-Micro style)
options = new_options(
    content_type("application/json"),
    retries(5),
    request_timeout(timedelta(seconds=30))
)
```

### Middleware Architecture

Both server and client support a flexible middleware architecture:

#### Server Middleware

- **LoggingMiddleware**: Request/response logging
- **MetricsMiddleware**: Performance metrics collection
- **CorsMiddleware**: Cross-origin resource sharing
- **AuthMiddleware**: Authentication and authorization
- **RateLimitMiddleware**: Request rate limiting
- **TimeoutMiddleware**: Request timeout handling
- **RequestIdMiddleware**: Request ID generation and tracking
- **CompressionMiddleware**: Response compression
- **SecurityHeadersMiddleware**: Security headers injection

#### Client Middleware

- **LoggingMiddleware**: Request/response logging
- **MetricsMiddleware**: Client-side metrics
- **RetryMiddleware**: Automatic retry logic
- **TimeoutMiddleware**: Request timeout
- **AuthMiddleware**: Authentication handling
- **RequestIdMiddleware**: Request ID propagation
- **CompressionMiddleware**: Request/response compression
- **CacheMiddleware**: Response caching

### Factory Pattern

The framework extensively uses the factory pattern for creating components:

#### Benefits

1. **Simplified Creation**: Easy component instantiation
2. **Configuration Management**: Centralized configuration
3. **Extensibility**: Easy to add new component types
4. **Testing**: Simplified mocking and testing

#### Examples

```python
# Server factories
server = create_development_server()
server = create_production_server()
server = create_api_server()

# Client factories
client = create_http_client()
client = create_websocket_client()
pool = create_client_pool()

# Middleware factories
middleware = create_logging_middleware()
middleware = create_auth_middleware()
middleware = create_retry_middleware()
```

### Builder Pattern

The builder pattern provides flexible configuration:

#### Server Builder

```python
server = (create_server_builder()
          .with_host("localhost")
          .with_port(8080)
          .with_debug(True)
          .with_workers(4)
          .with_logging_middleware()
          .with_metrics_middleware()
          .with_cors_middleware()
          .build())
```

#### Benefits

1. **Fluent Interface**: Chainable method calls
2. **Flexible Configuration**: Optional parameters
3. **Type Safety**: Compile-time configuration validation
4. **Readability**: Self-documenting code

## Design Principles

### 1. Modularity

- Each module has a single responsibility
- Clear interfaces between modules
- Pluggable architecture

### 2. Extensibility

- Factory pattern for easy extension
- Middleware pipeline for customization
- Protocol-agnostic design

### 3. Go-Micro Compatibility

- Similar API patterns
- Compatible options system
- Familiar concepts and terminology

### 4. Python Best Practices

- Type hints throughout
- Async/await support
- Dataclasses for configuration
- Context managers for resource management

### 5. Testing

- Dependency injection
- Mockable interfaces
- Isolated components

## Configuration

### Options System

The framework uses a Go-Micro compatible options system:

```python
# Client options
options = new_options(
    content_type("application/json"),
    retries(5),
    request_timeout(timedelta(seconds=30)),
    pool_size(100)
)

# Call options
call_opts = CallOptions()
with_retries(3)(call_opts)
with_request_timeout(timedelta(seconds=15))(call_opts)
```

### Environment-based Configuration

Different server types for different environments:

- **Development**: Debug mode, verbose logging, CORS enabled
- **Production**: Optimized performance, security middleware, monitoring
- **API**: RESTful API optimizations, rate limiting, authentication
- **Basic**: Minimal configuration for simple use cases

## Error Handling

### Structured Errors

```python
class ClientError(Exception):
    """Base client error."""

class ClientTimeoutError(ClientError):
    """Client timeout error."""

class ClientConnectionError(ClientError):
    """Client connection error."""
```

### Error Propagation

- Middleware can catch and handle errors
- Structured error responses
- Retry logic for transient errors

## Performance Considerations

### Connection Pooling

- Multiple pooling strategies
- Connection reuse
- Configurable pool sizes

### Async/Await

- Non-blocking I/O
- Concurrent request handling
- Efficient resource utilization

### Middleware Optimization

- Minimal overhead
- Optional middleware
- Efficient pipeline execution

## Security

### Authentication

- Pluggable auth middleware
- Token-based authentication
- Service-to-service auth

### Security Headers

- Automatic security header injection
- CORS configuration
- Content security policy

### Input Validation

- Request validation middleware
- Type checking
- Sanitization

## Monitoring and Observability

### Logging

- Structured logging
- Request/response logging
- Configurable log levels

### Metrics

- Performance metrics collection
- Custom metrics support
- Integration with monitoring systems

### Tracing

- Request ID propagation
- Distributed tracing support
- Performance profiling

## Future Enhancements

### Planned Features

1. **gRPC Support**: Native gRPC client/server
2. **Service Discovery**: Consul, etcd integration
3. **Load Balancing**: Advanced load balancing strategies
4. **Circuit Breaker**: Fault tolerance patterns
5. **Message Queues**: RabbitMQ, Kafka integration
6. **Configuration Management**: Dynamic configuration
7. **Health Checks**: Service health monitoring
8. **API Gateway**: Built-in API gateway functionality

### Extension Points

- Custom middleware
- Protocol implementations
- Serialization formats
- Transport layers
- Service discovery backends

## Migration Guide

### From Previous Version

1. Update imports to use new module structure
2. Replace direct server creation with factory functions
3. Update middleware configuration
4. Migrate to new client API

### Example Migration

```python
# Old way
from py_micro.server import Server
server = Server(host="localhost", port=8080)

# New way
from py_micro.server import create_development_server
server = create_development_server(host="localhost", port=8080)
```

## Contributing

### Development Setup

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Run tests: `python -m pytest`
4. Run examples: `python py_micro/examples/complete_microservice_example.py`

### Adding New Features

1. Follow the modular architecture
2. Add appropriate tests
3. Update documentation
4. Follow Python best practices

### Code Style

- Use type hints
- Follow PEP 8
- Add docstrings
- Write tests

This architecture provides a solid foundation for building scalable, maintainable microservices in Python while maintaining compatibility with Go-Micro concepts and patterns.