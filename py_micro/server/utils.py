"""Server utilities for py-micro."""

from typing import Any, Dict, List, Optional, Callable, Awaitable, Union
import asyncio
import inspect
import json
from functools import wraps
from .server_base import Handler, Request, Response
from .factory import get_default_server


def handler(service: str, method: str, **kwargs):
    """Decorator to register a handler function."""
    def decorator(func: Callable) -> Callable:
        # Convert function to async handler if needed
        if not asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_func(*args, **kwargs):
                return func(*args, **kwargs)
            handler_func = async_func
        else:
            handler_func = func
        
        # Register with default server
        server = get_default_server()
        server.register(service, method, handler_func, **kwargs)
        
        return func
    return decorator


def service(name: str):
    """Decorator to mark a class as a service."""
    def decorator(cls):
        # Register all methods marked with @method decorator
        for attr_name in dir(cls):
            attr = getattr(cls, attr_name)
            if hasattr(attr, '_micro_method'):
                method_name = attr._micro_method
                
                # Create handler wrapper
                async def create_handler(instance_method):
                    async def handler_wrapper(request: Request) -> Response:
                        # Create instance if needed
                        if inspect.ismethod(instance_method):
                            result = await instance_method(request)
                        else:
                            # Create instance and call method
                            instance = cls()
                            result = await instance_method(instance, request)
                        
                        if isinstance(result, Response):
                            return result
                        else:
                            return Response(body=result)
                    
                    return handler_wrapper
                
                # Register handler
                server = get_default_server()
                handler_func = asyncio.create_task(create_handler(attr)).result()
                server.register(name, method_name, handler_func)
        
        return cls
    return decorator


def method(name: str):
    """Decorator to mark a method for service registration."""
    def decorator(func):
        func._micro_method = name
        return func
    return decorator


def validate_request(schema: Dict[str, Any]):
    """Decorator to validate request data against a schema."""
    def decorator(func: Handler) -> Handler:
        @wraps(func)
        async def wrapper(request: Request) -> Response:
            # Simple validation (can be extended with jsonschema or pydantic)
            if not _validate_data(request.body, schema):
                return Response(
                    status_code=400,
                    body={"error": "Invalid request data"}
                )
            return await func(request)
        return wrapper
    return decorator


def _validate_data(data: Any, schema: Dict[str, Any]) -> bool:
    """Simple data validation against schema."""
    if not isinstance(data, dict):
        return False
    
    required = schema.get('required', [])
    properties = schema.get('properties', {})
    
    # Check required fields
    for field in required:
        if field not in data:
            return False
    
    # Check field types
    for field, field_schema in properties.items():
        if field in data:
            field_type = field_schema.get('type')
            if field_type == 'string' and not isinstance(data[field], str):
                return False
            elif field_type == 'integer' and not isinstance(data[field], int):
                return False
            elif field_type == 'number' and not isinstance(data[field], (int, float)):
                return False
            elif field_type == 'boolean' and not isinstance(data[field], bool):
                return False
            elif field_type == 'array' and not isinstance(data[field], list):
                return False
            elif field_type == 'object' and not isinstance(data[field], dict):
                return False
    
    return True


def json_response(data: Any, status_code: int = 200, headers: Optional[Dict[str, str]] = None) -> Response:
    """Create a JSON response."""
    return Response(
        status_code=status_code,
        body=data,
        headers=headers or {}
    )


def error_response(message: str, status_code: int = 500, error_code: Optional[str] = None) -> Response:
    """Create an error response."""
    body = {"error": message}
    if error_code:
        body["error_code"] = error_code
    
    return Response(
        status_code=status_code,
        body=body
    )


def success_response(data: Any = None, message: str = "Success") -> Response:
    """Create a success response."""
    body = {"message": message}
    if data is not None:
        body["data"] = data
    
    return Response(
        status_code=200,
        body=body
    )


def extract_request_data(request: Request, *fields: str) -> Dict[str, Any]:
    """Extract specific fields from request body."""
    if not isinstance(request.body, dict):
        return {}
    
    result = {}
    for field in fields:
        if field in request.body:
            result[field] = request.body[field]
    
    return result


def get_request_header(request: Request, header_name: str, default: Optional[str] = None) -> Optional[str]:
    """Get header value from request."""
    return request.headers.get(header_name, default)


def get_client_ip(request: Request) -> str:
    """Get client IP address from request."""
    # Check for forwarded headers first
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    
    # Fallback to remote address (if available)
    return request.headers.get("Remote-Addr", "unknown")


def parse_json_body(request: Request) -> Optional[Dict[str, Any]]:
    """Parse JSON body from request."""
    if isinstance(request.body, dict):
        return request.body
    elif isinstance(request.body, str):
        try:
            return json.loads(request.body)
        except json.JSONDecodeError:
            return None
    return None


def create_request(
    service: str,
    method: str,
    body: Any = None,
    headers: Optional[Dict[str, str]] = None,
    endpoint: Optional[str] = None
) -> Request:
    """Create a request object."""
    return Request(
        service=service,
        method=method,
        endpoint=endpoint or f"/{service}/{method}",
        body=body,
        headers=headers or {}
    )


async def call_handler(
    handler: Handler,
    service: str,
    method: str,
    body: Any = None,
    headers: Optional[Dict[str, str]] = None
) -> Response:
    """Call a handler with a constructed request."""
    request = create_request(service, method, body, headers)
    return await handler(request)


def middleware_chain(*middlewares):
    """Create a middleware chain decorator."""
    def decorator(func: Handler) -> Handler:
        result = func
        for middleware in reversed(middlewares):
            result = middleware(result)
        return result
    return decorator


def rate_limit(max_requests: int = 100, window_seconds: int = 60):
    """Rate limiting decorator for handlers."""
    from .middleware import RateLimitMiddleware
    
    rate_limiter = RateLimitMiddleware(max_requests, window_seconds)
    
    def decorator(func: Handler) -> Handler:
        @wraps(func)
        async def wrapper(request: Request) -> Response:
            return await rate_limiter(func, request)
        return wrapper
    return decorator


def require_auth(auth_func: Callable[[Request], Awaitable[bool]]):
    """Authentication decorator for handlers."""
    def decorator(func: Handler) -> Handler:
        @wraps(func)
        async def wrapper(request: Request) -> Response:
            if not await auth_func(request):
                return error_response("Unauthorized", 401)
            return await func(request)
        return wrapper
    return decorator


def log_requests(logger=None):
    """Request logging decorator for handlers."""
    import logging
    
    if logger is None:
        logger = logging.getLogger(__name__)
    
    def decorator(func: Handler) -> Handler:
        @wraps(func)
        async def wrapper(request: Request) -> Response:
            logger.info(f"Request: {request.service}.{request.method}")
            try:
                response = await func(request)
                logger.info(f"Response: {request.service}.{request.method} - {response.status_code}")
                return response
            except Exception as e:
                logger.error(f"Error: {request.service}.{request.method} - {str(e)}")
                raise
        return wrapper
    return decorator


def timeout(seconds: float):
    """Timeout decorator for handlers."""
    def decorator(func: Handler) -> Handler:
        @wraps(func)
        async def wrapper(request: Request) -> Response:
            try:
                return await asyncio.wait_for(func(request), timeout=seconds)
            except asyncio.TimeoutError:
                return error_response("Request timeout", 408)
        return wrapper
    return decorator