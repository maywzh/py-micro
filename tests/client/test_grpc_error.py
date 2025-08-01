"""Tests for gRPC error handling implementation.

This module contains unit tests for the gRPC error handling functionality,
testing error creation, conversion, and classification.
"""

import pytest
import grpc
from unittest.mock import Mock
from typing import Any, Dict, List

from py_micro.client.grpc_error import (
    GrpcErrorCode, GrpcErrorDetail, GrpcError,
    GrpcTimeoutError, GrpcConnectionError, GrpcAuthenticationError,
    GrpcAuthorizationError, GrpcNotFoundError, GrpcConflictError,
    GrpcValidationError, GrpcInternalError, GrpcUnavailableError,
    GrpcUnimplementedError, GrpcResourceExhaustedError,
    grpc_code_to_http_status, http_status_to_grpc_code,
    grpc_status_to_error, create_grpc_error,
    is_timeout_error, is_connection_error, is_authentication_error,
    is_not_found_error, is_retryable_error
)


class TestGrpcErrorCode:
    """Test cases for GrpcErrorCode enum."""
    
    def test_all_codes_defined(self):
        """Test that all gRPC status codes are defined."""
        expected_codes = {
            'OK', 'CANCELLED', 'UNKNOWN', 'INVALID_ARGUMENT',
            'DEADLINE_EXCEEDED', 'NOT_FOUND', 'ALREADY_EXISTS',
            'PERMISSION_DENIED', 'RESOURCE_EXHAUSTED', 'FAILED_PRECONDITION',
            'ABORTED', 'OUT_OF_RANGE', 'UNIMPLEMENTED', 'INTERNAL',
            'UNAVAILABLE', 'DATA_LOSS', 'UNAUTHENTICATED'
        }
        
        actual_codes = {code.name for code in GrpcErrorCode}
        assert actual_codes == expected_codes
    
    def test_code_values(self):
        """Test that error codes have correct values."""
        assert GrpcErrorCode.OK.value == 0
        assert GrpcErrorCode.CANCELLED.value == 1
        assert GrpcErrorCode.UNKNOWN.value == 2
        assert GrpcErrorCode.INVALID_ARGUMENT.value == 3
        assert GrpcErrorCode.DEADLINE_EXCEEDED.value == 4
        assert GrpcErrorCode.NOT_FOUND.value == 5
        assert GrpcErrorCode.ALREADY_EXISTS.value == 6
        assert GrpcErrorCode.PERMISSION_DENIED.value == 7
        assert GrpcErrorCode.RESOURCE_EXHAUSTED.value == 8
        assert GrpcErrorCode.FAILED_PRECONDITION.value == 9
        assert GrpcErrorCode.ABORTED.value == 10
        assert GrpcErrorCode.OUT_OF_RANGE.value == 11
        assert GrpcErrorCode.UNIMPLEMENTED.value == 12
        assert GrpcErrorCode.INTERNAL.value == 13
        assert GrpcErrorCode.UNAVAILABLE.value == 14
        assert GrpcErrorCode.DATA_LOSS.value == 15
        assert GrpcErrorCode.UNAUTHENTICATED.value == 16
    
    def test_from_grpc_status_code(self):
        """Test conversion from grpc.StatusCode."""
        assert GrpcErrorCode(grpc.StatusCode.OK.value[0]) == GrpcErrorCode.OK
        assert GrpcErrorCode(grpc.StatusCode.CANCELLED.value[0]) == GrpcErrorCode.CANCELLED
        assert GrpcErrorCode(grpc.StatusCode.DEADLINE_EXCEEDED.value[0]) == GrpcErrorCode.DEADLINE_EXCEEDED
        assert GrpcErrorCode(grpc.StatusCode.NOT_FOUND.value[0]) == GrpcErrorCode.NOT_FOUND


class TestGrpcErrorDetail:
    """Test cases for GrpcErrorDetail."""
    
    def test_init_minimal(self):
        """Test initialization with minimal parameters."""
        detail = GrpcErrorDetail(
            type_name="type.googleapis.com/google.rpc.BadRequest",
            value=b"error_data"
        )
        
        assert detail.type_name == "type.googleapis.com/google.rpc.BadRequest"
        assert detail.value == b"error_data"
        assert detail.description is None
        assert detail.metadata == {}
    
    def test_init_full(self):
        """Test initialization with all parameters."""
        metadata = {"field": "username", "reason": "invalid_format"}
        detail = GrpcErrorDetail(
            type_name="type.googleapis.com/google.rpc.FieldViolation",
            value=b"field_error_data",
            description="Invalid username format",
            metadata=metadata
        )
        
        assert detail.type_name == "type.googleapis.com/google.rpc.FieldViolation"
        assert detail.value == b"field_error_data"
        assert detail.description == "Invalid username format"
        assert detail.metadata == metadata
    
    def test_to_dict(self):
        """Test conversion to dictionary."""
        detail = GrpcErrorDetail(
            type_name="type.googleapis.com/google.rpc.BadRequest",
            value=b"error_data",
            description="Bad request",
            metadata={"field": "email"}
        )
        
        result = detail.to_dict()
        
        assert result["type_name"] == "type.googleapis.com/google.rpc.BadRequest"
        assert result["value"] == "ZXJyb3JfZGF0YQ=="  # base64 encoded
        assert result["description"] == "Bad request"
        assert result["metadata"] == {"field": "email"}
    
    def test_from_dict(self):
        """Test creation from dictionary."""
        data = {
            "type_name": "type.googleapis.com/google.rpc.BadRequest",
            "value": "ZXJyb3JfZGF0YQ==",  # base64 encoded "error_data"
            "description": "Bad request",
            "metadata": {"field": "email"}
        }
        
        detail = GrpcErrorDetail.from_dict(data)
        
        assert detail.type_name == "type.googleapis.com/google.rpc.BadRequest"
        assert detail.value == b"error_data"
        assert detail.description == "Bad request"
        assert detail.metadata == {"field": "email"}
    
    def test_from_dict_minimal(self):
        """Test creation from minimal dictionary."""
        data = {
            "type_name": "type.googleapis.com/google.rpc.BadRequest",
            "value": "ZXJyb3JfZGF0YQ=="
        }
        
        detail = GrpcErrorDetail.from_dict(data)
        
        assert detail.type_name == "type.googleapis.com/google.rpc.BadRequest"
        assert detail.value == b"error_data"
        assert detail.description is None
        assert detail.metadata == {}


class TestGrpcError:
    """Test cases for GrpcError base class."""
    
    def test_init_minimal(self):
        """Test initialization with minimal parameters."""
        error = GrpcError(
            code=GrpcErrorCode.INVALID_ARGUMENT,
            message="Invalid input"
        )
        
        assert error.code == GrpcErrorCode.INVALID_ARGUMENT
        assert error.message == "Invalid input"
        assert error.details == []
        assert error.metadata == {}
        assert error.cause is None
    
    def test_init_full(self):
        """Test initialization with all parameters."""
        details = [
            GrpcErrorDetail("type1", b"data1"),
            GrpcErrorDetail("type2", b"data2")
        ]
        metadata = {"request_id": "123", "trace_id": "abc"}
        cause = ValueError("Original error")
        
        error = GrpcError(
            code=GrpcErrorCode.INTERNAL,
            message="Internal error",
            details=details,
            metadata=metadata,
            cause=cause
        )
        
        assert error.code == GrpcErrorCode.INTERNAL
        assert error.message == "Internal error"
        assert error.details == details
        assert error.metadata == metadata
        assert error.cause == cause
    
    def test_str_representation(self):
        """Test string representation."""
        error = GrpcError(
            code=GrpcErrorCode.NOT_FOUND,
            message="Resource not found"
        )
        
        result = str(error)
        assert "NOT_FOUND" in result
        assert "Resource not found" in result
    
    def test_add_detail(self):
        """Test adding error detail."""
        error = GrpcError(
            code=GrpcErrorCode.INVALID_ARGUMENT,
            message="Invalid input"
        )
        
        detail = GrpcErrorDetail("type1", b"data1")
        error.add_detail(detail)
        
        assert len(error.details) == 1
        assert error.details[0] == detail
    
    def test_add_metadata(self):
        """Test adding metadata."""
        error = GrpcError(
            code=GrpcErrorCode.INTERNAL,
            message="Internal error"
        )
        
        error.add_metadata("key1", "value1")
        error.add_metadata("key2", "value2")
        
        assert error.metadata["key1"] == "value1"
        assert error.metadata["key2"] == "value2"
    
    def test_to_dict(self):
        """Test conversion to dictionary."""
        detail = GrpcErrorDetail("type1", b"data1", "desc1")
        error = GrpcError(
            code=GrpcErrorCode.INVALID_ARGUMENT,
            message="Invalid input",
            details=[detail],
            metadata={"key": "value"}
        )
        
        result = error.to_dict()
        
        assert result["code"] == "INVALID_ARGUMENT"
        assert result["message"] == "Invalid input"
        assert len(result["details"]) == 1
        assert result["metadata"] == {"key": "value"}
    
    def test_from_grpc_call(self):
        """Test creation from gRPC call."""
        # Mock gRPC call
        mock_call = Mock()
        mock_call.code.return_value = grpc.StatusCode.DEADLINE_EXCEEDED
        mock_call.details.return_value = "Request timeout"
        mock_call.trailing_metadata.return_value = [
            ("request-id", "123"),
            ("trace-id", "abc")
        ]
        
        error = GrpcError.from_grpc_call(mock_call)
        
        assert error.code == GrpcErrorCode.DEADLINE_EXCEEDED
        assert error.message == "Request timeout"
        assert error.metadata["request-id"] == "123"
        assert error.metadata["trace-id"] == "abc"


class TestSpecificGrpcErrors:
    """Test cases for specific gRPC error types."""
    
    def test_timeout_error(self):
        """Test GrpcTimeoutError."""
        error = GrpcTimeoutError("Request timed out", timeout=30.0)
        
        assert error.code == GrpcErrorCode.DEADLINE_EXCEEDED
        assert error.message == "Request timed out"
        assert error.timeout == 30.0
        assert isinstance(error, GrpcError)
    
    def test_connection_error(self):
        """Test GrpcConnectionError."""
        error = GrpcConnectionError("Connection failed", address="localhost:50051")
        
        assert error.code == GrpcErrorCode.UNAVAILABLE
        assert error.message == "Connection failed"
        assert error.address == "localhost:50051"
        assert isinstance(error, GrpcError)
    
    def test_authentication_error(self):
        """Test GrpcAuthenticationError."""
        error = GrpcAuthenticationError("Invalid credentials", scheme="Bearer")
        
        assert error.code == GrpcErrorCode.UNAUTHENTICATED
        assert error.message == "Invalid credentials"
        assert error.scheme == "Bearer"
        assert isinstance(error, GrpcError)
    
    def test_authorization_error(self):
        """Test GrpcAuthorizationError."""
        error = GrpcAuthorizationError("Access denied", resource="/api/users")
        
        assert error.code == GrpcErrorCode.PERMISSION_DENIED
        assert error.message == "Access denied"
        assert error.resource == "/api/users"
        assert isinstance(error, GrpcError)
    
    def test_not_found_error(self):
        """Test GrpcNotFoundError."""
        error = GrpcNotFoundError("User not found", resource_type="User", resource_id="123")
        
        assert error.code == GrpcErrorCode.NOT_FOUND
        assert error.message == "User not found"
        assert error.resource_type == "User"
        assert error.resource_id == "123"
        assert isinstance(error, GrpcError)
    
    def test_conflict_error(self):
        """Test GrpcConflictError."""
        error = GrpcConflictError("User already exists", resource_type="User", resource_id="123")
        
        assert error.code == GrpcErrorCode.ALREADY_EXISTS
        assert error.message == "User already exists"
        assert error.resource_type == "User"
        assert error.resource_id == "123"
        assert isinstance(error, GrpcError)
    
    def test_validation_error(self):
        """Test GrpcValidationError."""
        violations = [{"field": "email", "description": "Invalid format"}]
        error = GrpcValidationError("Validation failed", violations=violations)
        
        assert error.code == GrpcErrorCode.INVALID_ARGUMENT
        assert error.message == "Validation failed"
        assert error.violations == violations
        assert isinstance(error, GrpcError)
    
    def test_internal_error(self):
        """Test GrpcInternalError."""
        error = GrpcInternalError("Database error", component="database")
        
        assert error.code == GrpcErrorCode.INTERNAL
        assert error.message == "Database error"
        assert error.component == "database"
        assert isinstance(error, GrpcError)
    
    def test_unavailable_error(self):
        """Test GrpcUnavailableError."""
        error = GrpcUnavailableError("Service unavailable", retry_after=60)
        
        assert error.code == GrpcErrorCode.UNAVAILABLE
        assert error.message == "Service unavailable"
        assert error.retry_after == 60
        assert isinstance(error, GrpcError)
    
    def test_unimplemented_error(self):
        """Test GrpcUnimplementedError."""
        error = GrpcUnimplementedError("Method not implemented", method="GetUser")
        
        assert error.code == GrpcErrorCode.UNIMPLEMENTED
        assert error.message == "Method not implemented"
        assert error.method == "GetUser"
        assert isinstance(error, GrpcError)
    
    def test_resource_exhausted_error(self):
        """Test GrpcResourceExhaustedError."""
        error = GrpcResourceExhaustedError("Rate limit exceeded", limit=100, window=60)
        
        assert error.code == GrpcErrorCode.RESOURCE_EXHAUSTED
        assert error.message == "Rate limit exceeded"
        assert error.limit == 100
        assert error.window == 60
        assert isinstance(error, GrpcError)


class TestErrorConversion:
    """Test cases for error conversion functions."""
    
    def test_grpc_code_to_http_status(self):
        """Test gRPC code to HTTP status conversion."""
        assert grpc_code_to_http_status(GrpcErrorCode.OK) == 200
        assert grpc_code_to_http_status(GrpcErrorCode.CANCELLED) == 499
        assert grpc_code_to_http_status(GrpcErrorCode.UNKNOWN) == 500
        assert grpc_code_to_http_status(GrpcErrorCode.INVALID_ARGUMENT) == 400
        assert grpc_code_to_http_status(GrpcErrorCode.DEADLINE_EXCEEDED) == 504
        assert grpc_code_to_http_status(GrpcErrorCode.NOT_FOUND) == 404
        assert grpc_code_to_http_status(GrpcErrorCode.ALREADY_EXISTS) == 409
        assert grpc_code_to_http_status(GrpcErrorCode.PERMISSION_DENIED) == 403
        assert grpc_code_to_http_status(GrpcErrorCode.RESOURCE_EXHAUSTED) == 429
        assert grpc_code_to_http_status(GrpcErrorCode.FAILED_PRECONDITION) == 400
        assert grpc_code_to_http_status(GrpcErrorCode.ABORTED) == 409
        assert grpc_code_to_http_status(GrpcErrorCode.OUT_OF_RANGE) == 400
        assert grpc_code_to_http_status(GrpcErrorCode.UNIMPLEMENTED) == 501
        assert grpc_code_to_http_status(GrpcErrorCode.INTERNAL) == 500
        assert grpc_code_to_http_status(GrpcErrorCode.UNAVAILABLE) == 503
        assert grpc_code_to_http_status(GrpcErrorCode.DATA_LOSS) == 500
        assert grpc_code_to_http_status(GrpcErrorCode.UNAUTHENTICATED) == 401
    
    def test_http_status_to_grpc_code(self):
        """Test HTTP status to gRPC code conversion."""
        assert http_status_to_grpc_code(200) == GrpcErrorCode.OK
        assert http_status_to_grpc_code(400) == GrpcErrorCode.INVALID_ARGUMENT
        assert http_status_to_grpc_code(401) == GrpcErrorCode.UNAUTHENTICATED
        assert http_status_to_grpc_code(403) == GrpcErrorCode.PERMISSION_DENIED
        assert http_status_to_grpc_code(404) == GrpcErrorCode.NOT_FOUND
        assert http_status_to_grpc_code(409) == GrpcErrorCode.ALREADY_EXISTS
        assert http_status_to_grpc_code(429) == GrpcErrorCode.RESOURCE_EXHAUSTED
        assert http_status_to_grpc_code(499) == GrpcErrorCode.CANCELLED
        assert http_status_to_grpc_code(500) == GrpcErrorCode.INTERNAL
        assert http_status_to_grpc_code(501) == GrpcErrorCode.UNIMPLEMENTED
        assert http_status_to_grpc_code(503) == GrpcErrorCode.UNAVAILABLE
        assert http_status_to_grpc_code(504) == GrpcErrorCode.DEADLINE_EXCEEDED
        
        # Test unknown status code
        assert http_status_to_grpc_code(418) == GrpcErrorCode.UNKNOWN
    
    def test_grpc_status_to_error(self):
        """Test gRPC status to error conversion."""
        # Mock gRPC status
        mock_status = Mock()
        mock_status.code = grpc.StatusCode.NOT_FOUND
        mock_status.details = "User not found"
        mock_status.trailing_metadata = [("request-id", "123")]
        
        error = grpc_status_to_error(mock_status)
        
        assert isinstance(error, GrpcError)
        assert error.code == GrpcErrorCode.NOT_FOUND
        assert error.message == "User not found"
        assert error.metadata["request-id"] == "123"
    
    def test_create_grpc_error(self):
        """Test creating gRPC error from code and message."""
        error = create_grpc_error(
            code=GrpcErrorCode.INVALID_ARGUMENT,
            message="Invalid input",
            details=[GrpcErrorDetail("type1", b"data1")],
            metadata={"key": "value"}
        )
        
        assert isinstance(error, GrpcError)
        assert error.code == GrpcErrorCode.INVALID_ARGUMENT
        assert error.message == "Invalid input"
        assert len(error.details) == 1
        assert error.metadata["key"] == "value"


class TestErrorClassification:
    """Test cases for error classification functions."""
    
    def test_is_timeout_error(self):
        """Test timeout error detection."""
        timeout_error = GrpcTimeoutError("Timeout")
        deadline_error = GrpcError(GrpcErrorCode.DEADLINE_EXCEEDED, "Deadline exceeded")
        other_error = GrpcError(GrpcErrorCode.NOT_FOUND, "Not found")
        
        assert is_timeout_error(timeout_error)
        assert is_timeout_error(deadline_error)
        assert not is_timeout_error(other_error)
    
    def test_is_connection_error(self):
        """Test connection error detection."""
        connection_error = GrpcConnectionError("Connection failed")
        unavailable_error = GrpcError(GrpcErrorCode.UNAVAILABLE, "Unavailable")
        other_error = GrpcError(GrpcErrorCode.NOT_FOUND, "Not found")
        
        assert is_connection_error(connection_error)
        assert is_connection_error(unavailable_error)
        assert not is_connection_error(other_error)
    
    def test_is_authentication_error(self):
        """Test authentication error detection."""
        auth_error = GrpcAuthenticationError("Invalid credentials")
        unauth_error = GrpcError(GrpcErrorCode.UNAUTHENTICATED, "Unauthenticated")
        other_error = GrpcError(GrpcErrorCode.NOT_FOUND, "Not found")
        
        assert is_authentication_error(auth_error)
        assert is_authentication_error(unauth_error)
        assert not is_authentication_error(other_error)
    
    def test_is_not_found_error(self):
        """Test not found error detection."""
        not_found_error = GrpcNotFoundError("User not found")
        nf_error = GrpcError(GrpcErrorCode.NOT_FOUND, "Not found")
        other_error = GrpcError(GrpcErrorCode.INTERNAL, "Internal error")
        
        assert is_not_found_error(not_found_error)
        assert is_not_found_error(nf_error)
        assert not is_not_found_error(other_error)
    
    def test_is_retryable_error(self):
        """Test retryable error detection."""
        # Retryable errors
        unavailable_error = GrpcError(GrpcErrorCode.UNAVAILABLE, "Unavailable")
        deadline_error = GrpcError(GrpcErrorCode.DEADLINE_EXCEEDED, "Timeout")
        resource_error = GrpcError(GrpcErrorCode.RESOURCE_EXHAUSTED, "Rate limited")
        aborted_error = GrpcError(GrpcErrorCode.ABORTED, "Aborted")
        internal_error = GrpcError(GrpcErrorCode.INTERNAL, "Internal error")
        
        # Non-retryable errors
        not_found_error = GrpcError(GrpcErrorCode.NOT_FOUND, "Not found")
        invalid_arg_error = GrpcError(GrpcErrorCode.INVALID_ARGUMENT, "Invalid")
        unauth_error = GrpcError(GrpcErrorCode.UNAUTHENTICATED, "Unauthenticated")
        
        assert is_retryable_error(unavailable_error)
        assert is_retryable_error(deadline_error)
        assert is_retryable_error(resource_error)
        assert is_retryable_error(aborted_error)
        assert is_retryable_error(internal_error)
        
        assert not is_retryable_error(not_found_error)
        assert not is_retryable_error(invalid_arg_error)
        assert not is_retryable_error(unauth_error)


class TestGrpcErrorIntegration:
    """Integration tests for gRPC error functionality."""
    
    def test_error_chain(self):
        """Test error chaining and cause tracking."""
        original_error = ValueError("Original error")
        
        grpc_error = GrpcError(
            code=GrpcErrorCode.INTERNAL,
            message="Internal error occurred",
            cause=original_error
        )
        
        timeout_error = GrpcTimeoutError(
            message="Request timed out",
            timeout=30.0,
            cause=grpc_error
        )
        
        assert timeout_error.cause == grpc_error
        assert grpc_error.cause == original_error
    
    def test_error_with_details_and_metadata(self):
        """Test error with rich details and metadata."""
        # Create error details
        detail1 = GrpcErrorDetail(
            type_name="type.googleapis.com/google.rpc.BadRequest",
            value=b"field_error_data",
            description="Field validation failed",
            metadata={"field": "email", "reason": "invalid_format"}
        )
        
        detail2 = GrpcErrorDetail(
            type_name="type.googleapis.com/google.rpc.FieldViolation",
            value=b"another_error_data",
            description="Another field error",
            metadata={"field": "password", "reason": "too_short"}
        )
        
        # Create validation error
        error = GrpcValidationError(
            message="Multiple validation errors",
            violations=[
                {"field": "email", "description": "Invalid email format"},
                {"field": "password", "description": "Password too short"}
            ],
            details=[detail1, detail2],
            metadata={
                "request_id": "req_123",
                "trace_id": "trace_abc",
                "user_id": "user_456"
            }
        )
        
        # Verify error properties
        assert error.code == GrpcErrorCode.INVALID_ARGUMENT
        assert len(error.details) == 2
        assert len(error.violations) == 2
        assert len(error.metadata) == 3
        
        # Test serialization
        error_dict = error.to_dict()
        assert error_dict["code"] == "INVALID_ARGUMENT"
        assert len(error_dict["details"]) == 2
        assert len(error_dict["metadata"]) == 3
    
    def test_error_conversion_roundtrip(self):
        """Test error conversion roundtrip."""
        # Create original error
        original_error = GrpcError(
            code=GrpcErrorCode.NOT_FOUND,
            message="Resource not found",
            details=[
                GrpcErrorDetail("type1", b"data1", "desc1")
            ],
            metadata={"resource_id": "123"}
        )
        
        # Convert to HTTP status
        http_status = grpc_code_to_http_status(original_error.code)
        assert http_status == 404
        
        # Convert back to gRPC code
        grpc_code = http_status_to_grpc_code(http_status)
        assert grpc_code == GrpcErrorCode.NOT_FOUND
        
        # Create new error with converted code
        converted_error = create_grpc_error(
            code=grpc_code,
            message=original_error.message,
            details=original_error.details,
            metadata=original_error.metadata
        )
        
        # Verify equivalence
        assert converted_error.code == original_error.code
        assert converted_error.message == original_error.message
        assert len(converted_error.details) == len(original_error.details)
        assert converted_error.metadata == original_error.metadata


if __name__ == "__main__":
    pytest.main([__file__])