"""RPC request implementation for py-micro.

This module provides RPC request functionality that mirrors
Go-Micro's rpc_request.go implementation.
"""

from typing import Any, Dict, Optional
from .client import Request


class RpcRequest(Request):
    """RPC request implementation.
    
    This mirrors the Go-Micro RPC request functionality and provides
    request encapsulation for RPC calls.
    """
    
    def __init__(
        self,
        service: str,
        method: str,
        endpoint: str,
        body: Any = None,
        headers: Optional[Dict[str, str]] = None,
        content_type: str = "application/json"
    ):
        """Initialize RPC request.
        
        Args:
            service: Service name
            method: Method name
            endpoint: Request endpoint
            body: Request body
            headers: Request headers
            content_type: Content type
        """
        super().__init__(
            service=service,
            method=method,
            endpoint=endpoint,
            body=body,
            headers=headers or {},
            content_type=content_type
        )
    
    def service_name(self) -> str:
        """Get service name.
        
        This mirrors the Go-Micro Service() method.
        
        Returns:
            Service name
        """
        return self.service
    
    def method_name(self) -> str:
        """Get method name.
        
        This mirrors the Go-Micro Method() method.
        
        Returns:
            Method name
        """
        return self.method
    
    def endpoint_name(self) -> str:
        """Get endpoint name.
        
        This mirrors the Go-Micro Endpoint() method.
        
        Returns:
            Endpoint name
        """
        return self.endpoint
    
    def content_type_header(self) -> str:
        """Get content type.
        
        This mirrors the Go-Micro ContentType() method.
        
        Returns:
            Content type
        """
        return self.content_type
    
    def request_body(self) -> Any:
        """Get request body.
        
        This mirrors the Go-Micro Body() method.
        
        Returns:
            Request body
        """
        return self.body
    
    def request_headers(self) -> Dict[str, str]:
        """Get request headers.
        
        This mirrors the Go-Micro Header() method.
        
        Returns:
            Request headers
        """
        return self.headers.copy()
    
    def stream_request(self) -> bool:
        """Check if this is a stream request.
        
        This mirrors the Go-Micro Stream() method.
        
        Returns:
            True if stream request, False otherwise
        """
        # Check if this is a streaming request based on headers or method name
        return (
            self.headers.get('Stream', '').lower() == 'true' or
            self.method.lower().startswith('stream') or
            'stream' in self.headers.get('Content-Type', '').lower()
        )
    
    def set_header(self, key: str, value: str) -> None:
        """Set request header.
        
        Args:
            key: Header key
            value: Header value
        """
        self.headers[key] = value
    
    def get_header(self, key: str) -> Optional[str]:
        """Get request header.
        
        Args:
            key: Header key
            
        Returns:
            Header value or None if not found
        """
        return self.headers.get(key)
    
    def set_body(self, body: Any) -> None:
        """Set request body.
        
        Args:
            body: Request body
        """
        self.body = body
    
    def set_content_type(self, content_type: str) -> None:
        """Set content type.
        
        Args:
            content_type: Content type
        """
        self.content_type = content_type
        self.headers['Content-Type'] = content_type
    
    def clone(self) -> 'RpcRequest':
        """Create a copy of this request.
        
        Returns:
            Cloned request
        """
        return RpcRequest(
            service=self.service,
            method=self.method,
            endpoint=self.endpoint,
            body=self.body,
            headers=self.headers.copy(),
            content_type=self.content_type
        )
    
    def __str__(self) -> str:
        """String representation of the request.
        
        Returns:
            String representation
        """
        return f"RpcRequest(service={self.service}, method={self.method}, endpoint={self.endpoint})"
    
    def __repr__(self) -> str:
        """Detailed string representation of the request.
        
        Returns:
            Detailed string representation
        """
        return (
            f"RpcRequest("
            f"service='{self.service}', "
            f"method='{self.method}', "
            f"endpoint='{self.endpoint}', "
            f"content_type='{self.content_type}', "
            f"headers={self.headers}, "
            f"body={self.body}"
            f")"
        )


# Export list
__all__ = [
    'RpcRequest',
]