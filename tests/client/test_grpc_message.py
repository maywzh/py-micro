"""Tests for gRPC message handling implementation.

This module contains unit tests for the gRPC message handling functionality,
testing message creation, marshaling, unmarshaling, and validation.
"""

import pytest
import json
from datetime import datetime, timezone
from unittest.mock import Mock, patch
from typing import Any, Dict, List, Optional

from py_micro.client.grpc_message import (
    GrpcMessageHeader, GrpcMessage, GrpcRequestMessage, GrpcResponseMessage,
    GrpcStreamMessage, GrpcMessageFactory, GrpcMessageValidator,
    new_grpc_request_message, new_grpc_response_message, new_grpc_stream_message,
    validate_grpc_message
)


class TestGrpcMessageHeader:
    """Test cases for GrpcMessageHeader."""
    
    def test_init_defaults(self):
        """Test default initialization."""
        header = GrpcMessageHeader()
        
        assert header.content_type == "application/json"
        assert header.content_encoding is None
        assert header.content_length is None
        assert header.message_id is not None  # Should be auto-generated
        assert header.correlation_id is None
        assert header.timestamp is not None  # Should be auto-generated
        assert header.ttl is None
        assert header.priority == 0
        assert header.headers == {}
    
    def test_init_custom(self):
        """Test initialization with custom values."""
        timestamp = datetime.now(timezone.utc)
        headers = {"custom-header": "value"}
        
        header = GrpcMessageHeader(
            content_type="application/protobuf",
            content_encoding="gzip",
            content_length=1024,
            message_id="msg_123",
            correlation_id="corr_456",
            timestamp=timestamp,
            ttl=300,
            priority=5,
            headers=headers
        )
        
        assert header.content_type == "application/protobuf"
        assert header.content_encoding == "gzip"
        assert header.content_length == 1024
        assert header.message_id == "msg_123"
        assert header.correlation_id == "corr_456"
        assert header.timestamp == timestamp
        assert header.ttl == 300
        assert header.priority == 5
        assert header.headers == headers
    
    def test_to_dict(self):
        """Test conversion to dictionary."""
        timestamp = datetime.now(timezone.utc)
        header = GrpcMessageHeader(
            content_type="application/json",
            message_id="msg_123",
            timestamp=timestamp,
            headers={"key": "value"}
        )
        
        result = header.to_dict()
        
        assert result["content_type"] == "application/json"
        assert result["message_id"] == "msg_123"
        assert result["timestamp"] == timestamp.isoformat()
        assert result["headers"] == {"key": "value"}
    
    def test_from_dict(self):
        """Test creation from dictionary."""
        timestamp = datetime.now(timezone.utc)
        data = {
            "content_type": "application/protobuf",
            "content_encoding": "gzip",
            "content_length": 1024,
            "message_id": "msg_123",
            "correlation_id": "corr_456",
            "timestamp": timestamp.isoformat(),
            "ttl": 300,
            "priority": 5,
            "headers": {"key": "value"}
        }
        
        header = GrpcMessageHeader.from_dict(data)
        
        assert header.content_type == "application/protobuf"
        assert header.content_encoding == "gzip"
        assert header.content_length == 1024
        assert header.message_id == "msg_123"
        assert header.correlation_id == "corr_456"
        assert abs((header.timestamp - timestamp).total_seconds()) < 1
        assert header.ttl == 300
        assert header.priority == 5
        assert header.headers == {"key": "value"}
    
    def test_clone(self):
        """Test cloning header."""
        original = GrpcMessageHeader(
            content_type="application/json",
            message_id="msg_123",
            headers={"key": "value"}
        )
        
        cloned = original.clone()
        
        assert cloned.content_type == original.content_type
        assert cloned.message_id == original.message_id
        assert cloned.headers == original.headers
        assert cloned is not original
        assert cloned.headers is not original.headers
    
    def test_is_expired(self):
        """Test expiration check."""
        # Non-expiring header
        header = GrpcMessageHeader()
        assert not header.is_expired()
        
        # Expired header
        expired_header = GrpcMessageHeader(ttl=1)
        import time
        time.sleep(1.1)
        assert expired_header.is_expired()
        
        # Non-expired header
        fresh_header = GrpcMessageHeader(ttl=60)
        assert not fresh_header.is_expired()


class TestGrpcMessage:
    """Test cases for GrpcMessage abstract base class."""
    
    def test_cannot_instantiate_abstract_class(self):
        """Test that GrpcMessage cannot be instantiated directly."""
        with pytest.raises(TypeError):
            GrpcMessage()
    
    def test_abstract_methods_defined(self):
        """Test that all abstract methods are defined."""
        abstract_methods = GrpcMessage.__abstractmethods__
        expected_methods = {
            'marshal', 'unmarshal', 'get_message_type', 'validate'
        }
        
        assert abstract_methods == expected_methods


class TestGrpcRequestMessage:
    """Test cases for GrpcRequestMessage."""
    
    def test_init_minimal(self):
        """Test initialization with minimal parameters."""
        payload = {"user_id": 123, "name": "John"}
        message = GrpcRequestMessage(payload=payload)
        
        assert message.payload == payload
        assert isinstance(message.header, GrpcMessageHeader)
        assert message.service is None
        assert message.method is None
        assert message.endpoint is None
        assert message.timeout is None
        assert message.metadata == {}
    
    def test_init_full(self):
        """Test initialization with all parameters."""
        payload = {"user_id": 123}
        header = GrpcMessageHeader(content_type="application/protobuf")
        metadata = {"trace-id": "abc123"}
        
        message = GrpcRequestMessage(
            payload=payload,
            header=header,
            service="UserService",
            method="GetUser",
            endpoint="/user.UserService/GetUser",
            timeout=30.0,
            metadata=metadata
        )
        
        assert message.payload == payload
        assert message.header == header
        assert message.service == "UserService"
        assert message.method == "GetUser"
        assert message.endpoint == "/user.UserService/GetUser"
        assert message.timeout == 30.0
        assert message.metadata == metadata
    
    def test_marshal_json(self):
        """Test marshaling to JSON."""
        payload = {"user_id": 123, "name": "John"}
        message = GrpcRequestMessage(payload=payload)
        
        result = message.marshal()
        
        assert isinstance(result, bytes)
        decoded = json.loads(result.decode('utf-8'))
        assert decoded == payload
    
    def test_marshal_protobuf(self):
        """Test marshaling to protobuf."""
        payload = {"user_id": 123, "name": "John"}
        header = GrpcMessageHeader(content_type="application/protobuf")
        message = GrpcRequestMessage(payload=payload, header=header)
        
        with patch('py_micro.client.grpc_codec.get_grpc_codec') as mock_get_codec:
            mock_codec = Mock()
            mock_codec.encode.return_value = b"protobuf_data"
            mock_get_codec.return_value = mock_codec
            
            result = message.marshal()
            
            assert result == b"protobuf_data"
            mock_codec.encode.assert_called_once_with(payload)
    
    def test_unmarshal_json(self):
        """Test unmarshaling from JSON."""
        payload = {"user_id": 123, "name": "John"}
        data = json.dumps(payload).encode('utf-8')
        
        message = GrpcRequestMessage.unmarshal(data)
        
        assert message.payload == payload
        assert message.header.content_type == "application/json"
    
    def test_unmarshal_protobuf(self):
        """Test unmarshaling from protobuf."""
        payload = {"user_id": 123, "name": "John"}
        data = b"protobuf_data"
        
        with patch('py_micro.client.grpc_codec.get_grpc_codec') as mock_get_codec:
            mock_codec = Mock()
            mock_codec.decode.return_value = payload
            mock_get_codec.return_value = mock_codec
            
            message = GrpcRequestMessage.unmarshal(data, content_type="application/protobuf")
            
            assert message.payload == payload
            assert message.header.content_type == "application/protobuf"
            mock_codec.decode.assert_called_once_with(data)
    
    def test_get_message_type(self):
        """Test getting message type."""
        message = GrpcRequestMessage(payload={})
        assert message.get_message_type() == "request"
    
    def test_validate_success(self):
        """Test successful validation."""
        payload = {"user_id": 123, "name": "John"}
        message = GrpcRequestMessage(
            payload=payload,
            service="UserService",
            method="GetUser"
        )
        
        # Should not raise any exception
        message.validate()
    
    def test_validate_missing_payload(self):
        """Test validation with missing payload."""
        message = GrpcRequestMessage(payload=None)
        
        with pytest.raises(ValueError, match="Request payload is required"):
            message.validate()
    
    def test_validate_empty_service(self):
        """Test validation with empty service."""
        message = GrpcRequestMessage(payload={}, service="")
        
        with pytest.raises(ValueError, match="Service name cannot be empty"):
            message.validate()
    
    def test_validate_empty_method(self):
        """Test validation with empty method."""
        message = GrpcRequestMessage(payload={}, method="")
        
        with pytest.raises(ValueError, match="Method name cannot be empty"):
            message.validate()
    
    def test_validate_invalid_timeout(self):
        """Test validation with invalid timeout."""
        message = GrpcRequestMessage(payload={}, timeout=-1.0)
        
        with pytest.raises(ValueError, match="Timeout must be positive"):
            message.validate()
    
    def test_clone(self):
        """Test cloning message."""
        payload = {"user_id": 123}
        metadata = {"trace-id": "abc"}
        original = GrpcRequestMessage(
            payload=payload,
            service="UserService",
            method="GetUser",
            metadata=metadata
        )
        
        cloned = original.clone()
        
        assert cloned.payload == original.payload
        assert cloned.service == original.service
        assert cloned.method == original.method
        assert cloned.metadata == original.metadata
        assert cloned is not original
        assert cloned.payload is not original.payload
        assert cloned.metadata is not original.metadata
    
    def test_to_dict(self):
        """Test conversion to dictionary."""
        payload = {"user_id": 123}
        message = GrpcRequestMessage(
            payload=payload,
            service="UserService",
            method="GetUser",
            timeout=30.0
        )
        
        result = message.to_dict()
        
        assert result["payload"] == payload
        assert result["service"] == "UserService"
        assert result["method"] == "GetUser"
        assert result["timeout"] == 30.0
        assert "header" in result
    
    def test_str_representation(self):
        """Test string representation."""
        message = GrpcRequestMessage(
            payload={"user_id": 123},
            service="UserService",
            method="GetUser"
        )
        
        result = str(message)
        assert "GrpcRequestMessage" in result
        assert "UserService" in result
        assert "GetUser" in result


class TestGrpcResponseMessage:
    """Test cases for GrpcResponseMessage."""
    
    def test_init_minimal(self):
        """Test initialization with minimal parameters."""
        payload = {"user_id": 123, "name": "John"}
        message = GrpcResponseMessage(payload=payload)
        
        assert message.payload == payload
        assert isinstance(message.header, GrpcMessageHeader)
        assert message.status_code == 0  # OK
        assert message.status_message is None
        assert message.error is None
        assert message.metadata == {}
    
    def test_init_full(self):
        """Test initialization with all parameters."""
        payload = {"user_id": 123}
        header = GrpcMessageHeader(content_type="application/protobuf")
        error = {"code": "NOT_FOUND", "message": "User not found"}
        metadata = {"trace-id": "abc123"}
        
        message = GrpcResponseMessage(
            payload=payload,
            header=header,
            status_code=5,  # NOT_FOUND
            status_message="User not found",
            error=error,
            metadata=metadata
        )
        
        assert message.payload == payload
        assert message.header == header
        assert message.status_code == 5
        assert message.status_message == "User not found"
        assert message.error == error
        assert message.metadata == metadata
    
    def test_is_success(self):
        """Test success status check."""
        success_message = GrpcResponseMessage(payload={}, status_code=0)
        error_message = GrpcResponseMessage(payload={}, status_code=5)
        
        assert success_message.is_success()
        assert not error_message.is_success()
    
    def test_is_error(self):
        """Test error status check."""
        success_message = GrpcResponseMessage(payload={}, status_code=0)
        error_message = GrpcResponseMessage(payload={}, status_code=5)
        
        assert not success_message.is_error()
        assert error_message.is_error()
    
    def test_get_message_type(self):
        """Test getting message type."""
        message = GrpcResponseMessage(payload={})
        assert message.get_message_type() == "response"
    
    def test_validate_success(self):
        """Test successful validation."""
        message = GrpcResponseMessage(
            payload={"user_id": 123},
            status_code=0
        )
        
        # Should not raise any exception
        message.validate()
    
    def test_validate_invalid_status_code(self):
        """Test validation with invalid status code."""
        message = GrpcResponseMessage(payload={}, status_code=-1)
        
        with pytest.raises(ValueError, match="Status code must be non-negative"):
            message.validate()
    
    def test_marshal_unmarshal_roundtrip(self):
        """Test marshal/unmarshal roundtrip."""
        payload = {"user_id": 123, "name": "John"}
        original = GrpcResponseMessage(
            payload=payload,
            status_code=0,
            status_message="OK"
        )
        
        # Marshal
        data = original.marshal()
        
        # Unmarshal
        restored = GrpcResponseMessage.unmarshal(data)
        
        assert restored.payload == original.payload
        assert restored.status_code == original.status_code
        assert restored.status_message == original.status_message


class TestGrpcStreamMessage:
    """Test cases for GrpcStreamMessage."""
    
    def test_init_minimal(self):
        """Test initialization with minimal parameters."""
        payload = {"chunk": "data"}
        message = GrpcStreamMessage(payload=payload)
        
        assert message.payload == payload
        assert isinstance(message.header, GrpcMessageHeader)
        assert message.stream_id is None
        assert message.sequence_number == 0
        assert message.is_end_of_stream is False
        assert message.metadata == {}
    
    def test_init_full(self):
        """Test initialization with all parameters."""
        payload = {"chunk": "data"}
        header = GrpcMessageHeader(content_type="application/protobuf")
        metadata = {"trace-id": "abc123"}
        
        message = GrpcStreamMessage(
            payload=payload,
            header=header,
            stream_id="stream_123",
            sequence_number=5,
            is_end_of_stream=True,
            metadata=metadata
        )
        
        assert message.payload == payload
        assert message.header == header
        assert message.stream_id == "stream_123"
        assert message.sequence_number == 5
        assert message.is_end_of_stream is True
        assert message.metadata == metadata
    
    def test_get_message_type(self):
        """Test getting message type."""
        message = GrpcStreamMessage(payload={})
        assert message.get_message_type() == "stream"
    
    def test_validate_success(self):
        """Test successful validation."""
        message = GrpcStreamMessage(
            payload={"chunk": "data"},
            sequence_number=1
        )
        
        # Should not raise any exception
        message.validate()
    
    def test_validate_invalid_sequence_number(self):
        """Test validation with invalid sequence number."""
        message = GrpcStreamMessage(payload={}, sequence_number=-1)
        
        with pytest.raises(ValueError, match="Sequence number must be non-negative"):
            message.validate()
    
    def test_is_final_message(self):
        """Test final message check."""
        regular_message = GrpcStreamMessage(payload={}, is_end_of_stream=False)
        final_message = GrpcStreamMessage(payload={}, is_end_of_stream=True)
        
        assert not regular_message.is_final_message()
        assert final_message.is_final_message()
    
    def test_create_end_of_stream_message(self):
        """Test creating end-of-stream message."""
        message = GrpcStreamMessage.create_end_of_stream_message(
            stream_id="stream_123",
            sequence_number=10
        )
        
        assert message.stream_id == "stream_123"
        assert message.sequence_number == 10
        assert message.is_end_of_stream is True
        assert message.payload is None


class TestGrpcMessageFactory:
    """Test cases for GrpcMessageFactory."""
    
    def test_create_request_message(self):
        """Test creating request message."""
        factory = GrpcMessageFactory()
        payload = {"user_id": 123}
        
        message = factory.create_request_message(
            payload=payload,
            service="UserService",
            method="GetUser"
        )
        
        assert isinstance(message, GrpcRequestMessage)
        assert message.payload == payload
        assert message.service == "UserService"
        assert message.method == "GetUser"
    
    def test_create_response_message(self):
        """Test creating response message."""
        factory = GrpcMessageFactory()
        payload = {"user_id": 123, "name": "John"}
        
        message = factory.create_response_message(
            payload=payload,
            status_code=0
        )
        
        assert isinstance(message, GrpcResponseMessage)
        assert message.payload == payload
        assert message.status_code == 0
    
    def test_create_stream_message(self):
        """Test creating stream message."""
        factory = GrpcMessageFactory()
        payload = {"chunk": "data"}
        
        message = factory.create_stream_message(
            payload=payload,
            stream_id="stream_123",
            sequence_number=1
        )
        
        assert isinstance(message, GrpcStreamMessage)
        assert message.payload == payload
        assert message.stream_id == "stream_123"
        assert message.sequence_number == 1
    
    def test_create_error_response(self):
        """Test creating error response."""
        factory = GrpcMessageFactory()
        error = {"code": "NOT_FOUND", "message": "User not found"}
        
        message = factory.create_error_response(
            error=error,
            status_code=5,
            status_message="User not found"
        )
        
        assert isinstance(message, GrpcResponseMessage)
        assert message.error == error
        assert message.status_code == 5
        assert message.status_message == "User not found"
        assert message.is_error()
    
    def test_parse_message_request(self):
        """Test parsing request message."""
        factory = GrpcMessageFactory()
        payload = {"user_id": 123}
        data = json.dumps(payload).encode('utf-8')
        
        message = factory.parse_message(data, message_type="request")
        
        assert isinstance(message, GrpcRequestMessage)
        assert message.payload == payload
    
    def test_parse_message_response(self):
        """Test parsing response message."""
        factory = GrpcMessageFactory()
        payload = {"user_id": 123, "name": "John"}
        data = json.dumps(payload).encode('utf-8')
        
        message = factory.parse_message(data, message_type="response")
        
        assert isinstance(message, GrpcResponseMessage)
        assert message.payload == payload
    
    def test_parse_message_stream(self):
        """Test parsing stream message."""
        factory = GrpcMessageFactory()
        payload = {"chunk": "data"}
        data = json.dumps(payload).encode('utf-8')
        
        message = factory.parse_message(data, message_type="stream")
        
        assert isinstance(message, GrpcStreamMessage)
        assert message.payload == payload
    
    def test_parse_message_invalid_type(self):
        """Test parsing with invalid message type."""
        factory = GrpcMessageFactory()
        data = b"test_data"
        
        with pytest.raises(ValueError, match="Unknown message type"):
            factory.parse_message(data, message_type="invalid")


class TestGrpcMessageValidator:
    """Test cases for GrpcMessageValidator."""
    
    def test_validate_request_message_success(self):
        """Test successful request message validation."""
        validator = GrpcMessageValidator()
        message = GrpcRequestMessage(
            payload={"user_id": 123},
            service="UserService",
            method="GetUser"
        )
        
        # Should not raise any exception
        validator.validate_message(message)
    
    def test_validate_response_message_success(self):
        """Test successful response message validation."""
        validator = GrpcMessageValidator()
        message = GrpcResponseMessage(
            payload={"user_id": 123, "name": "John"},
            status_code=0
        )
        
        # Should not raise any exception
        validator.validate_message(message)
    
    def test_validate_stream_message_success(self):
        """Test successful stream message validation."""
        validator = GrpcMessageValidator()
        message = GrpcStreamMessage(
            payload={"chunk": "data"},
            sequence_number=1
        )
        
        # Should not raise any exception
        validator.validate_message(message)
    
    def test_validate_message_with_schema(self):
        """Test message validation with schema."""
        validator = GrpcMessageValidator()
        schema = {
            "type": "object",
            "properties": {
                "user_id": {"type": "integer"},
                "name": {"type": "string"}
            },
            "required": ["user_id"]
        }
        
        # Valid message
        valid_message = GrpcRequestMessage(
            payload={"user_id": 123, "name": "John"},
            service="UserService",
            method="GetUser"
        )
        
        validator.validate_message(valid_message, schema=schema)
        
        # Invalid message
        invalid_message = GrpcRequestMessage(
            payload={"name": "John"},  # Missing required user_id
            service="UserService",
            method="GetUser"
        )
        
        with pytest.raises(ValueError, match="Message validation failed"):
            validator.validate_message(invalid_message, schema=schema)
    
    def test_validate_header(self):
        """Test header validation."""
        validator = GrpcMessageValidator()
        
        # Valid header
        valid_header = GrpcMessageHeader(
            content_type="application/json",
            message_id="msg_123"
        )
        
        validator.validate_header(valid_header)
        
        # Invalid header (empty message_id)
        invalid_header = GrpcMessageHeader(
            content_type="application/json",
            message_id=""
        )
        
        with pytest.raises(ValueError, match="Message ID cannot be empty"):
            validator.validate_header(invalid_header)
    
    def test_validate_payload(self):
        """Test payload validation."""
        validator = GrpcMessageValidator()
        
        # Valid payloads
        validator.validate_payload({"key": "value"})
        validator.validate_payload([1, 2, 3])
        validator.validate_payload("string")
        validator.validate_payload(123)
        
        # Invalid payload (function)
        with pytest.raises(ValueError, match="Payload must be JSON serializable"):
            validator.validate_payload(lambda x: x)


class TestGrpcMessageFactoryFunctions:
    """Test cases for factory functions."""
    
    def test_new_grpc_request_message(self):
        """Test creating new request message."""
        payload = {"user_id": 123}
        message = new_grpc_request_message(
            payload=payload,
            service="UserService",
            method="GetUser"
        )
        
        assert isinstance(message, GrpcRequestMessage)
        assert message.payload == payload
        assert message.service == "UserService"
        assert message.method == "GetUser"
    
    def test_new_grpc_response_message(self):
        """Test creating new response message."""
        payload = {"user_id": 123, "name": "John"}
        message = new_grpc_response_message(
            payload=payload,
            status_code=0
        )
        
        assert isinstance(message, GrpcResponseMessage)
        assert message.payload == payload
        assert message.status_code == 0
    
    def test_new_grpc_stream_message(self):
        """Test creating new stream message."""
        payload = {"chunk": "data"}
        message = new_grpc_stream_message(
            payload=payload,
            stream_id="stream_123"
        )
        
        assert isinstance(message, GrpcStreamMessage)
        assert message.payload == payload
        assert message.stream_id == "stream_123"
    
    def test_validate_grpc_message(self):
        """Test message validation function."""
        message = GrpcRequestMessage(
            payload={"user_id": 123},
            service="UserService",
            method="GetUser"
        )
        
        # Should not raise any exception
        validate_grpc_message(message)
        
        # Test with invalid message
        invalid_message = GrpcRequestMessage(payload=None)
        
        with pytest.raises(ValueError):
            validate_grpc_message(invalid_message)


class TestGrpcMessageIntegration:
    """Integration tests for gRPC message functionality."""
    
    def test_message_lifecycle(self):
        """Test complete message lifecycle."""
        # Create request message
        request_payload = {"user_id": 123}
        request = new_grpc_request_message(
            payload=request_payload,
            service="UserService",
            method="GetUser",
            timeout=30.0
        )
        
        # Validate request
        validate_grpc_message(request)
        
        # Marshal request
        request_data = request.marshal()
        assert isinstance(request_data, bytes)
        
        # Unmarshal request
        restored_request = GrpcRequestMessage.unmarshal(request_data)
        assert restored_request.payload == request.payload
        
        # Create response message
        response_payload = {"user_id": 123, "name": "John", "email": "john@example.com"}
        response = new_grpc_response_message(
            payload=response_payload,
            status_code=0,
            status_message="OK"
        )
        
        # Validate response
        validate_grpc_message(response)
        
        # Marshal response
        response_data = response.marshal()
        assert isinstance(response_data, bytes)
        
        # Unmarshal response
        restored_response = GrpcResponseMessage.unmarshal(response_data)
        assert restored_response.payload == response.payload
        assert restored_response.is_success()
    
    def test_stream_message_sequence(self):
        """Test stream message sequence."""
        stream_id = "stream_123"
        messages = []
        
        # Create stream messages
        for i in range(5):
            payload = {"chunk": f"data_{i}", "index": i}
            message = new_grpc_stream_message(
                payload=payload,
                stream_id=stream_id,
                sequence_number=i
            )
            messages.append(message)
        
        # Create end-of-stream message
        end_message = GrpcStreamMessage.create_end_of_stream_message(
            stream_id=stream_id,
            sequence_number=5
        )
        messages.append(end_message)
        
        # Validate all messages
        for message in messages:
            validate_grpc_message(message)
        
        # Check sequence
        for i, message in enumerate(messages[:-1]):
            assert message.sequence_number == i
            assert not message.is_final_message()
        
        # Check end message
        assert end_message.is_final_message()
        assert end_message.sequence_number == 5
    
    def test_error_handling_workflow(self):
        """Test error handling workflow."""
        factory = GrpcMessageFactory()
        
        # Create error response
        error = {
            "code": "NOT_FOUND",
            "message": "User not found",
            "details": [{"field": "user_id", "value": "123"}]
        }
        
        error_response = factory.create_error_response(
            error=error,
            status_code=5,  # NOT_FOUND
            status_message="User not found"
        )
        
        # Validate error response
        validate_grpc_message(error_response)
        
        # Check error properties
        assert error_response.is_error()
        assert not error_response.is_success()
        assert error_response.error == error
        
        # Marshal and unmarshal
        data = error_response.marshal()
        restored = GrpcResponseMessage.unmarshal(data)
        
        assert restored.is_error()
        assert restored.error == error
        assert restored.status_code == 5


if __name__ == "__main__":
    pytest.main([__file__])