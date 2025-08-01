"""gRPC server utility functions."""

import io
import os
import threading
import json
import uuid
import time
import hashlib
import inspect
from typing import Any, Dict, List, Optional, Callable, Union, get_type_hints
from functools import wraps
from dataclasses import dataclass, asdict
from enum import Enum

import grpc
from grpc import StatusCode

from .server_base import Handler, Request, Response
from .server import RpcHandler, RpcMethodHandler


class RpcMethodType(Enum):
    """RPC method types."""
    UNARY = "unary"  # Single request, single response
    SERVER_STREAMING = "server_streaming"  # Single request, multiple responses
    CLIENT_STREAMING = "client_streaming"  # Multiple requests, single response
    BIDIRECTIONAL_STREAMING = "bidirectional_streaming"  # Multiple requests, multiple responses


@dataclass
class RpcMethodInfo:
    """RPC method information."""
    service: str
    method: str
    method_type: RpcMethodType = RpcMethodType.UNARY
    input_type: Optional[str] = None
    output_type: Optional[str] = None
    description: Optional[str] = None
    deprecated: bool = False
    tags: List[str] = None
    
    def __post_init__(self):
        """Post-initialization."""
        if self.tags is None:
            self.tags = []


@dataclass
class RpcServiceInfo:
    """RPC service information."""
    name: str
    version: str = "1.0.0"
    description: Optional[str] = None
    methods: List[RpcMethodInfo] = None
    tags: List[str] = None
    
    def __post_init__(self):
        """Post-initialization."""
        if self.methods is None:
            self.methods = []
        if self.tags is None:
            self.tags = []


class RpcMethodRegistry:
    """Registry for RPC method metadata."""
    
    def __init__(self):
        """Initialize registry."""
        self._methods: Dict[str, RpcMethodInfo] = {}
        self._services: Dict[str, RpcServiceInfo] = {}
    
    def register_method(self, method_info: RpcMethodInfo) -> None:
        """Register method information."""
        key = f"{method_info.service}.{method_info.method}"
        self._methods[key] = method_info
        
        # Update service info
        if method_info.service not in self._services:
            self._services[method_info.service] = RpcServiceInfo(name=method_info.service)
        
        service_info = self._services[method_info.service]
        # Remove existing method info if present
        service_info.methods = [m for m in service_info.methods if m.method != method_info.method]
        service_info.methods.append(method_info)
    
    def register_service(self, service_info: RpcServiceInfo) -> None:
        """Register service information."""
        self._services[service_info.name] = service_info
        
        # Register all methods
        for method_info in service_info.methods:
            key = f"{service_info.name}.{method_info.method}"
            self._methods[key] = method_info
    
    def get_method_info(self, service: str, method: str) -> Optional[RpcMethodInfo]:
        """Get method information."""
        key = f"{service}.{method}"
        return self._methods.get(key)
    
    def get_service_info(self, service: str) -> Optional[RpcServiceInfo]:
        """Get service information."""
        return self._services.get(service)
    
    def get_all_services(self) -> List[RpcServiceInfo]:
        """Get all service information."""
        return list(self._services.values())
    
    def get_all_methods(self) -> List[RpcMethodInfo]:
        """Get all method information."""
        return list(self._methods.values())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert registry to dictionary."""
        return {
            "services": [asdict(service) for service in self._services.values()],
            "methods": [asdict(method) for method in self._methods.values()]
        }
    
    def to_json(self) -> str:
        """Convert registry to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


# Global registry instance
_method_registry = RpcMethodRegistry()


def get_method_registry() -> RpcMethodRegistry:
    """Get global method registry."""
    return _method_registry


def rpc_method(
    service: str,
    method: str,
    method_type: RpcMethodType = RpcMethodType.UNARY,
    description: Optional[str] = None,
    deprecated: bool = False,
    tags: Optional[List[str]] = None
):
    """Decorator for RPC methods."""
    def decorator(func: Callable) -> Callable:
        # Extract type information
        type_hints = get_type_hints(func)
        input_type = None
        output_type = None
        
        # Get input type from first parameter (after self/cls)
        sig = inspect.signature(func)
        params = list(sig.parameters.values())
        if len(params) > 1:  # Skip self/cls parameter
            param = params[1]
            if param.name in type_hints:
                input_type = str(type_hints[param.name])
        
        # Get output type from return annotation
        if sig.return_annotation != inspect.Signature.empty:
            output_type = str(sig.return_annotation)
        
        # Create method info
        method_info = RpcMethodInfo(
            service=service,
            method=method,
            method_type=method_type,
            input_type=input_type,
            output_type=output_type,
            description=description or func.__doc__,
            deprecated=deprecated,
            tags=tags or []
        )
        
        # Register method
        _method_registry.register_method(method_info)
        
        # Add metadata to function
        func._rpc_method_info = method_info
        
        return func
    
    return decorator


def rpc_service(
    name: str,
    version: str = "1.0.0",
    description: Optional[str] = None,
    tags: Optional[List[str]] = None
):
    """Decorator for RPC service classes."""
    def decorator(cls):
        # Create service info
        service_info = RpcServiceInfo(
            name=name,
            version=version,
            description=description or cls.__doc__,
            tags=tags or []
        )
        
        # Find RPC methods in class
        for attr_name in dir(cls):
            attr = getattr(cls, attr_name)
            if hasattr(attr, '_rpc_method_info'):
                method_info = attr._rpc_method_info
                service_info.methods.append(method_info)
        
        # Register service
        _method_registry.register_service(service_info)
        
        # Add metadata to class
        cls._rpc_service_info = service_info
        
        return cls
    
    return decorator


def validate_rpc_request(request: Dict[str, Any]) -> bool:
    """Validate RPC request format."""
    required_fields = ["service", "method"]
    
    for field in required_fields:
        if field not in request:
            return False
    
    # Validate field types
    if not isinstance(request["service"], str):
        return False
    if not isinstance(request["method"], str):
        return False
    
    # Validate optional fields
    if "params" in request and not isinstance(request["params"], dict):
        return False
    
    if "id" in request and not isinstance(request["id"], (str, int)):
        return False
    
    return True


def validate_rpc_response(response: Dict[str, Any]) -> bool:
    """Validate RPC response format."""
    # Must have either result or error
    has_result = "result" in response
    has_error = "error" in response
    
    if not (has_result or has_error):
        return False
    
    # Cannot have both result and error
    if has_result and has_error:
        return False
    
    # Validate error format
    if has_error:
        error = response["error"]
        if not isinstance(error, dict):
            return False
        if "error" not in error and "message" not in error:
            return False
    
    return True


def create_rpc_request(
    service: str,
    method: str,
    params: Optional[Dict[str, Any]] = None,
    request_id: Optional[str] = None
) -> Dict[str, Any]:
    """Create RPC request."""
    request = {
        "service": service,
        "method": method
    }
    
    if params is not None:
        request["params"] = params
    
    if request_id is not None:
        request["id"] = request_id
    else:
        request["id"] = generate_request_id()
    
    return request


def create_rpc_response(
    result: Any = None,
    error: Optional[Dict[str, Any]] = None,
    request_id: Optional[str] = None
) -> Dict[str, Any]:
    """Create RPC response."""
    response = {}
    
    if error is not None:
        response["error"] = error
    else:
        response["result"] = result
    
    if request_id is not None:
        response["id"] = request_id
    
    return response


def create_rpc_error(
    message: str,
    code: str = "INTERNAL_ERROR",
    data: Optional[Any] = None
) -> Dict[str, Any]:
    """Create RPC error."""
    error = {
        "error": message,
        "code": code
    }
    
    if data is not None:
        error["data"] = data
    
    return error


def generate_request_id() -> str:
    """Generate unique request ID."""
    return str(uuid.uuid4())


def generate_method_signature(service: str, method: str) -> str:
    """Generate method signature."""
    return f"{service}.{method}"


def parse_method_signature(signature: str) -> tuple[str, str]:
    """Parse method signature."""
    parts = signature.split(".", 1)
    if len(parts) != 2:
        raise ValueError(f"Invalid method signature: {signature}")
    return parts[0], parts[1]


def calculate_request_hash(request: Dict[str, Any]) -> str:
    """Calculate request hash for caching/deduplication."""
    # Create a normalized version for hashing
    normalized = {
        "service": request.get("service"),
        "method": request.get("method"),
        "params": request.get("params", {})
    }
    
    # Convert to JSON string with sorted keys
    json_str = json.dumps(normalized, sort_keys=True, separators=(',', ':'))
    
    # Calculate SHA-256 hash
    return hashlib.sha256(json_str.encode()).hexdigest()


def extract_method_metadata(handler: Callable) -> Optional[RpcMethodInfo]:
    """Extract RPC method metadata from handler."""
    return getattr(handler, '_rpc_method_info', None)


def extract_service_metadata(service_class: type) -> Optional[RpcServiceInfo]:
    """Extract RPC service metadata from service class."""
    return getattr(service_class, '_rpc_service_info', None)


def create_handler_wrapper(handler: Callable, method_info: RpcMethodInfo) -> RpcMethodHandler:
    """Create RPC handler wrapper."""
    async def wrapped_handler(request: Request) -> Response:
        try:
            # Call original handler
            if inspect.iscoroutinefunction(handler):
                result = await handler(request)
            else:
                result = handler(request)
            
            # Wrap result in response if needed
            if isinstance(result, Response):
                return result
            else:
                return Response(body=result)
                
        except Exception as e:
            return Response(
                status_code=500,
                body=create_rpc_error(str(e))
            )
    
    return RpcMethodHandler(
        method_info.service,
        method_info.method,
        wrapped_handler
    )


def auto_register_service(service_instance: Any, rpc_server) -> None:
    """Automatically register all RPC methods from a service instance."""
    service_class = type(service_instance)
    service_info = extract_service_metadata(service_class)
    
    if not service_info:
        raise ValueError(f"Service class {service_class.__name__} is not decorated with @rpc_service")
    
    # Register all methods
    for method_info in service_info.methods:
        # Get method from instance
        method_func = getattr(service_instance, method_info.method, None)
        if method_func is None:
            continue
        
        # Create wrapper
        wrapper = create_handler_wrapper(method_func, method_info)
        
        # Register with server
        rpc_server.register_handler(wrapper)


def create_method_documentation(method_info: RpcMethodInfo) -> Dict[str, Any]:
    """Create method documentation."""
    return {
        "service": method_info.service,
        "method": method_info.method,
        "type": method_info.method_type.value,
        "input_type": method_info.input_type,
        "output_type": method_info.output_type,
        "description": method_info.description,
        "deprecated": method_info.deprecated,
        "tags": method_info.tags
    }


def create_service_documentation(service_info: RpcServiceInfo) -> Dict[str, Any]:
    """Create service documentation."""
    return {
        "name": service_info.name,
        "version": service_info.version,
        "description": service_info.description,
        "tags": service_info.tags,
        "methods": [create_method_documentation(method) for method in service_info.methods]
    }


def generate_api_documentation() -> Dict[str, Any]:
    """Generate complete API documentation."""
    registry = get_method_registry()
    services = registry.get_all_services()
    
    return {
        "version": "1.0.0",
        "title": "RPC API Documentation",
        "description": "Auto-generated RPC API documentation",
        "services": [create_service_documentation(service) for service in services],
        "generated_at": time.time()
    }


# Utility functions for common RPC patterns
def batch_call(calls: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Create batch RPC call."""
    return {
        "batch": True,
        "calls": calls,
        "id": generate_request_id()
    }


def notification_call(service: str, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Create RPC notification (no response expected)."""
    request = create_rpc_request(service, method, params)
    # Remove ID to make it a notification
    request.pop("id", None)
    return request


def convert_code(err: Optional[Exception]) -> Any:
    """Convert a standard Python error into its canonical gRPC code."""
    if not grpc or not StatusCode:
        return 2  # UNKNOWN
    
    if err is None:
        return StatusCode.OK
    
    # Handle specific error types
    if isinstance(err, EOFError):
        return StatusCode.OUT_OF_RANGE
    
    if isinstance(err, (BrokenPipeError, BlockingIOError)):
        return StatusCode.FAILED_PRECONDITION
    
    if isinstance(err, ValueError):
        return StatusCode.INVALID_ARGUMENT
    
    if isinstance(err, TimeoutError):
        return StatusCode.DEADLINE_EXCEEDED
    
    # Handle OS errors
    if isinstance(err, OSError):
        if err.errno == 17:  # File exists
            return StatusCode.ALREADY_EXISTS
        elif err.errno == 2:  # No such file or directory
            return StatusCode.NOT_FOUND
        elif err.errno == 13:  # Permission denied
            return StatusCode.PERMISSION_DENIED
    
    if isinstance(err, FileExistsError):
        return StatusCode.ALREADY_EXISTS
    
    if isinstance(err, FileNotFoundError):
        return StatusCode.NOT_FOUND
    
    if isinstance(err, PermissionError):
        return StatusCode.PERMISSION_DENIED
    
    # Default to unknown
    return StatusCode.UNKNOWN


def wait(ctx: Optional[Dict[str, Any]]) -> Optional[threading.Event]:
    """Get wait group from context."""
    if ctx is None:
        return None
    
    wg = ctx.get("wait")
    if not isinstance(wg, threading.Event):
        return None
    
    return wg


# Go-style aliases
convertCode = convert_code