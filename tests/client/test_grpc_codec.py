"""Tests for gRPC codec implementation.

This module contains unit tests for the gRPC codec functionality,
testing encoding and decoding operations for different data formats.
"""

import pytest
import json
from unittest.mock import Mock, patch
from typing import Any, Dict

from py_micro.client.grpc_codec import (
    GrpcCodec, JsonGrpcCodec, ProtobufGrpcCodec, BytesGrpcCodec,
    GrpcCodecRegistry, get_grpc_codec
)


class TestGrpcCodec:
    """Test cases for GrpcCodec abstract base class."""
    
    def test_abstract_methods(self):
        """Test that GrpcCodec cannot be instantiated directly."""
        with pytest.raises(TypeError):
            GrpcCodec()


class TestJsonGrpcCodec:
    """Test cases for JsonGrpcCodec."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.codec = JsonGrpcCodec()
    
    def test_content_type(self):
        """Test content type property."""
        assert self.codec.content_type == "application/json"
    
    def test_encode_dict(self):
        """Test encoding dictionary data."""
        data = {"key": "value", "number": 42, "nested": {"inner": "data"}}
        
        encoded = self.codec.encode(data)
        
        assert isinstance(encoded, bytes)
        # Verify it's valid JSON
        decoded = json.loads(encoded.decode('utf-8'))
        assert decoded == data
    
    def test_encode_list(self):
        """Test encoding list data."""
        data = [1, 2, 3, {"key": "value"}]
        
        encoded = self.codec.encode(data)
        
        assert isinstance(encoded, bytes)
        decoded = json.loads(encoded.decode('utf-8'))
        assert decoded == data
    
    def test_encode_primitive(self):
        """Test encoding primitive data types."""
        # String
        encoded = self.codec.encode("hello")
        assert json.loads(encoded.decode('utf-8')) == "hello"
        
        # Number
        encoded = self.codec.encode(42)
        assert json.loads(encoded.decode('utf-8')) == 42
        
        # Boolean
        encoded = self.codec.encode(True)
        assert json.loads(encoded.decode('utf-8')) is True
        
        # None
        encoded = self.codec.encode(None)
        assert json.loads(encoded.decode('utf-8')) is None
    
    def test_encode_bytes_input(self):
        """Test encoding bytes input."""
        data = b'{"key": "value"}'
        
        encoded = self.codec.encode(data)
        
        assert isinstance(encoded, bytes)
        assert encoded == data
    
    def test_encode_string_input(self):
        """Test encoding string input."""
        data = '{"key": "value"}'
        
        encoded = self.codec.encode(data)
        
        assert isinstance(encoded, bytes)
        assert encoded == data.encode('utf-8')
    
    def test_encode_error(self):
        """Test encoding error handling."""
        # Object that can't be JSON serialized
        class NonSerializable:
            pass
        
        with pytest.raises(Exception):  # Could be TypeError or ValueError
            self.codec.encode(NonSerializable())
    
    def test_decode_valid_json(self):
        """Test decoding valid JSON data."""
        data = {"key": "value", "number": 42}
        json_bytes = json.dumps(data).encode('utf-8')
        
        decoded = self.codec.decode(json_bytes)
        
        assert decoded == data
    
    def test_decode_string_input(self):
        """Test decoding string input."""
        data = {"key": "value"}
        json_string = json.dumps(data)
        
        decoded = self.codec.decode(json_string)
        
        assert decoded == data
    
    def test_decode_invalid_json(self):
        """Test decoding invalid JSON."""
        invalid_json = b'{"key": invalid}'
        
        with pytest.raises(json.JSONDecodeError):
            self.codec.decode(invalid_json)
    
    def test_decode_empty_data(self):
        """Test decoding empty data."""
        decoded = self.codec.decode(b'')
        assert decoded is None
        
        decoded = self.codec.decode('')
        assert decoded is None
    
    def test_roundtrip(self):
        """Test encode-decode roundtrip."""
        original_data = {
            "string": "hello",
            "number": 42,
            "boolean": True,
            "null": None,
            "array": [1, 2, 3],
            "object": {"nested": "value"}
        }
        
        encoded = self.codec.encode(original_data)
        decoded = self.codec.decode(encoded)
        
        assert decoded == original_data


class TestProtobufGrpcCodec:
    """Test cases for ProtobufGrpcCodec."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.codec = ProtobufGrpcCodec()
    
    def test_content_type(self):
        """Test content type property."""
        assert self.codec.content_type == "application/protobuf"
    
    def test_encode_bytes(self):
        """Test encoding bytes data."""
        data = b'\x08\x96\x01'  # Example protobuf bytes
        
        encoded = self.codec.encode(data)
        
        assert isinstance(encoded, bytes)
        assert encoded == data
    
    def test_encode_protobuf_message(self):
        """Test encoding protobuf message object."""
        # Mock protobuf message
        mock_message = Mock()
        mock_message.SerializeToString.return_value = b'\x08\x96\x01'
        
        encoded = self.codec.encode(mock_message)
        
        assert isinstance(encoded, bytes)
        assert encoded == b'\x08\x96\x01'
        mock_message.SerializeToString.assert_called_once()
    
    def test_encode_dict_fallback(self):
        """Test encoding dict falls back to JSON."""
        data = {"key": "value"}
        
        encoded = self.codec.encode(data)
        
        assert isinstance(encoded, bytes)
        # Should be JSON encoded
        decoded = json.loads(encoded.decode('utf-8'))
        assert decoded == data
    
    def test_decode_bytes(self):
        """Test decoding bytes data."""
        data = b'\x08\x96\x01'
        
        decoded = self.codec.decode(data)
        
        assert decoded == data
    
    def test_decode_string(self):
        """Test decoding string data."""
        data = "test string"
        
        decoded = self.codec.decode(data)
        
        assert decoded == data.encode('utf-8')
    
    def test_decode_empty_data(self):
        """Test decoding empty data."""
        decoded = self.codec.decode(b'')
        assert decoded == b''
        
        decoded = self.codec.decode('')
        assert decoded == b''


class TestBytesGrpcCodec:
    """Test cases for BytesGrpcCodec."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.codec = BytesGrpcCodec()
    
    def test_content_type(self):
        """Test content type property."""
        assert self.codec.content_type == "application/octet-stream"
    
    def test_encode_bytes(self):
        """Test encoding bytes data."""
        data = b'\x00\x01\x02\x03'
        
        encoded = self.codec.encode(data)
        
        assert isinstance(encoded, bytes)
        assert encoded == data
    
    def test_encode_string(self):
        """Test encoding string data."""
        data = "hello world"
        
        encoded = self.codec.encode(data)
        
        assert isinstance(encoded, bytes)
        assert encoded == data.encode('utf-8')
    
    def test_encode_other_types(self):
        """Test encoding other data types."""
        # Should convert to string then bytes
        encoded = self.codec.encode(42)
        assert encoded == b'42'
        
        encoded = self.codec.encode(True)
        assert encoded == b'True'
        
        encoded = self.codec.encode([1, 2, 3])
        assert encoded == b'[1, 2, 3]'
    
    def test_decode_bytes(self):
        """Test decoding bytes data."""
        data = b'\x00\x01\x02\x03'
        
        decoded = self.codec.decode(data)
        
        assert decoded == data
    
    def test_decode_string(self):
        """Test decoding string data."""
        data = "hello world"
        
        decoded = self.codec.decode(data)
        
        assert decoded == data.encode('utf-8')
    
    def test_decode_empty_data(self):
        """Test decoding empty data."""
        decoded = self.codec.decode(b'')
        assert decoded == b''
        
        decoded = self.codec.decode('')
        assert decoded == b''
    
    def test_roundtrip(self):
        """Test encode-decode roundtrip."""
        original_data = b'\x00\x01\x02\x03\xff'
        
        encoded = self.codec.encode(original_data)
        decoded = self.codec.decode(encoded)
        
        assert decoded == original_data


class TestGrpcCodecRegistry:
    """Test cases for GrpcCodecRegistry."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.registry = GrpcCodecRegistry()
    
    def test_default_codecs(self):
        """Test default codec registration."""
        # Should have default codecs registered
        json_codec = self.registry.get_codec("application/json")
        assert isinstance(json_codec, JsonGrpcCodec)
        
        protobuf_codec = self.registry.get_codec("application/protobuf")
        assert isinstance(protobuf_codec, ProtobufGrpcCodec)
        
        bytes_codec = self.registry.get_codec("application/octet-stream")
        assert isinstance(bytes_codec, BytesGrpcCodec)
    
    def test_register_codec(self):
        """Test registering custom codec."""
        # Create custom codec
        class CustomCodec(GrpcCodec):
            @property
            def content_type(self) -> str:
                return "application/custom"
            
            def encode(self, data: Any) -> bytes:
                return b'custom'
            
            def decode(self, data: bytes) -> Any:
                return "custom"
        
        custom_codec = CustomCodec()
        self.registry.register_codec("application/custom", custom_codec)
        
        retrieved_codec = self.registry.get_codec("application/custom")
        assert retrieved_codec == custom_codec
    
    def test_get_codec_unknown(self):
        """Test getting unknown codec."""
        with pytest.raises(ValueError, match="Unknown content type"):
            self.registry.get_codec("application/unknown")
    
    def test_get_codec_case_insensitive(self):
        """Test codec retrieval is case insensitive."""
        json_codec1 = self.registry.get_codec("application/json")
        json_codec2 = self.registry.get_codec("APPLICATION/JSON")
        json_codec3 = self.registry.get_codec("Application/Json")
        
        assert type(json_codec1) == type(json_codec2) == type(json_codec3)
    
    def test_list_codecs(self):
        """Test listing available codecs."""
        codecs = self.registry.list_codecs()
        
        assert "application/json" in codecs
        assert "application/protobuf" in codecs
        assert "application/octet-stream" in codecs
        assert len(codecs) >= 3
    
    def test_has_codec(self):
        """Test checking codec existence."""
        assert self.registry.has_codec("application/json")
        assert self.registry.has_codec("application/protobuf")
        assert not self.registry.has_codec("application/unknown")
    
    def test_unregister_codec(self):
        """Test unregistering codec."""
        # Register a custom codec first
        class TempCodec(GrpcCodec):
            @property
            def content_type(self) -> str:
                return "application/temp"
            
            def encode(self, data: Any) -> bytes:
                return b'temp'
            
            def decode(self, data: bytes) -> Any:
                return "temp"
        
        self.registry.register_codec("application/temp", TempCodec())
        assert self.registry.has_codec("application/temp")
        
        # Unregister it
        self.registry.unregister_codec("application/temp")
        assert not self.registry.has_codec("application/temp")
    
    def test_unregister_unknown_codec(self):
        """Test unregistering unknown codec."""
        # Should not raise an error
        self.registry.unregister_codec("application/unknown")


class TestGetGrpcCodec:
    """Test cases for get_grpc_codec function."""
    
    def test_get_json_codec(self):
        """Test getting JSON codec."""
        codec = get_grpc_codec("application/json")
        assert isinstance(codec, JsonGrpcCodec)
    
    def test_get_protobuf_codec(self):
        """Test getting Protobuf codec."""
        codec = get_grpc_codec("application/protobuf")
        assert isinstance(codec, ProtobufGrpcCodec)
    
    def test_get_bytes_codec(self):
        """Test getting bytes codec."""
        codec = get_grpc_codec("application/octet-stream")
        assert isinstance(codec, BytesGrpcCodec)
    
    def test_get_default_codec(self):
        """Test getting default codec."""
        codec = get_grpc_codec()
        assert isinstance(codec, JsonGrpcCodec)
    
    def test_get_unknown_codec(self):
        """Test getting unknown codec."""
        with pytest.raises(ValueError):
            get_grpc_codec("application/unknown")
    
    def test_codec_singleton(self):
        """Test that codecs are singletons."""
        codec1 = get_grpc_codec("application/json")
        codec2 = get_grpc_codec("application/json")
        
        # Should be the same instance (singleton pattern)
        assert codec1 is codec2


class TestCodecIntegration:
    """Integration tests for codec functionality."""
    
    def test_multiple_codecs_roundtrip(self):
        """Test roundtrip with multiple codecs."""
        test_data = {
            "string": "hello",
            "number": 42,
            "boolean": True,
            "array": [1, 2, 3]
        }
        
        # Test with JSON codec
        json_codec = JsonGrpcCodec()
        json_encoded = json_codec.encode(test_data)
        json_decoded = json_codec.decode(json_encoded)
        assert json_decoded == test_data
        
        # Test with bytes codec (will convert to string representation)
        bytes_codec = BytesGrpcCodec()
        bytes_encoded = bytes_codec.encode(str(test_data))
        bytes_decoded = bytes_codec.decode(bytes_encoded)
        assert isinstance(bytes_decoded, bytes)
    
    def test_codec_content_type_matching(self):
        """Test that codec content types match expectations."""
        registry = GrpcCodecRegistry()
        
        for content_type in ["application/json", "application/protobuf", "application/octet-stream"]:
            codec = registry.get_codec(content_type)
            assert codec.content_type.lower() == content_type.lower()


if __name__ == "__main__":
    pytest.main([__file__])