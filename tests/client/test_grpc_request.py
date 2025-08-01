"""Tests for gRPC request implementation.

This module contains unit tests for the gRPC request functionality,
testing request creation, manipulation, and validation.
"""

import pytest
import grpc
from unittest.mock import Mock
from typing import Any, Dict, List, Tuple

from py_micro.client.grpc_request import (
    GrpcRequest, GrpcStreamRequest, new_grpc_request
)


class TestGrpcRequest:
    """Test cases for GrpcRequest."""
    
    def test_init_minimal(self):
        """Test request initialization with minimal parameters."""
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod"
        )
        
        assert request.service == "test.Service"
        assert request.method == "TestMethod"
        assert request.endpoint == "/test.Service/TestMethod"
        assert request.content_type == "application/json"
        assert request.body is None
        assert request.headers == {}
        assert request.stream is False
        assert request.metadata == []
        assert request.timeout is None
        assert request.compression is None
        assert request.credentials is None
    
    def test_init_full(self):
        """Test request initialization with all parameters."""
        headers = {"custom-header": "value"}
        body = {"key": "value"}
        metadata = [("meta-key", "meta-value")]
        credentials = Mock(spec=grpc.CallCredentials)
        
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            endpoint="/custom/endpoint",
            content_type="application/protobuf",
            body=body,
            headers=headers,
            stream=True,
            metadata=metadata,
            timeout=30.0,
            compression="gzip",
            credentials=credentials
        )
        
        assert request.service == "test.Service"
        assert request.method == "TestMethod"
        assert request.endpoint == "/custom/endpoint"
        assert request.content_type == "application/protobuf"
        assert request.body == body
        assert request.headers == headers
        assert request.stream is True
        assert request.metadata == metadata
        assert request.timeout == 30.0
        assert request.compression == "gzip"
        assert request.credentials == credentials
    
    def test_endpoint_auto_generation(self):
        """Test automatic endpoint generation."""
        request = GrpcRequest(
            service="com.example.UserService",
            method="GetUser"
        )
        
        assert request.endpoint == "/com.example.UserService/GetUser"
    
    def test_set_service(self):
        """Test setting service name."""
        request = GrpcRequest(service="old.Service", method="Method")
        
        request.set_service("new.Service")
        
        assert request.service == "new.Service"
        assert request.endpoint == "/new.Service/Method"
    
    def test_set_method(self):
        """Test setting method name."""
        request = GrpcRequest(service="Service", method="OldMethod")
        
        request.set_method("NewMethod")
        
        assert request.method == "NewMethod"
        assert request.endpoint == "/Service/NewMethod"
    
    def test_set_endpoint(self):
        """Test setting custom endpoint."""
        request = GrpcRequest(service="Service", method="Method")
        
        request.set_endpoint("/custom/endpoint")
        
        assert request.endpoint == "/custom/endpoint"
    
    def test_set_content_type(self):
        """Test setting content type."""
        request = GrpcRequest(service="Service", method="Method")
        
        request.set_content_type("application/protobuf")
        
        assert request.content_type == "application/protobuf"
    
    def test_set_body(self):
        """Test setting request body."""
        request = GrpcRequest(service="Service", method="Method")
        body = {"key": "value"}
        
        request.set_body(body)
        
        assert request.body == body
    
    def test_set_header(self):
        """Test setting individual header."""
        request = GrpcRequest(service="Service", method="Method")
        
        request.set_header("custom-header", "value")
        
        assert request.headers["custom-header"] == "value"
    
    def test_set_headers(self):
        """Test setting multiple headers."""
        request = GrpcRequest(service="Service", method="Method")
        headers = {"header1": "value1", "header2": "value2"}
        
        request.set_headers(headers)
        
        assert request.headers == headers
    
    def test_get_header(self):
        """Test getting header value."""
        headers = {"custom-header": "value"}
        request = GrpcRequest(service="Service", method="Method", headers=headers)
        
        assert request.get_header("custom-header") == "value"
        assert request.get_header("non-existent") is None
        assert request.get_header("non-existent", "default") == "default"
    
    def test_add_metadata(self):
        """Test adding metadata."""
        request = GrpcRequest(service="Service", method="Method")
        
        request.add_metadata("key1", "value1")
        request.add_metadata("key2", "value2")
        
        assert ("key1", "value1") in request.metadata
        assert ("key2", "value2") in request.metadata
        assert len(request.metadata) == 2
    
    def test_set_metadata(self):
        """Test setting metadata list."""
        request = GrpcRequest(service="Service", method="Method")
        metadata = [("key1", "value1"), ("key2", "value2")]
        
        request.set_metadata(metadata)
        
        assert request.metadata == metadata
    
    def test_get_metadata(self):
        """Test getting metadata value."""
        metadata = [("key1", "value1"), ("key2", "value2")]
        request = GrpcRequest(service="Service", method="Method", metadata=metadata)
        
        assert request.get_metadata("key1") == "value1"
        assert request.get_metadata("key2") == "value2"
        assert request.get_metadata("non-existent") is None
        assert request.get_metadata("non-existent", "default") == "default"
    
    def test_set_timeout(self):
        """Test setting timeout."""
        request = GrpcRequest(service="Service", method="Method")
        
        request.set_timeout(30.0)
        
        assert request.timeout == 30.0
    
    def test_set_compression(self):
        """Test setting compression."""
        request = GrpcRequest(service="Service", method="Method")
        
        request.set_compression("gzip")
        
        assert request.compression == "gzip"
    
    def test_set_credentials(self):
        """Test setting credentials."""
        request = GrpcRequest(service="Service", method="Method")
        credentials = Mock(spec=grpc.CallCredentials)
        
        request.set_credentials(credentials)
        
        assert request.credentials == credentials
    
    def test_set_stream(self):
        """Test setting stream flag."""
        request = GrpcRequest(service="Service", method="Method")
        
        request.set_stream(True)
        
        assert request.stream is True
    
    def test_clone(self):
        """Test cloning request."""
        original = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            body={"key": "value"},
            headers={"header": "value"},
            metadata=[("meta", "value")],
            timeout=30.0,
            compression="gzip"
        )
        
        cloned = original.clone()
        
        # Should be equal but different objects
        assert cloned.service == original.service
        assert cloned.method == original.method
        assert cloned.body == original.body
        assert cloned.headers == original.headers
        assert cloned.metadata == original.metadata
        assert cloned.timeout == original.timeout
        assert cloned.compression == original.compression
        
        # Should be different objects
        assert cloned is not original
        assert cloned.headers is not original.headers
        assert cloned.metadata is not original.metadata
    
    def test_clone_with_overrides(self):
        """Test cloning request with overrides."""
        original = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            body={"key": "value"}
        )
        
        cloned = original.clone(
            method="NewMethod",
            body={"new_key": "new_value"},
            timeout=60.0
        )
        
        # Original should be unchanged
        assert original.method == "TestMethod"
        assert original.body == {"key": "value"}
        assert original.timeout is None
        
        # Cloned should have overrides
        assert cloned.service == "test.Service"  # Unchanged
        assert cloned.method == "NewMethod"  # Changed
        assert cloned.body == {"new_key": "new_value"}  # Changed
        assert cloned.timeout == 60.0  # Changed
    
    def test_to_dict(self):
        """Test converting request to dictionary."""
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            body={"key": "value"},
            headers={"header": "value"},
            timeout=30.0
        )
        
        request_dict = request.to_dict()
        
        assert request_dict["service"] == "test.Service"
        assert request_dict["method"] == "TestMethod"
        assert request_dict["endpoint"] == "/test.Service/TestMethod"
        assert request_dict["body"] == {"key": "value"}
        assert request_dict["headers"] == {"header": "value"}
        assert request_dict["timeout"] == 30.0
    
    def test_from_dict(self):
        """Test creating request from dictionary."""
        request_dict = {
            "service": "test.Service",
            "method": "TestMethod",
            "body": {"key": "value"},
            "headers": {"header": "value"},
            "timeout": 30.0,
            "compression": "gzip"
        }
        
        request = GrpcRequest.from_dict(request_dict)
        
        assert request.service == "test.Service"
        assert request.method == "TestMethod"
        assert request.body == {"key": "value"}
        assert request.headers == {"header": "value"}
        assert request.timeout == 30.0
        assert request.compression == "gzip"
    
    def test_str_representation(self):
        """Test string representation."""
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod"
        )
        
        str_repr = str(request)
        
        assert "test.Service" in str_repr
        assert "TestMethod" in str_repr
        assert "/test.Service/TestMethod" in str_repr
    
    def test_repr_representation(self):
        """Test repr representation."""
        request = GrpcRequest(
            service="test.Service",
            method="TestMethod"
        )
        
        repr_str = repr(request)
        
        assert "GrpcRequest" in repr_str
        assert "test.Service" in repr_str
        assert "TestMethod" in repr_str


class TestGrpcStreamRequest:
    """Test cases for GrpcStreamRequest."""
    
    def test_init(self):
        """Test stream request initialization."""
        request = GrpcStreamRequest(
            service="test.Service",
            method="StreamMethod"
        )
        
        assert request.service == "test.Service"
        assert request.method == "StreamMethod"
        assert request.stream is True  # Should be automatically set
    
    def test_init_with_stream_false(self):
        """Test stream request with stream=False (should be overridden)."""
        request = GrpcStreamRequest(
            service="test.Service",
            method="StreamMethod",
            stream=False
        )
        
        assert request.stream is True  # Should be forced to True
    
    def test_set_stream_false(self):
        """Test that stream cannot be set to False."""
        request = GrpcStreamRequest(
            service="test.Service",
            method="StreamMethod"
        )
        
        request.set_stream(False)
        
        assert request.stream is True  # Should remain True
    
    def test_clone_preserves_stream(self):
        """Test that cloning preserves stream=True."""
        original = GrpcStreamRequest(
            service="test.Service",
            method="StreamMethod"
        )
        
        cloned = original.clone()
        
        assert isinstance(cloned, GrpcStreamRequest)
        assert cloned.stream is True
    
    def test_from_dict_creates_stream_request(self):
        """Test creating stream request from dict."""
        request_dict = {
            "service": "test.Service",
            "method": "StreamMethod",
            "stream": True
        }
        
        request = GrpcStreamRequest.from_dict(request_dict)
        
        assert isinstance(request, GrpcStreamRequest)
        assert request.stream is True


class TestNewGrpcRequest:
    """Test cases for new_grpc_request factory function."""
    
    def test_create_regular_request(self):
        """Test creating regular request."""
        request = new_grpc_request(
            service="test.Service",
            method="TestMethod"
        )
        
        assert isinstance(request, GrpcRequest)
        assert not isinstance(request, GrpcStreamRequest)
        assert request.service == "test.Service"
        assert request.method == "TestMethod"
        assert request.stream is False
    
    def test_create_stream_request(self):
        """Test creating stream request."""
        request = new_grpc_request(
            service="test.Service",
            method="StreamMethod",
            stream=True
        )
        
        assert isinstance(request, GrpcStreamRequest)
        assert request.service == "test.Service"
        assert request.method == "StreamMethod"
        assert request.stream is True
    
    def test_create_with_all_params(self):
        """Test creating request with all parameters."""
        request = new_grpc_request(
            service="test.Service",
            method="TestMethod",
            body={"key": "value"},
            headers={"header": "value"},
            timeout=30.0,
            compression="gzip"
        )
        
        assert isinstance(request, GrpcRequest)
        assert request.service == "test.Service"
        assert request.method == "TestMethod"
        assert request.body == {"key": "value"}
        assert request.headers == {"header": "value"}
        assert request.timeout == 30.0
        assert request.compression == "gzip"


class TestGrpcRequestValidation:
    """Test cases for request validation."""
    
    def test_empty_service_name(self):
        """Test validation with empty service name."""
        with pytest.raises(ValueError, match="Service name cannot be empty"):
            GrpcRequest(service="", method="Method")
    
    def test_empty_method_name(self):
        """Test validation with empty method name."""
        with pytest.raises(ValueError, match="Method name cannot be empty"):
            GrpcRequest(service="Service", method="")
    
    def test_none_service_name(self):
        """Test validation with None service name."""
        with pytest.raises(ValueError, match="Service name cannot be empty"):
            GrpcRequest(service=None, method="Method")
    
    def test_none_method_name(self):
        """Test validation with None method name."""
        with pytest.raises(ValueError, match="Method name cannot be empty"):
            GrpcRequest(service="Service", method=None)
    
    def test_invalid_timeout(self):
        """Test validation with invalid timeout."""
        with pytest.raises(ValueError, match="Timeout must be positive"):
            GrpcRequest(service="Service", method="Method", timeout=-1.0)
        
        with pytest.raises(ValueError, match="Timeout must be positive"):
            GrpcRequest(service="Service", method="Method", timeout=0.0)
    
    def test_invalid_metadata_format(self):
        """Test validation with invalid metadata format."""
        with pytest.raises(ValueError, match="Metadata must be a list of tuples"):
            GrpcRequest(
                service="Service",
                method="Method",
                metadata=["invalid"]  # Should be list of tuples
            )
        
        with pytest.raises(ValueError, match="Metadata must be a list of tuples"):
            GrpcRequest(
                service="Service",
                method="Method",
                metadata=[("key",)]  # Tuple must have 2 elements
            )


class TestGrpcRequestIntegration:
    """Integration tests for gRPC request functionality."""
    
    def test_request_lifecycle(self):
        """Test complete request lifecycle."""
        # Create request
        request = new_grpc_request(
            service="user.UserService",
            method="GetUser"
        )
        
        # Modify request
        request.set_body({"user_id": 123})
        request.set_header("authorization", "Bearer token")
        request.add_metadata("trace-id", "abc123")
        request.set_timeout(30.0)
        
        # Clone with modifications
        cloned = request.clone(
            method="UpdateUser",
            body={"user_id": 123, "name": "John"}
        )
        
        # Verify original unchanged
        assert request.method == "GetUser"
        assert request.body == {"user_id": 123}
        
        # Verify clone modified
        assert cloned.method == "UpdateUser"
        assert cloned.body == {"user_id": 123, "name": "John"}
        assert cloned.get_header("authorization") == "Bearer token"
        assert cloned.get_metadata("trace-id") == "abc123"
        assert cloned.timeout == 30.0
    
    def test_serialization_roundtrip(self):
        """Test request serialization and deserialization."""
        original = GrpcRequest(
            service="test.Service",
            method="TestMethod",
            body={"key": "value"},
            headers={"header": "value"},
            metadata=[("meta", "value")],
            timeout=30.0
        )
        
        # Convert to dict and back
        request_dict = original.to_dict()
        restored = GrpcRequest.from_dict(request_dict)
        
        # Verify equality
        assert restored.service == original.service
        assert restored.method == original.method
        assert restored.body == original.body
        assert restored.headers == original.headers
        assert restored.timeout == original.timeout


if __name__ == "__main__":
    pytest.main([__file__])