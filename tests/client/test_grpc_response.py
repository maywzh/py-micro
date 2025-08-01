"""Tests for gRPC response implementation.

This module contains unit tests for the gRPC response functionality,
testing response creation, manipulation, and validation.
"""

import pytest
import grpc
from unittest.mock import Mock
from typing import Any, Dict, List, Tuple

from py_micro.client.grpc_response import (
    GrpcResponse, GrpcErrorResponse, GrpcStreamResponse
)


class TestGrpcResponse:
    """Test cases for GrpcResponse."""
    
    def test_init_minimal(self):
        """Test response initialization with minimal parameters."""
        response = GrpcResponse(
            status_code=200,
            body={"result": "success"}
        )
        
        assert response.status_code == 200
        assert response.body == {"result": "success"}
        assert response.headers == {}
        assert response.error is None
        assert response.metadata == []
        assert response.trailing_metadata == []
        assert response.grpc_status_code is None
        assert response.grpc_message is None
        assert response.grpc_details == []
    
    def test_init_full(self):
        """Test response initialization with all parameters."""
        headers = {"content-type": "application/json"}
        metadata = [("response-id", "123")]
        trailing_metadata = [("timing", "100ms")]
        grpc_details = ["detail1", "detail2"]
        error = Exception("Test error")
        
        response = GrpcResponse(
            status_code=500,
            headers=headers,
            body={"error": "failed"},
            error=error,
            metadata=metadata,
            trailing_metadata=trailing_metadata,
            grpc_status_code=grpc.StatusCode.INTERNAL,
            grpc_message="Internal error",
            grpc_details=grpc_details
        )
        
        assert response.status_code == 500
        assert response.headers == headers
        assert response.body == {"error": "failed"}
        assert response.error == error
        assert response.metadata == metadata
        assert response.trailing_metadata == trailing_metadata
        assert response.grpc_status_code == grpc.StatusCode.INTERNAL
        assert response.grpc_message == "Internal error"
        assert response.grpc_details == grpc_details
    
    def test_is_success_true(self):
        """Test is_success returns True for successful responses."""
        response = GrpcResponse(status_code=200, body={"result": "ok"})
        assert response.is_success() is True
        
        response = GrpcResponse(status_code=201, body={"created": True})
        assert response.is_success() is True
        
        response = GrpcResponse(status_code=299, body={"data": "test"})
        assert response.is_success() is True
    
    def test_is_success_false(self):
        """Test is_success returns False for error responses."""
        response = GrpcResponse(status_code=400, body={"error": "bad request"})
        assert response.is_success() is False
        
        response = GrpcResponse(status_code=500, body={"error": "internal error"})
        assert response.is_success() is False
        
        response = GrpcResponse(status_code=404, body={"error": "not found"})
        assert response.is_success() is False
    
    def test_is_error_true(self):
        """Test is_error returns True for error responses."""
        response = GrpcResponse(status_code=400, body={"error": "bad request"})
        assert response.is_error() is True
        
        response = GrpcResponse(status_code=500, error=Exception("error"))
        assert response.is_error() is True
    
    def test_is_error_false(self):
        """Test is_error returns False for successful responses."""
        response = GrpcResponse(status_code=200, body={"result": "ok"})
        assert response.is_error() is False
        
        response = GrpcResponse(status_code=201, body={"created": True})
        assert response.is_error() is False
    
    def test_get_header(self):
        """Test getting header values."""
        headers = {"content-type": "application/json", "custom-header": "value"}
        response = GrpcResponse(status_code=200, headers=headers, body={})
        
        assert response.get_header("content-type") == "application/json"
        assert response.get_header("custom-header") == "value"
        assert response.get_header("non-existent") is None
        assert response.get_header("non-existent", "default") == "default"
    
    def test_get_metadata(self):
        """Test getting metadata values."""
        metadata = [("key1", "value1"), ("key2", "value2")]
        response = GrpcResponse(status_code=200, metadata=metadata, body={})
        
        assert response.get_metadata("key1") == "value1"
        assert response.get_metadata("key2") == "value2"
        assert response.get_metadata("non-existent") is None
        assert response.get_metadata("non-existent", "default") == "default"
    
    def test_get_trailing_metadata(self):
        """Test getting trailing metadata values."""
        trailing_metadata = [("timing", "100ms"), ("server", "grpc-server")]
        response = GrpcResponse(
            status_code=200,
            trailing_metadata=trailing_metadata,
            body={}
        )
        
        assert response.get_trailing_metadata("timing") == "100ms"
        assert response.get_trailing_metadata("server") == "grpc-server"
        assert response.get_trailing_metadata("non-existent") is None
        assert response.get_trailing_metadata("non-existent", "default") == "default"
    
    def test_clone(self):
        """Test cloning response."""
        original = GrpcResponse(
            status_code=200,
            headers={"header": "value"},
            body={"data": "test"},
            metadata=[("meta", "value")],
            grpc_status_code=grpc.StatusCode.OK,
            grpc_message="Success"
        )
        
        cloned = original.clone()
        
        # Should be equal but different objects
        assert cloned.status_code == original.status_code
        assert cloned.headers == original.headers
        assert cloned.body == original.body
        assert cloned.metadata == original.metadata
        assert cloned.grpc_status_code == original.grpc_status_code
        assert cloned.grpc_message == original.grpc_message
        
        # Should be different objects
        assert cloned is not original
        assert cloned.headers is not original.headers
        assert cloned.metadata is not original.metadata
    
    def test_clone_with_overrides(self):
        """Test cloning response with overrides."""
        original = GrpcResponse(
            status_code=200,
            body={"data": "original"},
            headers={"header": "original"}
        )
        
        cloned = original.clone(
            status_code=201,
            body={"data": "modified"},
            headers={"header": "modified", "new-header": "new"}
        )
        
        # Original should be unchanged
        assert original.status_code == 200
        assert original.body == {"data": "original"}
        assert original.headers == {"header": "original"}
        
        # Cloned should have overrides
        assert cloned.status_code == 201
        assert cloned.body == {"data": "modified"}
        assert cloned.headers == {"header": "modified", "new-header": "new"}
    
    def test_to_dict(self):
        """Test converting response to dictionary."""
        response = GrpcResponse(
            status_code=200,
            headers={"content-type": "application/json"},
            body={"result": "success"},
            metadata=[("trace-id", "123")],
            grpc_status_code=grpc.StatusCode.OK
        )
        
        response_dict = response.to_dict()
        
        assert response_dict["status_code"] == 200
        assert response_dict["headers"] == {"content-type": "application/json"}
        assert response_dict["body"] == {"result": "success"}
        assert response_dict["metadata"] == [("trace-id", "123")]
        assert "grpc_status_code" in response_dict
    
    def test_from_dict(self):
        """Test creating response from dictionary."""
        response_dict = {
            "status_code": 200,
            "headers": {"content-type": "application/json"},
            "body": {"result": "success"},
            "metadata": [("trace-id", "123")],
            "grpc_message": "OK"
        }
        
        response = GrpcResponse.from_dict(response_dict)
        
        assert response.status_code == 200
        assert response.headers == {"content-type": "application/json"}
        assert response.body == {"result": "success"}
        assert response.metadata == [("trace-id", "123")]
        assert response.grpc_message == "OK"
    
    def test_str_representation(self):
        """Test string representation."""
        response = GrpcResponse(
            status_code=200,
            body={"result": "success"}
        )
        
        str_repr = str(response)
        
        assert "200" in str_repr
        assert "success" in str_repr or "result" in str_repr
    
    def test_repr_representation(self):
        """Test repr representation."""
        response = GrpcResponse(
            status_code=200,
            body={"result": "success"}
        )
        
        repr_str = repr(response)
        
        assert "GrpcResponse" in repr_str
        assert "200" in repr_str


class TestGrpcErrorResponse:
    """Test cases for GrpcErrorResponse."""
    
    def test_init_minimal(self):
        """Test error response initialization with minimal parameters."""
        error = Exception("Test error")
        response = GrpcErrorResponse(error=error)
        
        assert response.error == error
        assert response.status_code == 500  # Default error status
        assert response.body is None
        assert response.grpc_status_code == grpc.StatusCode.UNKNOWN
        assert response.grpc_message == "Test error"
    
    def test_init_with_grpc_error(self):
        """Test error response with gRPC-specific error."""
        error = Exception("Not found")
        response = GrpcErrorResponse(
            error=error,
            status_code=404,
            grpc_status_code=grpc.StatusCode.NOT_FOUND,
            grpc_message="Resource not found"
        )
        
        assert response.error == error
        assert response.status_code == 404
        assert response.grpc_status_code == grpc.StatusCode.NOT_FOUND
        assert response.grpc_message == "Resource not found"
    
    def test_is_error_always_true(self):
        """Test that error response always returns True for is_error."""
        error = Exception("Test error")
        response = GrpcErrorResponse(error=error, status_code=200)  # Even with 200
        
        assert response.is_error() is True
        assert response.is_success() is False
    
    def test_from_grpc_error(self):
        """Test creating error response from gRPC error."""
        # Mock gRPC RpcError
        grpc_error = Mock(spec=grpc.RpcError)
        grpc_error.code.return_value = grpc.StatusCode.PERMISSION_DENIED
        grpc_error.details.return_value = "Access denied"
        
        response = GrpcErrorResponse.from_grpc_error(grpc_error)
        
        assert response.error == grpc_error
        assert response.status_code == 403  # Mapped from PERMISSION_DENIED
        assert response.grpc_status_code == grpc.StatusCode.PERMISSION_DENIED
        assert response.grpc_message == "Access denied"
    
    def test_from_exception(self):
        """Test creating error response from generic exception."""
        error = ValueError("Invalid input")
        response = GrpcErrorResponse.from_exception(error)
        
        assert response.error == error
        assert response.status_code == 500
        assert response.grpc_status_code == grpc.StatusCode.UNKNOWN
        assert response.grpc_message == "Invalid input"
    
    def test_clone_preserves_error(self):
        """Test that cloning preserves error response type."""
        error = Exception("Test error")
        original = GrpcErrorResponse(error=error)
        
        cloned = original.clone()
        
        assert isinstance(cloned, GrpcErrorResponse)
        assert cloned.error == error
        assert cloned.is_error() is True


class TestGrpcStreamResponse:
    """Test cases for GrpcStreamResponse."""
    
    def test_init(self):
        """Test stream response initialization."""
        def mock_stream():
            yield {"chunk": 1}
            yield {"chunk": 2}
        
        response = GrpcStreamResponse(
            status_code=200,
            stream=mock_stream()
        )
        
        assert response.status_code == 200
        assert response.stream is not None
        assert response.body is None  # Stream responses don't have body
    
    def test_init_with_body_ignored(self):
        """Test that body is ignored for stream responses."""
        def mock_stream():
            yield {"chunk": 1}
        
        response = GrpcStreamResponse(
            status_code=200,
            body={"ignored": "data"},  # Should be ignored
            stream=mock_stream()
        )
        
        assert response.body is None
        assert response.stream is not None
    
    def test_iterate_stream(self):
        """Test iterating over stream response."""
        def mock_stream():
            yield {"chunk": 1}
            yield {"chunk": 2}
            yield {"chunk": 3}
        
        response = GrpcStreamResponse(
            status_code=200,
            stream=mock_stream()
        )
        
        chunks = list(response.stream)
        
        assert len(chunks) == 3
        assert chunks[0] == {"chunk": 1}
        assert chunks[1] == {"chunk": 2}
        assert chunks[2] == {"chunk": 3}
    
    def test_clone_preserves_stream(self):
        """Test that cloning preserves stream response type."""
        def mock_stream():
            yield {"chunk": 1}
        
        original = GrpcStreamResponse(
            status_code=200,
            stream=mock_stream()
        )
        
        cloned = original.clone()
        
        assert isinstance(cloned, GrpcStreamResponse)
        assert cloned.stream is not None
        assert cloned.body is None
    
    def test_from_dict_creates_stream_response(self):
        """Test creating stream response from dict."""
        response_dict = {
            "status_code": 200,
            "headers": {"content-type": "application/stream"},
            "stream": True  # Indicator that this is a stream
        }
        
        response = GrpcStreamResponse.from_dict(response_dict)
        
        assert isinstance(response, GrpcStreamResponse)
        assert response.status_code == 200
        assert response.body is None


class TestGrpcResponseValidation:
    """Test cases for response validation."""
    
    def test_invalid_status_code(self):
        """Test validation with invalid status codes."""
        with pytest.raises(ValueError, match="Status code must be between 100 and 599"):
            GrpcResponse(status_code=99, body={})
        
        with pytest.raises(ValueError, match="Status code must be between 100 and 599"):
            GrpcResponse(status_code=600, body={})
    
    def test_none_status_code(self):
        """Test validation with None status code."""
        with pytest.raises(ValueError, match="Status code is required"):
            GrpcResponse(status_code=None, body={})
    
    def test_invalid_metadata_format(self):
        """Test validation with invalid metadata format."""
        with pytest.raises(ValueError, match="Metadata must be a list of tuples"):
            GrpcResponse(
                status_code=200,
                body={},
                metadata=["invalid"]  # Should be list of tuples
            )
    
    def test_invalid_trailing_metadata_format(self):
        """Test validation with invalid trailing metadata format."""
        with pytest.raises(ValueError, match="Trailing metadata must be a list of tuples"):
            GrpcResponse(
                status_code=200,
                body={},
                trailing_metadata=["invalid"]  # Should be list of tuples
            )


class TestGrpcResponseIntegration:
    """Integration tests for gRPC response functionality."""
    
    def test_response_lifecycle(self):
        """Test complete response lifecycle."""
        # Create successful response
        response = GrpcResponse(
            status_code=200,
            headers={"content-type": "application/json"},
            body={"user_id": 123, "name": "John"},
            metadata=[("trace-id", "abc123")],
            grpc_status_code=grpc.StatusCode.OK
        )
        
        # Verify response properties
        assert response.is_success()
        assert not response.is_error()
        assert response.get_header("content-type") == "application/json"
        assert response.get_metadata("trace-id") == "abc123"
        
        # Clone with error status
        error_response = response.clone(
            status_code=500,
            body={"error": "Internal server error"},
            grpc_status_code=grpc.StatusCode.INTERNAL
        )
        
        # Verify error response
        assert not error_response.is_success()
        assert error_response.is_error()
        assert error_response.status_code == 500
        assert error_response.body == {"error": "Internal server error"}
    
    def test_error_response_creation(self):
        """Test creating error responses."""
        # From generic exception
        error = ValueError("Invalid input")
        error_response = GrpcErrorResponse.from_exception(error)
        
        assert error_response.is_error()
        assert error_response.error == error
        assert error_response.grpc_message == "Invalid input"
        
        # From gRPC error
        grpc_error = Mock(spec=grpc.RpcError)
        grpc_error.code.return_value = grpc.StatusCode.NOT_FOUND
        grpc_error.details.return_value = "User not found"
        
        grpc_error_response = GrpcErrorResponse.from_grpc_error(grpc_error)
        
        assert grpc_error_response.is_error()
        assert grpc_error_response.grpc_status_code == grpc.StatusCode.NOT_FOUND
        assert grpc_error_response.grpc_message == "User not found"
    
    def test_stream_response_handling(self):
        """Test stream response handling."""
        def user_stream():
            yield {"user_id": 1, "name": "Alice"}
            yield {"user_id": 2, "name": "Bob"}
            yield {"user_id": 3, "name": "Charlie"}
        
        stream_response = GrpcStreamResponse(
            status_code=200,
            headers={"content-type": "application/stream"},
            stream=user_stream(),
            metadata=[("stream-id", "users-123")]
        )
        
        # Verify stream properties
        assert stream_response.is_success()
        assert stream_response.body is None
        assert stream_response.get_header("content-type") == "application/stream"
        assert stream_response.get_metadata("stream-id") == "users-123"
        
        # Consume stream
        users = list(stream_response.stream)
        assert len(users) == 3
        assert users[0]["name"] == "Alice"
        assert users[1]["name"] == "Bob"
        assert users[2]["name"] == "Charlie"
    
    def test_serialization_roundtrip(self):
        """Test response serialization and deserialization."""
        original = GrpcResponse(
            status_code=201,
            headers={"location": "/users/123"},
            body={"user_id": 123, "created": True},
            metadata=[("request-id", "req-456")],
            grpc_status_code=grpc.StatusCode.OK,
            grpc_message="Created successfully"
        )
        
        # Convert to dict and back
        response_dict = original.to_dict()
        restored = GrpcResponse.from_dict(response_dict)
        
        # Verify equality
        assert restored.status_code == original.status_code
        assert restored.headers == original.headers
        assert restored.body == original.body
        assert restored.metadata == original.metadata
        assert restored.grpc_message == original.grpc_message


if __name__ == "__main__":
    pytest.main([__file__])