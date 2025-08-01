"""RPC response implementation for py-micro.

This module provides RPC response functionality that mirrors
Go-Micro's rpc_response.go implementation.
"""

from typing import Any, Dict, Optional
from .client import Response


class RpcResponse(Response):
    """RPC response implementation.
    
    This mirrors the Go-Micro RPC response functionality and provides
    response encapsulation for RPC calls.
    """
    
    def __init__(
        self,
        status_code: int = 200,
        headers: Optional[Dict[str, str]] = None,
        body: Any = None,
        error: Optional[str] = None
    ):
        """Initialize RPC response.
        
        Args:
            status_code: HTTP status code
            headers: Response headers
            body: Response body
            error: Error message if any
        """
        super().__init__(
            status_code=status_code,
            headers=headers or {},
            body=body
        )
        self._error = error
    
    def response_headers(self) -> Dict[str, str]:
        """Get response headers.
        
        This mirrors the Go-Micro Header() method.
        
        Returns:
            Response headers
        """
        return self.headers.copy()
    
    def response_body(self) -> Any:
        """Get response body.
        
        This mirrors the Go-Micro Read() method.
        
        Returns:
            Response body
        """
        return self.body
    
    def response_error(self) -> Optional[str]:
        """Get response error.
        
        Returns:
            Error message or None if no error
        """
        return self._error
    
    def is_success(self) -> bool:
        """Check if response is successful.
        
        Returns:
            True if successful (status code 2xx), False otherwise
        """
        return 200 <= self.status_code < 300
    
    def is_error(self) -> bool:
        """Check if response has an error.
        
        Returns:
            True if error, False otherwise
        """
        return self.status_code >= 400 or self._error is not None
    
    def get_header(self, key: str) -> Optional[str]:
        """Get response header.
        
        Args:
            key: Header key
            
        Returns:
            Header value or None if not found
        """
        return self.headers.get(key)
    
    def set_header(self, key: str, value: str) -> None:
        """Set response header.
        
        Args:
            key: Header key
            value: Header value
        """
        self.headers[key] = value
    
    def set_body(self, body: Any) -> None:
        """Set response body.
        
        Args:
            body: Response body
        """
        self.body = body
    
    def set_error(self, error: str) -> None:
        """Set response error.
        
        Args:
            error: Error message
        """
        self._error = error
        if self.status_code < 400:
            self.status_code = 500
    
    def content_type(self) -> Optional[str]:
        """Get content type from headers.
        
        Returns:
            Content type or None if not set
        """
        return self.headers.get('Content-Type')
    
    def content_length(self) -> Optional[int]:
        """Get content length from headers.
        
        Returns:
            Content length or None if not set
        """
        length_str = self.headers.get('Content-Length')
        if length_str:
            try:
                return int(length_str)
            except ValueError:
                pass
        return None
    
    def clone(self) -> 'RpcResponse':
        """Create a copy of this response.
        
        Returns:
            Cloned response
        """
        return RpcResponse(
            status_code=self.status_code,
            headers=self.headers.copy(),
            body=self.body,
            error=self._error
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert response to dictionary.
        
        Returns:
            Response as dictionary
        """
        result = {
            'status_code': self.status_code,
            'headers': self.headers,
            'body': self.body
        }
        
        if self._error:
            result['error'] = self._error
        
        return result
    
    def __str__(self) -> str:
        """String representation of the response.
        
        Returns:
            String representation
        """
        error_part = f", error={self._error}" if self._error else ""
        return f"RpcResponse(status_code={self.status_code}{error_part})"
    
    def __repr__(self) -> str:
        """Detailed string representation of the response.
        
        Returns:
            Detailed string representation
        """
        return (
            f"RpcResponse("
            f"status_code={self.status_code}, "
            f"headers={self.headers}, "
            f"body={self.body}, "
            f"error={self._error}"
            f")"
        )


class RpcErrorResponse(RpcResponse):
    """RPC error response implementation.
    
    This provides a specialized response for RPC errors.
    """
    
    def __init__(
        self,
        error_message: str,
        error_code: int = -32603,
        status_code: int = 500,
        headers: Optional[Dict[str, str]] = None,
        error_data: Any = None
    ):
        """Initialize RPC error response.
        
        Args:
            error_message: Error message
            error_code: RPC error code (JSON-RPC 2.0 standard)
            status_code: HTTP status code
            headers: Response headers
            error_data: Additional error data
        """
        error_body = {
            "error": error_message,
            "code": error_code
        }
        
        if error_data is not None:
            error_body["data"] = error_data
        
        super().__init__(
            status_code=status_code,
            headers=headers,
            body=error_body,
            error=error_message
        )
        
        self.error_code = error_code
        self.error_data = error_data
    
    def get_error_code(self) -> int:
        """Get RPC error code.
        
        Returns:
            RPC error code
        """
        return self.error_code
    
    def get_error_data(self) -> Any:
        """Get additional error data.
        
        Returns:
            Error data or None
        """
        return self.error_data


# Common RPC error codes (JSON-RPC 2.0 standard)
RPC_ERROR_CODES = {
    'PARSE_ERROR': -32700,
    'INVALID_REQUEST': -32600,
    'METHOD_NOT_FOUND': -32601,
    'INVALID_PARAMS': -32602,
    'INTERNAL_ERROR': -32603,
    'SERVER_ERROR_START': -32099,
    'SERVER_ERROR_END': -32000,
}


# Export list
__all__ = [
    'RpcResponse',
    'RpcErrorResponse',
    'RPC_ERROR_CODES',
]