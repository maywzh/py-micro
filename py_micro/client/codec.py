"""RPC codec implementation for py-micro.

This module provides RPC encoding and decoding functionality that mirrors
Go-Micro's rpc_codec.go implementation.
"""

import json
from typing import Any, Dict, Optional, Union
from abc import ABC, abstractmethod


class Codec(ABC):
    """Abstract codec interface.
    
    This mirrors the Go-Micro codec interface.
    """
    
    @abstractmethod
    def encode(self, data: Any) -> bytes:
        """Encode data to bytes.
        
        Args:
            data: Data to encode
            
        Returns:
            Encoded bytes
        """
        pass
    
    @abstractmethod
    def decode(self, data: bytes) -> Any:
        """Decode bytes to data.
        
        Args:
            data: Bytes to decode
            
        Returns:
            Decoded data
        """
        pass
    
    @abstractmethod
    def content_type(self) -> str:
        """Get content type.
        
        Returns:
            Content type string
        """
        pass


class JsonCodec(Codec):
    """JSON codec implementation.
    
    This provides JSON encoding/decoding functionality.
    """
    
    def encode(self, data: Any) -> bytes:
        """Encode data to JSON bytes.
        
        Args:
            data: Data to encode
            
        Returns:
            JSON encoded bytes
        """
        if data is None:
            return b''
        
        try:
            json_str = json.dumps(data, ensure_ascii=False)
            return json_str.encode('utf-8')
        except (TypeError, ValueError) as e:
            raise ValueError(f"Failed to encode JSON: {e}")
    
    def decode(self, data: bytes) -> Any:
        """Decode JSON bytes to data.
        
        Args:
            data: JSON bytes to decode
            
        Returns:
            Decoded data
        """
        if not data:
            return None
        
        try:
            json_str = data.decode('utf-8')
            return json.loads(json_str)
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(f"Failed to decode JSON: {e}")
    
    def content_type(self) -> str:
        """Get content type.
        
        Returns:
            JSON content type
        """
        return "application/json"


class BytesCodec(Codec):
    """Bytes codec implementation.
    
    This provides raw bytes encoding/decoding functionality.
    """
    
    def encode(self, data: Any) -> bytes:
        """Encode data to bytes.
        
        Args:
            data: Data to encode
            
        Returns:
            Encoded bytes
        """
        if data is None:
            return b''
        
        if isinstance(data, bytes):
            return data
        elif isinstance(data, str):
            return data.encode('utf-8')
        else:
            return str(data).encode('utf-8')
    
    def decode(self, data: bytes) -> bytes:
        """Decode bytes (no-op for bytes codec).
        
        Args:
            data: Bytes to decode
            
        Returns:
            Original bytes
        """
        return data
    
    def content_type(self) -> str:
        """Get content type.
        
        Returns:
            Bytes content type
        """
        return "application/octet-stream"


class RpcCodec:
    """RPC codec implementation.
    
    This mirrors the Go-Micro RPC codec functionality and provides
    encoding/decoding for RPC messages.
    """
    
    def __init__(self, content_type: str = "application/json"):
        """Initialize RPC codec.
        
        Args:
            content_type: Content type for encoding/decoding
        """
        self._content_type = content_type
        self._codec = self._get_codec(content_type)
    
    def _get_codec(self, content_type: str) -> Codec:
        """Get codec for content type.
        
        Args:
            content_type: Content type
            
        Returns:
            Codec instance
        """
        if content_type == "application/json":
            return JsonCodec()
        elif content_type == "application/octet-stream":
            return BytesCodec()
        else:
            # Default to JSON
            return JsonCodec()
    
    def encode(self, request) -> bytes:
        """Encode request to bytes.
        
        Args:
            request: Request object to encode
            
        Returns:
            Encoded request bytes
        """
        # Extract request data
        if hasattr(request, 'body'):
            data = request.body
        else:
            data = request
        
        return self._codec.encode(data)
    
    def decode(self, response) -> None:
        """Decode response from bytes.
        
        Args:
            response: Response object to decode into
        """
        if hasattr(response, 'body') and isinstance(response.body, bytes):
            # Decode response body
            decoded_data = self._codec.decode(response.body)
            response.body = decoded_data
    
    def content_type(self) -> str:
        """Get content type.
        
        Returns:
            Content type string
        """
        return self._content_type


class JsonRpcCodec(RpcCodec):
    """JSON-RPC 2.0 codec implementation.
    
    This provides JSON-RPC 2.0 specific encoding/decoding.
    """
    
    def __init__(self):
        """Initialize JSON-RPC codec."""
        super().__init__("application/json")
        self._request_id = 0
    
    def _next_request_id(self) -> int:
        """Get next request ID.
        
        Returns:
            Next request ID
        """
        self._request_id += 1
        return self._request_id
    
    def encode(self, request) -> bytes:
        """Encode request to JSON-RPC 2.0 format.
        
        Args:
            request: Request object to encode
            
        Returns:
            JSON-RPC encoded bytes
        """
        # Build JSON-RPC 2.0 request
        rpc_request = {
            "jsonrpc": "2.0",
            "id": self._next_request_id()
        }
        
        # Set method
        if hasattr(request, 'service') and hasattr(request, 'method'):
            rpc_request["method"] = f"{request.service}.{request.method}"
        elif hasattr(request, 'endpoint'):
            rpc_request["method"] = request.endpoint
        else:
            rpc_request["method"] = "unknown"
        
        # Set params
        if hasattr(request, 'body') and request.body is not None:
            rpc_request["params"] = request.body
        
        return self._codec.encode(rpc_request)
    
    def decode(self, response) -> None:
        """Decode JSON-RPC 2.0 response.
        
        Args:
            response: Response object to decode into
        """
        if not hasattr(response, 'body') or not isinstance(response.body, bytes):
            return
        
        try:
            # Decode JSON
            data = self._codec.decode(response.body)
            
            # Check if it's a JSON-RPC response
            if isinstance(data, dict) and "jsonrpc" in data:
                if "error" in data:
                    # Error response
                    error = data["error"]
                    response.body = {
                        "error": error.get("message", "Unknown error"),
                        "code": error.get("code", -1),
                        "data": error.get("data")
                    }
                    response.status_code = 500
                else:
                    # Success response
                    response.body = data.get("result")
                    response.status_code = 200
            else:
                # Non-JSON-RPC response
                response.body = data
        
        except Exception:
            # Keep original body if decoding fails
            pass


# Default codecs registry
DEFAULT_CODECS = {
    "application/json": JsonCodec,
    "application/octet-stream": BytesCodec,
}


# Export list
__all__ = [
    'Codec',
    'JsonCodec',
    'BytesCodec',
    'RpcCodec',
    'JsonRpcCodec',
    'DEFAULT_CODECS',
]