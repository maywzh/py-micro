"""Tests for gRPC utility functions implementation.

This module contains unit tests for the gRPC utility functions,
testing address parsing, error handling, metadata management, and other utilities.
"""

import pytest
import grpc
from unittest.mock import Mock, patch, MagicMock
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import time
import uuid

from py_micro.client.grpc_utils import (
    parse_grpc_address, format_grpc_address, normalize_grpc_address,
    is_grpc_error, extract_grpc_error_details, grpc_status_to_error_code,
    create_grpc_metadata, parse_grpc_metadata, add_timeout_to_metadata,
    add_trace_to_metadata, create_grpc_context, validate_method_name,
    format_method_name, calculate_exponential_backoff, should_retry_grpc_error,
    create_interceptor_chain, get_user_agent, create_default_metadata,
    sanitize_metadata_key, sanitize_metadata_value, extract_service_from_method,
    is_streaming_method, create_grpc_timeout, parse_grpc_timeout,
    get_grpc_status_message, create_error_details, merge_grpc_metadata,
    validate_grpc_address, get_default_grpc_options, create_retry_policy
)
from py_micro.client.grpc_error import GrpcError, GrpcErrorCode


class TestAddressParsing:
    """Test cases for gRPC address parsing and formatting."""
    
    def test_parse_grpc_address_valid(self):
        """Test parsing valid gRPC addresses."""
        # Test with port
        host, port = parse_grpc_address("localhost:50051")
        assert host == "localhost"
        assert port == 50051
        
        # Test with IPv4
        host, port = parse_grpc_address("127.0.0.1:8080")
        assert host == "127.0.0.1"
        assert port == 8080
        
        # Test with IPv6
        host, port = parse_grpc_address("[::1]:9090")
        assert host == "::1"
        assert port == 9090
        
        # Test with domain
        host, port = parse_grpc_address("example.com:443")
        assert host == "example.com"
        assert port == 443
    
    def test_parse_grpc_address_no_port(self):
        """Test parsing address without port."""
        host, port = parse_grpc_address("localhost")
        assert host == "localhost"
        assert port == 80  # Default port
        
        host, port = parse_grpc_address("example.com")
        assert host == "example.com"
        assert port == 80
    
    def test_parse_grpc_address_invalid(self):
        """Test parsing invalid addresses."""
        with pytest.raises(ValueError, match="Invalid address format"):
            parse_grpc_address("")
        
        with pytest.raises(ValueError, match="Invalid address format"):
            parse_grpc_address(":50051")
        
        with pytest.raises(ValueError, match="Invalid port"):
            parse_grpc_address("localhost:invalid")
        
        with pytest.raises(ValueError, match="Port out of range"):
            parse_grpc_address("localhost:70000")
    
    def test_format_grpc_address(self):
        """Test formatting gRPC addresses."""
        assert format_grpc_address("localhost", 50051) == "localhost:50051"
        assert format_grpc_address("127.0.0.1", 8080) == "127.0.0.1:8080"
        assert format_grpc_address("::1", 9090) == "[::1]:9090"
        assert format_grpc_address("example.com", 443) == "example.com:443"
    
    def test_normalize_grpc_address(self):
        """Test normalizing gRPC addresses."""
        assert normalize_grpc_address("localhost:50051") == "localhost:50051"
        assert normalize_grpc_address("localhost") == "localhost:80"
        assert normalize_grpc_address("LOCALHOST:50051") == "localhost:50051"
        assert normalize_grpc_address("Example.Com:443") == "example.com:443"
    
    def test_validate_grpc_address(self):
        """Test validating gRPC addresses."""
        # Valid addresses
        assert validate_grpc_address("localhost:50051") is True
        assert validate_grpc_address("127.0.0.1:8080") is True
        assert validate_grpc_address("[::1]:9090") is True
        assert validate_grpc_address("example.com:443") is True
        
        # Invalid addresses
        assert validate_grpc_address("") is False
        assert validate_grpc_address(":50051") is False
        assert validate_grpc_address("localhost:invalid") is False
        assert validate_grpc_address("localhost:70000") is False


class TestErrorHandling:
    """Test cases for gRPC error handling utilities."""
    
    def test_is_grpc_error(self):
        """Test gRPC error detection."""
        # Test with gRPC RpcError
        grpc_error = Mock(spec=grpc.RpcError)
        assert is_grpc_error(grpc_error) is True
        
        # Test with GrpcError
        custom_error = GrpcError("Test error", GrpcErrorCode.INTERNAL)
        assert is_grpc_error(custom_error) is True
        
        # Test with regular exception
        regular_error = ValueError("Regular error")
        assert is_grpc_error(regular_error) is False
        
        # Test with None
        assert is_grpc_error(None) is False
    
    def test_extract_grpc_error_details(self):
        """Test extracting gRPC error details."""
        # Mock gRPC error
        grpc_error = Mock(spec=grpc.RpcError)
        grpc_error.code.return_value = grpc.StatusCode.NOT_FOUND
        grpc_error.details.return_value = "Resource not found"
        
        code, message = extract_grpc_error_details(grpc_error)
        assert code == grpc.StatusCode.NOT_FOUND
        assert message == "Resource not found"
        
        # Test with custom GrpcError
        custom_error = GrpcError("Custom error", GrpcErrorCode.INVALID_ARGUMENT)
        code, message = extract_grpc_error_details(custom_error)
        assert code == GrpcErrorCode.INVALID_ARGUMENT.to_grpc_status_code()
        assert message == "Custom error"
        
        # Test with regular exception
        regular_error = ValueError("Regular error")
        code, message = extract_grpc_error_details(regular_error)
        assert code == grpc.StatusCode.UNKNOWN
        assert message == "Regular error"
    
    def test_grpc_status_to_error_code(self):
        """Test converting gRPC status to error code."""
        assert grpc_status_to_error_code(grpc.StatusCode.OK) == GrpcErrorCode.OK
        assert grpc_status_to_error_code(grpc.StatusCode.NOT_FOUND) == GrpcErrorCode.NOT_FOUND
        assert grpc_status_to_error_code(grpc.StatusCode.INTERNAL) == GrpcErrorCode.INTERNAL
        assert grpc_status_to_error_code(grpc.StatusCode.INVALID_ARGUMENT) == GrpcErrorCode.INVALID_ARGUMENT
    
    def test_should_retry_grpc_error(self):
        """Test retry decision for gRPC errors."""
        # Retryable errors
        retryable_codes = [
            grpc.StatusCode.UNAVAILABLE,
            grpc.StatusCode.DEADLINE_EXCEEDED,
            grpc.StatusCode.RESOURCE_EXHAUSTED,
            grpc.StatusCode.ABORTED,
            grpc.StatusCode.INTERNAL
        ]
        
        for code in retryable_codes:
            grpc_error = Mock(spec=grpc.RpcError)
            grpc_error.code.return_value = code
            assert should_retry_grpc_error(grpc_error) is True
        
        # Non-retryable errors
        non_retryable_codes = [
            grpc.StatusCode.INVALID_ARGUMENT,
            grpc.StatusCode.NOT_FOUND,
            grpc.StatusCode.ALREADY_EXISTS,
            grpc.StatusCode.PERMISSION_DENIED,
            grpc.StatusCode.UNAUTHENTICATED
        ]
        
        for code in non_retryable_codes:
            grpc_error = Mock(spec=grpc.RpcError)
            grpc_error.code.return_value = code
            assert should_retry_grpc_error(grpc_error) is False
        
        # Test with custom retry codes
        custom_retryable = [grpc.StatusCode.NOT_FOUND]
        grpc_error = Mock(spec=grpc.RpcError)
        grpc_error.code.return_value = grpc.StatusCode.NOT_FOUND
        assert should_retry_grpc_error(grpc_error, custom_retryable) is True
    
    def test_get_grpc_status_message(self):
        """Test getting gRPC status message."""
        assert get_grpc_status_message(grpc.StatusCode.OK) == "OK"
        assert get_grpc_status_message(grpc.StatusCode.NOT_FOUND) == "NOT_FOUND"
        assert get_grpc_status_message(grpc.StatusCode.INTERNAL) == "INTERNAL"
    
    def test_create_error_details(self):
        """Test creating error details."""
        details = create_error_details(
            code=grpc.StatusCode.INVALID_ARGUMENT,
            message="Invalid input",
            details={"field": "name", "reason": "required"}
        )
        
        assert details["code"] == grpc.StatusCode.INVALID_ARGUMENT
        assert details["message"] == "Invalid input"
        assert details["details"]["field"] == "name"
        assert details["details"]["reason"] == "required"
        assert "timestamp" in details


class TestMetadataManagement:
    """Test cases for gRPC metadata management."""
    
    def test_create_grpc_metadata(self):
        """Test creating gRPC metadata."""
        metadata_dict = {
            "authorization": "Bearer token",
            "content-type": "application/grpc",
            "user-agent": "test-client/1.0"
        }
        
        metadata = create_grpc_metadata(metadata_dict)
        
        assert isinstance(metadata, tuple)
        assert len(metadata) == 3
        
        # Convert to dict for easier testing
        metadata_dict_result = dict(metadata)
        assert metadata_dict_result["authorization"] == "Bearer token"
        assert metadata_dict_result["content-type"] == "application/grpc"
        assert metadata_dict_result["user-agent"] == "test-client/1.0"
    
    def test_parse_grpc_metadata(self):
        """Test parsing gRPC metadata."""
        metadata = (
            ("authorization", "Bearer token"),
            ("content-type", "application/grpc"),
            ("user-agent", "test-client/1.0")
        )
        
        metadata_dict = parse_grpc_metadata(metadata)
        
        assert metadata_dict["authorization"] == "Bearer token"
        assert metadata_dict["content-type"] == "application/grpc"
        assert metadata_dict["user-agent"] == "test-client/1.0"
    
    def test_merge_grpc_metadata(self):
        """Test merging gRPC metadata."""
        metadata1 = {
            "authorization": "Bearer token",
            "content-type": "application/grpc"
        }
        
        metadata2 = {
            "user-agent": "test-client/1.0",
            "x-custom-header": "custom-value"
        }
        
        merged = merge_grpc_metadata(metadata1, metadata2)
        
        assert merged["authorization"] == "Bearer token"
        assert merged["content-type"] == "application/grpc"
        assert merged["user-agent"] == "test-client/1.0"
        assert merged["x-custom-header"] == "custom-value"
        
        # Test with overlapping keys (second should override)
        metadata3 = {"authorization": "Bearer new-token"}
        merged_override = merge_grpc_metadata(metadata1, metadata3)
        assert merged_override["authorization"] == "Bearer new-token"
    
    def test_add_timeout_to_metadata(self):
        """Test adding timeout to metadata."""
        metadata = {"authorization": "Bearer token"}
        timeout = 30.0
        
        updated_metadata = add_timeout_to_metadata(metadata, timeout)
        
        assert "grpc-timeout" in updated_metadata
        assert updated_metadata["authorization"] == "Bearer token"
        
        # Test timeout format
        timeout_value = updated_metadata["grpc-timeout"]
        assert timeout_value.endswith("S")  # Should end with 'S' for seconds
    
    def test_add_trace_to_metadata(self):
        """Test adding trace information to metadata."""
        metadata = {"authorization": "Bearer token"}
        trace_id = "trace-123"
        span_id = "span-456"
        
        updated_metadata = add_trace_to_metadata(metadata, trace_id, span_id)
        
        assert updated_metadata["x-trace-id"] == trace_id
        assert updated_metadata["x-span-id"] == span_id
        assert updated_metadata["authorization"] == "Bearer token"
        
        # Test with auto-generated trace ID
        updated_metadata_auto = add_trace_to_metadata(metadata)
        assert "x-trace-id" in updated_metadata_auto
        assert "x-span-id" in updated_metadata_auto
    
    def test_sanitize_metadata_key(self):
        """Test sanitizing metadata keys."""
        assert sanitize_metadata_key("Authorization") == "authorization"
        assert sanitize_metadata_key("Content-Type") == "content-type"
        assert sanitize_metadata_key("X-Custom-Header") == "x-custom-header"
        assert sanitize_metadata_key("user_agent") == "user-agent"
        
        # Test invalid characters
        with pytest.raises(ValueError, match="Invalid metadata key"):
            sanitize_metadata_key("invalid key")
        
        with pytest.raises(ValueError, match="Invalid metadata key"):
            sanitize_metadata_key("invalid@key")
    
    def test_sanitize_metadata_value(self):
        """Test sanitizing metadata values."""
        assert sanitize_metadata_value("Bearer token") == "Bearer token"
        assert sanitize_metadata_value("application/grpc") == "application/grpc"
        assert sanitize_metadata_value("test-client/1.0") == "test-client/1.0"
        
        # Test with bytes
        assert sanitize_metadata_value(b"binary-data") == "binary-data"
        
        # Test with None
        assert sanitize_metadata_value(None) == ""
        
        # Test with non-string types
        assert sanitize_metadata_value(123) == "123"
        assert sanitize_metadata_value(True) == "True"
    
    def test_create_default_metadata(self):
        """Test creating default metadata."""
        metadata = create_default_metadata()
        
        assert "user-agent" in metadata
        assert "content-type" in metadata
        assert metadata["content-type"] == "application/grpc"
        
        # Test with custom user agent
        custom_metadata = create_default_metadata(user_agent="custom-client/2.0")
        assert custom_metadata["user-agent"] == "custom-client/2.0"


class TestMethodValidation:
    """Test cases for gRPC method validation and formatting."""
    
    def test_validate_method_name(self):
        """Test validating method names."""
        # Valid method names
        assert validate_method_name("/service.Service/Method") is True
        assert validate_method_name("/package.service.Service/Method") is True
        assert validate_method_name("/Service/Method") is True
        
        # Invalid method names
        assert validate_method_name("service.Service/Method") is False  # Missing leading slash
        assert validate_method_name("/service.Service") is False  # Missing method
        assert validate_method_name("/service.Service/") is False  # Empty method
        assert validate_method_name("service/Method") is False  # Missing leading slash
        assert validate_method_name("") is False  # Empty string
    
    def test_format_method_name(self):
        """Test formatting method names."""
        assert format_method_name("Service", "Method") == "/Service/Method"
        assert format_method_name("package.Service", "Method") == "/package.Service/Method"
        assert format_method_name("service.v1.Service", "GetUser") == "/service.v1.Service/GetUser"
        
        # Test with already formatted names
        assert format_method_name("/Service", "Method") == "/Service/Method"
        assert format_method_name("Service", "/Method") == "/Service/Method"
        assert format_method_name("/Service", "/Method") == "/Service/Method"
    
    def test_extract_service_from_method(self):
        """Test extracting service name from method."""
        assert extract_service_from_method("/service.Service/Method") == "service.Service"
        assert extract_service_from_method("/package.service.Service/Method") == "package.service.Service"
        assert extract_service_from_method("/Service/Method") == "Service"
        
        # Test with invalid method names
        with pytest.raises(ValueError, match="Invalid method name"):
            extract_service_from_method("service.Service/Method")
        
        with pytest.raises(ValueError, match="Invalid method name"):
            extract_service_from_method("/service.Service")
    
    def test_is_streaming_method(self):
        """Test detecting streaming methods."""
        # Mock method descriptor
        streaming_method = Mock()
        streaming_method.client_streaming = True
        streaming_method.server_streaming = False
        
        non_streaming_method = Mock()
        non_streaming_method.client_streaming = False
        non_streaming_method.server_streaming = False
        
        bidi_streaming_method = Mock()
        bidi_streaming_method.client_streaming = True
        bidi_streaming_method.server_streaming = True
        
        assert is_streaming_method(streaming_method) is True
        assert is_streaming_method(non_streaming_method) is False
        assert is_streaming_method(bidi_streaming_method) is True
        
        # Test with method name patterns
        assert is_streaming_method("/Service/StreamMethod") is True
        assert is_streaming_method("/Service/ListMethod") is False
        assert is_streaming_method("/Service/WatchMethod") is True


class TestTimeoutHandling:
    """Test cases for gRPC timeout handling."""
    
    def test_create_grpc_timeout(self):
        """Test creating gRPC timeout strings."""
        assert create_grpc_timeout(30.0) == "30S"
        assert create_grpc_timeout(1.5) == "1500m"  # Milliseconds
        assert create_grpc_timeout(0.001) == "1000u"  # Microseconds
        assert create_grpc_timeout(3600.0) == "1H"  # Hours
        
        # Test with very small values
        assert create_grpc_timeout(0.000001) == "1u"
        
        # Test with very large values
        assert create_grpc_timeout(86400.0) == "24H"
    
    def test_parse_grpc_timeout(self):
        """Test parsing gRPC timeout strings."""
        assert parse_grpc_timeout("30S") == 30.0
        assert parse_grpc_timeout("1500m") == 1.5
        assert parse_grpc_timeout("1000u") == 0.001
        assert parse_grpc_timeout("1H") == 3600.0
        assert parse_grpc_timeout("24H") == 86400.0
        
        # Test with invalid formats
        with pytest.raises(ValueError, match="Invalid timeout format"):
            parse_grpc_timeout("30")
        
        with pytest.raises(ValueError, match="Invalid timeout format"):
            parse_grpc_timeout("30X")
        
        with pytest.raises(ValueError, match="Invalid timeout format"):
            parse_grpc_timeout("invalid")


class TestBackoffCalculation:
    """Test cases for exponential backoff calculation."""
    
    def test_calculate_exponential_backoff(self):
        """Test exponential backoff calculation."""
        # Test with default parameters
        assert calculate_exponential_backoff(0) == 1.0
        assert calculate_exponential_backoff(1) == 2.0
        assert calculate_exponential_backoff(2) == 4.0
        assert calculate_exponential_backoff(3) == 8.0
        
        # Test with custom parameters
        assert calculate_exponential_backoff(0, initial=2.0, multiplier=1.5) == 2.0
        assert calculate_exponential_backoff(1, initial=2.0, multiplier=1.5) == 3.0
        assert calculate_exponential_backoff(2, initial=2.0, multiplier=1.5) == 4.5
        
        # Test with max backoff
        assert calculate_exponential_backoff(10, max_backoff=10.0) == 10.0
        assert calculate_exponential_backoff(5, initial=1.0, multiplier=2.0, max_backoff=20.0) == 20.0
        
        # Test with jitter
        with patch('random.uniform') as mock_uniform:
            mock_uniform.return_value = 0.5
            backoff = calculate_exponential_backoff(1, jitter=True)
            assert backoff == 1.5  # 2.0 * 0.5 + 2.0 * 0.5
    
    def test_create_retry_policy(self):
        """Test creating retry policy."""
        policy = create_retry_policy(
            max_attempts=5,
            initial_backoff=2.0,
            max_backoff=60.0,
            backoff_multiplier=1.5
        )
        
        assert policy["max_attempts"] == 5
        assert policy["initial_backoff"] == 2.0
        assert policy["max_backoff"] == 60.0
        assert policy["backoff_multiplier"] == 1.5
        assert "retryable_status_codes" in policy


class TestContextCreation:
    """Test cases for gRPC context creation."""
    
    def test_create_grpc_context(self):
        """Test creating gRPC context."""
        metadata = {"authorization": "Bearer token"}
        timeout = 30.0
        
        context = create_grpc_context(
            metadata=metadata,
            timeout=timeout,
            compression=grpc.Compression.Gzip
        )
        
        assert "metadata" in context
        assert "timeout" in context
        assert "compression" in context
        assert context["metadata"] == metadata
        assert context["timeout"] == timeout
        assert context["compression"] == grpc.Compression.Gzip
        
        # Test with trace information
        context_with_trace = create_grpc_context(
            metadata=metadata,
            trace_id="trace-123",
            span_id="span-456"
        )
        
        assert "trace_id" in context_with_trace
        assert "span_id" in context_with_trace
        assert context_with_trace["trace_id"] == "trace-123"
        assert context_with_trace["span_id"] == "span-456"


class TestInterceptorChain:
    """Test cases for gRPC interceptor chain creation."""
    
    def test_create_interceptor_chain(self):
        """Test creating interceptor chain."""
        # Mock interceptors
        interceptor1 = Mock()
        interceptor2 = Mock()
        interceptor3 = Mock()
        
        interceptors = [interceptor1, interceptor2, interceptor3]
        
        chain = create_interceptor_chain(interceptors)
        
        assert len(chain) == 3
        assert chain[0] == interceptor1
        assert chain[1] == interceptor2
        assert chain[2] == interceptor3
        
        # Test with empty list
        empty_chain = create_interceptor_chain([])
        assert len(empty_chain) == 0
        
        # Test with None
        none_chain = create_interceptor_chain(None)
        assert len(none_chain) == 0


class TestUserAgent:
    """Test cases for user agent handling."""
    
    def test_get_user_agent(self):
        """Test getting user agent string."""
        user_agent = get_user_agent()
        
        assert "py-micro" in user_agent
        assert "python" in user_agent.lower()
        
        # Test with custom client name and version
        custom_user_agent = get_user_agent(
            client_name="test-client",
            client_version="1.0.0"
        )
        
        assert "test-client/1.0.0" in custom_user_agent
        assert "py-micro" in custom_user_agent
        
        # Test with additional info
        detailed_user_agent = get_user_agent(
            client_name="test-client",
            client_version="1.0.0",
            additional_info="grpc/1.50.0"
        )
        
        assert "test-client/1.0.0" in detailed_user_agent
        assert "grpc/1.50.0" in detailed_user_agent


class TestDefaultOptions:
    """Test cases for default gRPC options."""
    
    def test_get_default_grpc_options(self):
        """Test getting default gRPC options."""
        options = get_default_grpc_options()
        
        assert isinstance(options, list)
        assert len(options) > 0
        
        # Check for common default options
        option_keys = [option[0] for option in options]
        assert "grpc.keepalive_time_ms" in option_keys
        assert "grpc.keepalive_timeout_ms" in option_keys
        assert "grpc.http2.max_pings_without_data" in option_keys
        
        # Test with custom options
        custom_options = get_default_grpc_options(
            keepalive_time=60000,
            keepalive_timeout=10000
        )
        
        custom_option_dict = dict(custom_options)
        assert custom_option_dict["grpc.keepalive_time_ms"] == 60000
        assert custom_option_dict["grpc.keepalive_timeout_ms"] == 10000


class TestGrpcUtilsIntegration:
    """Integration tests for gRPC utilities."""
    
    def test_complete_request_preparation(self):
        """Test complete request preparation workflow."""
        # Parse and validate address
        address = "example.com:443"
        host, port = parse_grpc_address(address)
        assert validate_grpc_address(address)
        
        # Format method name
        method = format_method_name("UserService", "GetUser")
        assert validate_method_name(method)
        
        # Create metadata with timeout and trace
        base_metadata = create_default_metadata(user_agent="test-client/1.0")
        metadata_with_timeout = add_timeout_to_metadata(base_metadata, 30.0)
        metadata_with_trace = add_trace_to_metadata(
            metadata_with_timeout,
            trace_id="trace-123",
            span_id="span-456"
        )
        
        # Create context
        context = create_grpc_context(
            metadata=metadata_with_trace,
            timeout=30.0,
            compression=grpc.Compression.Gzip
        )
        
        # Validate all components
        assert context["metadata"]["user-agent"] == "test-client/1.0"
        assert "grpc-timeout" in context["metadata"]
        assert context["metadata"]["x-trace-id"] == "trace-123"
        assert context["metadata"]["x-span-id"] == "span-456"
        assert context["timeout"] == 30.0
        assert context["compression"] == grpc.Compression.Gzip
    
    def test_error_handling_workflow(self):
        """Test error handling workflow."""
        # Create mock gRPC error
        grpc_error = Mock(spec=grpc.RpcError)
        grpc_error.code.return_value = grpc.StatusCode.UNAVAILABLE
        grpc_error.details.return_value = "Service unavailable"
        
        # Check if error is retryable
        assert is_grpc_error(grpc_error)
        assert should_retry_grpc_error(grpc_error)
        
        # Extract error details
        code, message = extract_grpc_error_details(grpc_error)
        assert code == grpc.StatusCode.UNAVAILABLE
        assert message == "Service unavailable"
        
        # Convert to error code
        error_code = grpc_status_to_error_code(code)
        assert error_code == GrpcErrorCode.UNAVAILABLE
        
        # Calculate backoff for retry
        backoff = calculate_exponential_backoff(1)
        assert backoff == 2.0
        
        # Create error details
        error_details = create_error_details(
            code=code,
            message=message,
            details={"retry_after": backoff}
        )
        
        assert error_details["code"] == grpc.StatusCode.UNAVAILABLE
        assert error_details["message"] == "Service unavailable"
        assert error_details["details"]["retry_after"] == 2.0
    
    def test_metadata_management_workflow(self):
        """Test metadata management workflow."""
        # Start with base metadata
        base_metadata = {
            "authorization": "Bearer token",
            "content-type": "application/grpc"
        }
        
        # Add default metadata
        default_metadata = create_default_metadata()
        merged_metadata = merge_grpc_metadata(base_metadata, default_metadata)
        
        # Add timeout
        metadata_with_timeout = add_timeout_to_metadata(merged_metadata, 30.0)
        
        # Add trace information
        final_metadata = add_trace_to_metadata(
            metadata_with_timeout,
            trace_id="trace-123",
            span_id="span-456"
        )
        
        # Convert to gRPC metadata format
        grpc_metadata = create_grpc_metadata(final_metadata)
        
        # Parse back to dict
        parsed_metadata = parse_grpc_metadata(grpc_metadata)
        
        # Verify all metadata is preserved
        assert parsed_metadata["authorization"] == "Bearer token"
        assert parsed_metadata["content-type"] == "application/grpc"
        assert "user-agent" in parsed_metadata
        assert "grpc-timeout" in parsed_metadata
        assert parsed_metadata["x-trace-id"] == "trace-123"
        assert parsed_metadata["x-span-id"] == "span-456"
    
    def test_timeout_conversion_roundtrip(self):
        """Test timeout conversion roundtrip."""
        original_timeout = 30.5
        
        # Convert to gRPC timeout string
        timeout_string = create_grpc_timeout(original_timeout)
        
        # Parse back to float
        parsed_timeout = parse_grpc_timeout(timeout_string)
        
        # Should be approximately equal (allowing for precision loss)
        assert abs(parsed_timeout - original_timeout) < 0.1
        
        # Test with various timeout values
        test_timeouts = [0.001, 1.0, 30.0, 60.0, 3600.0]
        
        for timeout in test_timeouts:
            timeout_str = create_grpc_timeout(timeout)
            parsed = parse_grpc_timeout(timeout_str)
            assert abs(parsed - timeout) < 0.1


if __name__ == "__main__":
    pytest.main([__file__])