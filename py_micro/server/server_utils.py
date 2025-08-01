"""Server utility functions for py-micro."""

from typing import Any, Dict, List, Optional, Tuple, Union
import socket
import asyncio
import json
import time
import hashlib
import uuid
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timezone
import logging
from .server_base import Request, Response


def get_free_port(host: str = "localhost") -> int:
    """Get a free port on the specified host."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        s.listen(1)
        port = s.getsockname()[1]
    return port


def is_port_available(host: str, port: int) -> bool:
    """Check if a port is available on the specified host."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            result = s.connect_ex((host, port))
            return result != 0
    except Exception:
        return False


def parse_address(address: str) -> Tuple[str, int]:
    """Parse address string into host and port."""
    if "://" in address:
        parsed = urlparse(address)
        host = parsed.hostname or "localhost"
        port = parsed.port or 8080
    elif ":" in address:
        host, port_str = address.rsplit(":", 1)
        port = int(port_str)
    else:
        host = address
        port = 8080
    
    return host, port


def format_address(host: str, port: int, scheme: str = "http") -> str:
    """Format host and port into address string."""
    return f"{scheme}://{host}:{port}"


def validate_service_name(service: str) -> bool:
    """Validate service name format."""
    if not service or not isinstance(service, str):
        return False
    
    # Service name should be alphanumeric with dots, hyphens, underscores
    import re
    pattern = r'^[a-zA-Z0-9._-]+$'
    return bool(re.match(pattern, service))


def validate_method_name(method: str) -> bool:
    """Validate method name format."""
    if not method or not isinstance(method, str):
        return False
    
    # Method name should be alphanumeric with underscores
    import re
    pattern = r'^[a-zA-Z0-9_]+$'
    return bool(re.match(pattern, method))


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return str(uuid.uuid4())


def generate_server_id(name: str = None) -> str:
    """Generate a unique server ID."""
    if name:
        # Use name + timestamp + random for uniqueness
        timestamp = str(int(time.time()))
        random_part = str(uuid.uuid4())[:8]
        return f"{name}-{timestamp}-{random_part}"
    else:
        return str(uuid.uuid4())


def create_error_response(
    status_code: int,
    error: str,
    details: Optional[Dict[str, Any]] = None,
    request_id: Optional[str] = None
) -> Response:
    """Create a standardized error response."""
    body = {
        "error": error,
        "status_code": status_code,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    if details:
        body["details"] = details
    
    if request_id:
        body["request_id"] = request_id
    
    headers = {"Content-Type": "application/json"}
    if request_id:
        headers["X-Request-ID"] = request_id
    
    return Response(
        status_code=status_code,
        body=body,
        headers=headers
    )


def create_success_response(
    body: Any = None,
    status_code: int = 200,
    headers: Optional[Dict[str, str]] = None,
    request_id: Optional[str] = None
) -> Response:
    """Create a standardized success response."""
    response_headers = {"Content-Type": "application/json"}
    if headers:
        response_headers.update(headers)
    
    if request_id:
        response_headers["X-Request-ID"] = request_id
    
    return Response(
        status_code=status_code,
        body=body,
        headers=response_headers
    )


def parse_content_type(content_type: str) -> Tuple[str, Dict[str, str]]:
    """Parse content type header into media type and parameters."""
    if not content_type:
        return "application/octet-stream", {}
    
    parts = content_type.split(";")
    media_type = parts[0].strip().lower()
    
    params = {}
    for part in parts[1:]:
        if "=" in part:
            key, value = part.split("=", 1)
            params[key.strip().lower()] = value.strip().strip('"')
    
    return media_type, params


def serialize_json(obj: Any) -> str:
    """Serialize object to JSON string with proper error handling."""
    try:
        return json.dumps(obj, default=str, ensure_ascii=False)
    except (TypeError, ValueError) as e:
        raise ValueError(f"Failed to serialize to JSON: {e}")


def deserialize_json(data: str) -> Any:
    """Deserialize JSON string to object with proper error handling."""
    try:
        return json.loads(data)
    except (TypeError, ValueError) as e:
        raise ValueError(f"Failed to deserialize JSON: {e}")


def calculate_hash(data: Union[str, bytes], algorithm: str = "sha256") -> str:
    """Calculate hash of data using specified algorithm."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    
    hash_func = getattr(hashlib, algorithm, None)
    if not hash_func:
        raise ValueError(f"Unsupported hash algorithm: {algorithm}")
    
    return hash_func(data).hexdigest()


def extract_client_ip(request: Request) -> str:
    """Extract client IP address from request headers."""
    # Check common headers for client IP
    ip_headers = [
        "X-Forwarded-For",
        "X-Real-IP",
        "X-Client-IP",
        "CF-Connecting-IP",  # Cloudflare
        "True-Client-IP",    # Akamai
    ]
    
    for header in ip_headers:
        ip = request.get_header(header)
        if ip:
            # X-Forwarded-For can contain multiple IPs, take the first one
            return ip.split(",")[0].strip()
    
    return "unknown"


def extract_user_agent(request: Request) -> str:
    """Extract user agent from request headers."""
    return request.get_header("User-Agent", "unknown")


def create_health_response(server_name: str = "server", version: str = "latest") -> Response:
    """Create a health check response."""
    body = {
        "status": "ok",
        "server": server_name,
        "version": version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime": time.time()  # This should be calculated from server start time
    }
    
    return Response(
        status_code=200,
        body=body,
        headers={"Content-Type": "application/json"}
    )


def create_metrics_response(metrics: Dict[str, Any]) -> Response:
    """Create a metrics response."""
    body = {
        "metrics": metrics,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    return Response(
        status_code=200,
        body=body,
        headers={"Content-Type": "application/json"}
    )


def validate_request(request: Request) -> Optional[str]:
    """Validate request format and return error message if invalid."""
    if not request.service:
        return "Service name is required"
    
    if not request.method:
        return "Method name is required"
    
    if not validate_service_name(request.service):
        return f"Invalid service name: {request.service}"
    
    if not validate_method_name(request.method):
        return f"Invalid method name: {request.method}"
    
    return None


def sanitize_headers(headers: Dict[str, str]) -> Dict[str, str]:
    """Sanitize headers by removing sensitive information."""
    sensitive_headers = {
        "authorization",
        "cookie",
        "x-api-key",
        "x-auth-token",
        "x-access-token"
    }
    
    sanitized = {}
    for key, value in headers.items():
        if key.lower() in sensitive_headers:
            sanitized[key] = "[REDACTED]"
        else:
            sanitized[key] = value
    
    return sanitized


def format_duration(seconds: float) -> str:
    """Format duration in seconds to human readable string."""
    if seconds < 1:
        return f"{seconds * 1000:.1f}ms"
    elif seconds < 60:
        return f"{seconds:.2f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    else:
        hours = seconds / 3600
        return f"{hours:.1f}h"


def setup_logging(
    level: str = "INFO",
    format_string: Optional[str] = None,
    logger_name: Optional[str] = None
) -> logging.Logger:
    """Setup logging configuration."""
    if not format_string:
        format_string = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format=format_string
    )
    
    logger = logging.getLogger(logger_name or "py-micro")
    return logger


async def wait_for_port(host: str, port: int, timeout: float = 30.0) -> bool:
    """Wait for a port to become available."""
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port),
                timeout=1.0
            )
            writer.close()
            await writer.wait_closed()
            return True
        except (OSError, asyncio.TimeoutError):
            await asyncio.sleep(0.1)
    
    return False


async def graceful_shutdown(server, timeout: float = 30.0) -> None:
    """Gracefully shutdown a server with timeout."""
    try:
        await asyncio.wait_for(server.stop(), timeout=timeout)
    except asyncio.TimeoutError:
        logging.warning(f"Server shutdown timed out after {timeout}s")
    except Exception as e:
        logging.error(f"Error during server shutdown: {e}")


# Export list
__all__ = [
    "get_free_port",
    "is_port_available",
    "parse_address",
    "format_address",
    "validate_service_name",
    "validate_method_name",
    "generate_request_id",
    "generate_server_id",
    "create_error_response",
    "create_success_response",
    "parse_content_type",
    "serialize_json",
    "deserialize_json",
    "calculate_hash",
    "extract_client_ip",
    "extract_user_agent",
    "create_health_response",
    "create_metrics_response",
    "validate_request",
    "sanitize_headers",
    "format_duration",
    "setup_logging",
    "wait_for_port",
    "graceful_shutdown"
]