"""RPC client implementation for py-micro."""

import asyncio
import json
import logging
from typing import Any, Dict, Optional, List, Union
from abc import ABC, abstractmethod

from ..client.http_client import HttpClient
from ..client.options import Options as ClientOptions
from ..errors import Error as PyMicroError


class RpcError(PyMicroError):
    """RPC specific error."""
    
    def __init__(self, message: str, code: str = "RPC_ERROR", details: Optional[Dict[str, Any]] = None):
        """Initialize RPC error."""
        super().__init__(message)
        self.code = code
        self.details = details or {}


class RpcTimeoutError(RpcError):
    """RPC timeout error."""
    
    def __init__(self, message: str = "RPC request timeout"):
        """Initialize RPC timeout error."""
        super().__init__(message, "RPC_TIMEOUT")


class RpcConnectionError(RpcError):
    """RPC connection error."""
    
    def __init__(self, message: str = "RPC connection failed"):
        """Initialize RPC connection error."""
        super().__init__(message, "RPC_CONNECTION_ERROR")


class RpcMethodNotFoundError(RpcError):
    """RPC method not found error."""
    
    def __init__(self, service: str, method: str):
        """Initialize RPC method not found error."""
        message = f"Method {service}.{method} not found"
        super().__init__(message, "METHOD_NOT_FOUND")
        self.service = service
        self.method = method


class RpcRequest:
    """RPC request."""
    
    def __init__(self, service: str, method: str, params: Optional[Dict[str, Any]] = None):
        """Initialize RPC request."""
        self.service = service
        self.method = method
        self.params = params or {}
        self.id = None
        self.headers: Dict[str, str] = {}
    
    def with_id(self, request_id: str) -> "RpcRequest":
        """Set request ID."""
        self.id = request_id
        return self
    
    def with_header(self, key: str, value: str) -> "RpcRequest":
        """Add header."""
        self.headers[key] = value
        return self
    
    def with_headers(self, headers: Dict[str, str]) -> "RpcRequest":
        """Add multiple headers."""
        self.headers.update(headers)
        return self
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = {
            "service": self.service,
            "method": self.method,
            "params": self.params
        }
        if self.id:
            data["id"] = self.id
        return data
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict())


class RpcResponse:
    """RPC response."""
    
    def __init__(self, result: Any = None, error: Optional[Dict[str, Any]] = None, request_id: Optional[str] = None):
        """Initialize RPC response."""
        self.result = result
        self.error = error
        self.id = request_id
        self.headers: Dict[str, str] = {}
    
    def is_success(self) -> bool:
        """Check if response is successful."""
        return self.error is None
    
    def is_error(self) -> bool:
        """Check if response has error."""
        return self.error is not None
    
    def get_error_code(self) -> Optional[str]:
        """Get error code."""
        if self.error:
            return self.error.get("code")
        return None
    
    def get_error_message(self) -> Optional[str]:
        """Get error message."""
        if self.error:
            return self.error.get("error") or self.error.get("message")
        return None
    
    def raise_for_error(self) -> None:
        """Raise exception if response has error."""
        if self.error:
            code = self.get_error_code() or "RPC_ERROR"
            message = self.get_error_message() or "Unknown RPC error"
            raise RpcError(message, code, self.error)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RpcResponse":
        """Create response from dictionary."""
        return cls(
            result=data.get("result"),
            error=data.get("error"),
            request_id=data.get("id")
        )
    
    @classmethod
    def from_json(cls, json_str: str) -> "RpcResponse":
        """Create response from JSON string."""
        data = json.loads(json_str)
        return cls.from_dict(data)


class RpcClient(ABC):
    """Abstract RPC client interface."""
    
    @abstractmethod
    async def call(self, service: str, method: str, params: Optional[Dict[str, Any]] = None, **kwargs) -> RpcResponse:
        """Call RPC method."""
        pass
    
    @abstractmethod
    async def call_request(self, request: RpcRequest, **kwargs) -> RpcResponse:
        """Call RPC method with request object."""
        pass
    
    @abstractmethod
    async def get_services(self) -> List[str]:
        """Get available services."""
        pass
    
    @abstractmethod
    async def get_methods(self, service: Optional[str] = None) -> Union[List[str], Dict[str, List[str]]]:
        """Get available methods."""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close client."""
        pass


class HttpRpcClient(RpcClient):
    """HTTP-based RPC client."""
    
    def __init__(self, endpoint: str, options: Optional[ClientOptions] = None):
        """Initialize HTTP RPC client."""
        self._endpoint = endpoint.rstrip("/")
        self._options = options or ClientOptions()
        self._http_client = HttpClient(options)
        self._logger = logging.getLogger(__name__)
    
    async def call(self, service: str, method: str, params: Optional[Dict[str, Any]] = None, **kwargs) -> RpcResponse:
        """Call RPC method."""
        request = RpcRequest(service, method, params)
        return await self.call_request(request, **kwargs)
    
    async def call_request(self, request: RpcRequest, **kwargs) -> RpcResponse:
        """Call RPC method with request object."""
        try:
            # Prepare HTTP request
            url = f"{self._endpoint}/rpc/call"
            headers = {
                "Content-Type": "application/json",
                **request.headers
            }
            
            # Add timeout from kwargs or options
            timeout = kwargs.get("timeout", self._options.timeout)
            
            # Make HTTP request
            response = await self._http_client.post(
                url=url,
                data=request.to_json(),
                headers=headers,
                timeout=timeout
            )
            
            # Parse response
            if response.status_code == 200:
                rpc_response = RpcResponse.from_dict(response.body)
                rpc_response.headers = response.headers
                return rpc_response
            else:
                # Handle HTTP errors
                error_data = response.body if isinstance(response.body, dict) else {"error": str(response.body)}
                return RpcResponse(error=error_data)
                
        except asyncio.TimeoutError:
            raise RpcTimeoutError()
        except Exception as e:
            self._logger.error(f"RPC call error: {e}")
            raise RpcConnectionError(str(e))
    
    async def get_services(self) -> List[str]:
        """Get available services."""
        try:
            url = f"{self._endpoint}/rpc/services"
            response = await self._http_client.get(url)
            
            if response.status_code == 200 and isinstance(response.body, dict):
                return response.body.get("services", [])
            else:
                return []
                
        except Exception as e:
            self._logger.error(f"Failed to get services: {e}")
            return []
    
    async def get_methods(self, service: Optional[str] = None) -> Union[List[str], Dict[str, List[str]]]:
        """Get available methods."""
        try:
            url = f"{self._endpoint}/rpc/methods"
            headers = {}
            if service:
                headers["X-Service"] = service
            
            response = await self._http_client.get(url, headers=headers)
            
            if response.status_code == 200 and isinstance(response.body, dict):
                if service:
                    return response.body.get("methods", [])
                else:
                    return response.body.get("methods", {})
            else:
                return [] if service else {}
                
        except Exception as e:
            self._logger.error(f"Failed to get methods: {e}")
            return [] if service else {}
    
    async def close(self) -> None:
        """Close client."""
        await self._http_client.close()


class RpcClientPool:
    """RPC client pool for load balancing."""
    
    def __init__(self, endpoints: List[str], options: Optional[ClientOptions] = None):
        """Initialize RPC client pool."""
        self._endpoints = endpoints
        self._options = options
        self._clients: List[HttpRpcClient] = []
        self._current_index = 0
        self._logger = logging.getLogger(__name__)
        
        # Create clients
        for endpoint in endpoints:
            client = HttpRpcClient(endpoint, options)
            self._clients.append(client)
    
    def _get_next_client(self) -> HttpRpcClient:
        """Get next client using round-robin."""
        if not self._clients:
            raise RpcConnectionError("No available clients")
        
        client = self._clients[self._current_index]
        self._current_index = (self._current_index + 1) % len(self._clients)
        return client
    
    async def call(self, service: str, method: str, params: Optional[Dict[str, Any]] = None, **kwargs) -> RpcResponse:
        """Call RPC method using load balancing."""
        last_error = None
        
        # Try all clients
        for _ in range(len(self._clients)):
            client = self._get_next_client()
            try:
                return await client.call(service, method, params, **kwargs)
            except (RpcConnectionError, RpcTimeoutError) as e:
                last_error = e
                self._logger.warning(f"Client {client._endpoint} failed: {e}")
                continue
        
        # All clients failed
        if last_error:
            raise last_error
        else:
            raise RpcConnectionError("All clients failed")
    
    async def call_request(self, request: RpcRequest, **kwargs) -> RpcResponse:
        """Call RPC method with request object using load balancing."""
        return await self.call(request.service, request.method, request.params, **kwargs)
    
    async def get_services(self) -> List[str]:
        """Get available services from any client."""
        for client in self._clients:
            try:
                return await client.get_services()
            except Exception as e:
                self._logger.warning(f"Client {client._endpoint} failed to get services: {e}")
                continue
        return []
    
    async def get_methods(self, service: Optional[str] = None) -> Union[List[str], Dict[str, List[str]]]:
        """Get available methods from any client."""
        for client in self._clients:
            try:
                return await client.get_methods(service)
            except Exception as e:
                self._logger.warning(f"Client {client._endpoint} failed to get methods: {e}")
                continue
        return [] if service else {}
    
    async def close(self) -> None:
        """Close all clients."""
        for client in self._clients:
            try:
                await client.close()
            except Exception as e:
                self._logger.warning(f"Failed to close client: {e}")


# Factory functions
def new_rpc_request(service: str, method: str, params: Optional[Dict[str, Any]] = None) -> RpcRequest:
    """Create a new RPC request."""
    return RpcRequest(service, method, params)


def new_rpc_client(endpoint: str, options: Optional[ClientOptions] = None) -> HttpRpcClient:
    """Create a new RPC client."""
    return HttpRpcClient(endpoint, options)


def new_rpc_client_pool(endpoints: List[str], options: Optional[ClientOptions] = None) -> RpcClientPool:
    """Create a new RPC client pool."""
    return RpcClientPool(endpoints, options)