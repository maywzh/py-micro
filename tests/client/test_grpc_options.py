"""Tests for gRPC options configuration implementation.

This module contains unit tests for the gRPC options configuration functionality,
testing option creation, validation, and conversion to gRPC native options.
"""

import pytest
import grpc
from unittest.mock import Mock, patch
from typing import Any, Dict, List, Optional

from py_micro.client.grpc_options import (
    GrpcCompression, GrpcSecurity, GrpcTLSConfig, GrpcRetryConfig,
    GrpcCallOptions, GrpcChannelOptions, GrpcClientOptions,
    with_compression, with_timeout, with_metadata, with_credentials,
    with_retry, with_keepalive, with_max_message_size, with_user_agent,
    new_grpc_call_options, new_grpc_channel_options, new_grpc_client_options
)


class TestGrpcCompression:
    """Test cases for GrpcCompression enum."""
    
    def test_compression_values(self):
        """Test compression enum values."""
        assert GrpcCompression.NONE.value == "none"
        assert GrpcCompression.GZIP.value == "gzip"
        assert GrpcCompression.DEFLATE.value == "deflate"
    
    def test_to_grpc_compression(self):
        """Test conversion to gRPC compression."""
        assert GrpcCompression.NONE.to_grpc_compression() is None
        assert GrpcCompression.GZIP.to_grpc_compression() == grpc.Compression.Gzip
        assert GrpcCompression.DEFLATE.to_grpc_compression() == grpc.Compression.Deflate
    
    def test_from_string(self):
        """Test creation from string."""
        assert GrpcCompression.from_string("none") == GrpcCompression.NONE
        assert GrpcCompression.from_string("gzip") == GrpcCompression.GZIP
        assert GrpcCompression.from_string("deflate") == GrpcCompression.DEFLATE
        
        with pytest.raises(ValueError, match="Unknown compression"):
            GrpcCompression.from_string("invalid")


class TestGrpcSecurity:
    """Test cases for GrpcSecurity enum."""
    
    def test_security_values(self):
        """Test security enum values."""
        assert GrpcSecurity.INSECURE.value == "insecure"
        assert GrpcSecurity.TLS.value == "tls"
        assert GrpcSecurity.MTLS.value == "mtls"
    
    def test_from_string(self):
        """Test creation from string."""
        assert GrpcSecurity.from_string("insecure") == GrpcSecurity.INSECURE
        assert GrpcSecurity.from_string("tls") == GrpcSecurity.TLS
        assert GrpcSecurity.from_string("mtls") == GrpcSecurity.MTLS
        
        with pytest.raises(ValueError, match="Unknown security"):
            GrpcSecurity.from_string("invalid")


class TestGrpcTLSConfig:
    """Test cases for GrpcTLSConfig."""
    
    def test_init_defaults(self):
        """Test default initialization."""
        config = GrpcTLSConfig()
        
        assert config.cert_file is None
        assert config.key_file is None
        assert config.ca_file is None
        assert config.server_name is None
        assert config.insecure_skip_verify is False
        assert config.client_cert_data is None
        assert config.client_key_data is None
        assert config.ca_cert_data is None
    
    def test_init_custom(self):
        """Test initialization with custom values."""
        config = GrpcTLSConfig(
            cert_file="/path/to/cert.pem",
            key_file="/path/to/key.pem",
            ca_file="/path/to/ca.pem",
            server_name="example.com",
            insecure_skip_verify=True,
            client_cert_data=b"cert_data",
            client_key_data=b"key_data",
            ca_cert_data=b"ca_data"
        )
        
        assert config.cert_file == "/path/to/cert.pem"
        assert config.key_file == "/path/to/key.pem"
        assert config.ca_file == "/path/to/ca.pem"
        assert config.server_name == "example.com"
        assert config.insecure_skip_verify is True
        assert config.client_cert_data == b"cert_data"
        assert config.client_key_data == b"key_data"
        assert config.ca_cert_data == b"ca_data"
    
    def test_to_grpc_credentials_insecure(self):
        """Test conversion to insecure credentials."""
        config = GrpcTLSConfig()
        
        credentials = config.to_grpc_credentials()
        assert credentials is None
    
    def test_to_grpc_credentials_ssl(self):
        """Test conversion to SSL credentials."""
        config = GrpcTLSConfig(
            ca_cert_data=b"ca_data",
            client_cert_data=b"cert_data",
            client_key_data=b"key_data"
        )
        
        with patch('grpc.ssl_channel_credentials') as mock_ssl_creds:
            mock_credentials = Mock()
            mock_ssl_creds.return_value = mock_credentials
            
            credentials = config.to_grpc_credentials()
            
            assert credentials == mock_credentials
            mock_ssl_creds.assert_called_once_with(
                root_certificates=b"ca_data",
                private_key=b"key_data",
                certificate_chain=b"cert_data"
            )
    
    def test_load_from_files(self):
        """Test loading certificates from files."""
        config = GrpcTLSConfig(
            cert_file="cert.pem",
            key_file="key.pem",
            ca_file="ca.pem"
        )
        
        with patch('builtins.open', create=True) as mock_open:
            mock_open.return_value.__enter__.return_value.read.side_effect = [
                b"cert_data", b"key_data", b"ca_data"
            ]
            
            config.load_from_files()
            
            assert config.client_cert_data == b"cert_data"
            assert config.client_key_data == b"key_data"
            assert config.ca_cert_data == b"ca_data"
    
    def test_validate_success(self):
        """Test successful validation."""
        config = GrpcTLSConfig(
            client_cert_data=b"cert_data",
            client_key_data=b"key_data"
        )
        
        # Should not raise any exception
        config.validate()
    
    def test_validate_missing_key(self):
        """Test validation with missing key."""
        config = GrpcTLSConfig(client_cert_data=b"cert_data")
        
        with pytest.raises(ValueError, match="Client key is required when client certificate is provided"):
            config.validate()
    
    def test_validate_missing_cert(self):
        """Test validation with missing certificate."""
        config = GrpcTLSConfig(client_key_data=b"key_data")
        
        with pytest.raises(ValueError, match="Client certificate is required when client key is provided"):
            config.validate()


class TestGrpcRetryConfig:
    """Test cases for GrpcRetryConfig."""
    
    def test_init_defaults(self):
        """Test default initialization."""
        config = GrpcRetryConfig()
        
        assert config.max_attempts == 3
        assert config.initial_backoff == 1.0
        assert config.max_backoff == 60.0
        assert config.backoff_multiplier == 2.0
        assert config.retryable_status_codes == [
            grpc.StatusCode.UNAVAILABLE,
            grpc.StatusCode.DEADLINE_EXCEEDED,
            grpc.StatusCode.RESOURCE_EXHAUSTED,
            grpc.StatusCode.ABORTED,
            grpc.StatusCode.INTERNAL
        ]
    
    def test_init_custom(self):
        """Test initialization with custom values."""
        retryable_codes = [grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED]
        
        config = GrpcRetryConfig(
            max_attempts=5,
            initial_backoff=2.0,
            max_backoff=120.0,
            backoff_multiplier=1.5,
            retryable_status_codes=retryable_codes
        )
        
        assert config.max_attempts == 5
        assert config.initial_backoff == 2.0
        assert config.max_backoff == 120.0
        assert config.backoff_multiplier == 1.5
        assert config.retryable_status_codes == retryable_codes
    
    def test_calculate_backoff(self):
        """Test backoff calculation."""
        config = GrpcRetryConfig(
            initial_backoff=1.0,
            max_backoff=10.0,
            backoff_multiplier=2.0
        )
        
        assert config.calculate_backoff(0) == 1.0
        assert config.calculate_backoff(1) == 2.0
        assert config.calculate_backoff(2) == 4.0
        assert config.calculate_backoff(3) == 8.0
        assert config.calculate_backoff(4) == 10.0  # Capped at max_backoff
    
    def test_is_retryable_status(self):
        """Test retryable status check."""
        config = GrpcRetryConfig()
        
        assert config.is_retryable_status(grpc.StatusCode.UNAVAILABLE)
        assert config.is_retryable_status(grpc.StatusCode.DEADLINE_EXCEEDED)
        assert not config.is_retryable_status(grpc.StatusCode.NOT_FOUND)
        assert not config.is_retryable_status(grpc.StatusCode.INVALID_ARGUMENT)
    
    def test_validate_success(self):
        """Test successful validation."""
        config = GrpcRetryConfig(max_attempts=3, initial_backoff=1.0)
        
        # Should not raise any exception
        config.validate()
    
    def test_validate_invalid_attempts(self):
        """Test validation with invalid max attempts."""
        config = GrpcRetryConfig(max_attempts=0)
        
        with pytest.raises(ValueError, match="max_attempts must be positive"):
            config.validate()
    
    def test_validate_invalid_backoff(self):
        """Test validation with invalid backoff values."""
        config = GrpcRetryConfig(initial_backoff=0.0)
        
        with pytest.raises(ValueError, match="initial_backoff must be positive"):
            config.validate()
        
        config = GrpcRetryConfig(max_backoff=0.0)
        
        with pytest.raises(ValueError, match="max_backoff must be positive"):
            config.validate()
        
        config = GrpcRetryConfig(backoff_multiplier=0.0)
        
        with pytest.raises(ValueError, match="backoff_multiplier must be positive"):
            config.validate()


class TestGrpcCallOptions:
    """Test cases for GrpcCallOptions."""
    
    def test_init_defaults(self):
        """Test default initialization."""
        options = GrpcCallOptions()
        
        assert options.timeout is None
        assert options.metadata == {}
        assert options.compression == GrpcCompression.NONE
        assert options.credentials is None
        assert options.wait_for_ready is False
        assert options.max_send_message_length is None
        assert options.max_receive_message_length is None
    
    def test_init_custom(self):
        """Test initialization with custom values."""
        metadata = {"authorization": "Bearer token"}
        credentials = Mock()
        
        options = GrpcCallOptions(
            timeout=30.0,
            metadata=metadata,
            compression=GrpcCompression.GZIP,
            credentials=credentials,
            wait_for_ready=True,
            max_send_message_length=1024,
            max_receive_message_length=2048
        )
        
        assert options.timeout == 30.0
        assert options.metadata == metadata
        assert options.compression == GrpcCompression.GZIP
        assert options.credentials == credentials
        assert options.wait_for_ready is True
        assert options.max_send_message_length == 1024
        assert options.max_receive_message_length == 2048
    
    def test_to_grpc_call_options(self):
        """Test conversion to gRPC call options."""
        metadata = {"key": "value"}
        options = GrpcCallOptions(
            timeout=30.0,
            metadata=metadata,
            compression=GrpcCompression.GZIP,
            wait_for_ready=True
        )
        
        grpc_options = options.to_grpc_call_options()
        
        # Check that options are properly set
        # Note: Actual gRPC options testing would require more complex mocking
        assert grpc_options is not None
    
    def test_add_metadata(self):
        """Test adding metadata."""
        options = GrpcCallOptions()
        
        options.add_metadata("key1", "value1")
        options.add_metadata("key2", "value2")
        
        assert options.metadata["key1"] == "value1"
        assert options.metadata["key2"] == "value2"
    
    def test_merge_metadata(self):
        """Test merging metadata."""
        options = GrpcCallOptions(metadata={"key1": "value1"})
        additional_metadata = {"key2": "value2", "key3": "value3"}
        
        options.merge_metadata(additional_metadata)
        
        assert options.metadata["key1"] == "value1"
        assert options.metadata["key2"] == "value2"
        assert options.metadata["key3"] == "value3"
    
    def test_clone(self):
        """Test cloning options."""
        metadata = {"key": "value"}
        original = GrpcCallOptions(
            timeout=30.0,
            metadata=metadata,
            compression=GrpcCompression.GZIP
        )
        
        cloned = original.clone()
        
        assert cloned.timeout == original.timeout
        assert cloned.metadata == original.metadata
        assert cloned.compression == original.compression
        assert cloned is not original
        assert cloned.metadata is not original.metadata
    
    def test_validate_success(self):
        """Test successful validation."""
        options = GrpcCallOptions(timeout=30.0)
        
        # Should not raise any exception
        options.validate()
    
    def test_validate_invalid_timeout(self):
        """Test validation with invalid timeout."""
        options = GrpcCallOptions(timeout=-1.0)
        
        with pytest.raises(ValueError, match="timeout must be positive"):
            options.validate()
    
    def test_validate_invalid_message_length(self):
        """Test validation with invalid message lengths."""
        options = GrpcCallOptions(max_send_message_length=0)
        
        with pytest.raises(ValueError, match="max_send_message_length must be positive"):
            options.validate()
        
        options = GrpcCallOptions(max_receive_message_length=0)
        
        with pytest.raises(ValueError, match="max_receive_message_length must be positive"):
            options.validate()


class TestGrpcChannelOptions:
    """Test cases for GrpcChannelOptions."""
    
    def test_init_defaults(self):
        """Test default initialization."""
        options = GrpcChannelOptions()
        
        assert options.target is None
        assert options.credentials is None
        assert options.compression == GrpcCompression.NONE
        assert options.keepalive_time == 30
        assert options.keepalive_timeout == 5
        assert options.keepalive_without_calls is False
        assert options.http2_max_pings_without_data == 0
        assert options.http2_min_time_between_pings == 10
        assert options.http2_min_ping_interval_without_data == 300
        assert options.max_send_message_length is None
        assert options.max_receive_message_length is None
        assert options.options == {}
    
    def test_init_custom(self):
        """Test initialization with custom values."""
        credentials = Mock()
        custom_options = {"grpc.max_connection_idle_ms": 30000}
        
        options = GrpcChannelOptions(
            target="localhost:50051",
            credentials=credentials,
            compression=GrpcCompression.GZIP,
            keepalive_time=60,
            keepalive_timeout=10,
            keepalive_without_calls=True,
            http2_max_pings_without_data=2,
            http2_min_time_between_pings=20,
            http2_min_ping_interval_without_data=600,
            max_send_message_length=1024,
            max_receive_message_length=2048,
            options=custom_options
        )
        
        assert options.target == "localhost:50051"
        assert options.credentials == credentials
        assert options.compression == GrpcCompression.GZIP
        assert options.keepalive_time == 60
        assert options.keepalive_timeout == 10
        assert options.keepalive_without_calls is True
        assert options.http2_max_pings_without_data == 2
        assert options.http2_min_time_between_pings == 20
        assert options.http2_min_ping_interval_without_data == 600
        assert options.max_send_message_length == 1024
        assert options.max_receive_message_length == 2048
        assert options.options == custom_options
    
    def test_to_grpc_channel_options(self):
        """Test conversion to gRPC channel options."""
        options = GrpcChannelOptions(
            keepalive_time=60,
            keepalive_timeout=10,
            max_send_message_length=1024,
            max_receive_message_length=2048
        )
        
        grpc_options = options.to_grpc_channel_options()
        
        # Check that options list is created
        assert isinstance(grpc_options, list)
        assert len(grpc_options) > 0
    
    def test_add_option(self):
        """Test adding custom option."""
        options = GrpcChannelOptions()
        
        options.add_option("grpc.max_connection_idle_ms", 30000)
        options.add_option("grpc.max_connection_age_ms", 60000)
        
        assert options.options["grpc.max_connection_idle_ms"] == 30000
        assert options.options["grpc.max_connection_age_ms"] == 60000
    
    def test_merge_options(self):
        """Test merging options."""
        options = GrpcChannelOptions(options={"option1": "value1"})
        additional_options = {"option2": "value2", "option3": "value3"}
        
        options.merge_options(additional_options)
        
        assert options.options["option1"] == "value1"
        assert options.options["option2"] == "value2"
        assert options.options["option3"] == "value3"
    
    def test_validate_success(self):
        """Test successful validation."""
        options = GrpcChannelOptions(keepalive_time=30)
        
        # Should not raise any exception
        options.validate()
    
    def test_validate_invalid_keepalive(self):
        """Test validation with invalid keepalive values."""
        options = GrpcChannelOptions(keepalive_time=0)
        
        with pytest.raises(ValueError, match="keepalive_time must be positive"):
            options.validate()
        
        options = GrpcChannelOptions(keepalive_timeout=0)
        
        with pytest.raises(ValueError, match="keepalive_timeout must be positive"):
            options.validate()


class TestGrpcClientOptions:
    """Test cases for GrpcClientOptions."""
    
    def test_init_defaults(self):
        """Test default initialization."""
        options = GrpcClientOptions()
        
        assert options.address is None
        assert options.security == GrpcSecurity.INSECURE
        assert options.tls_config is None
        assert options.retry_config is None
        assert options.call_options is None
        assert options.channel_options is None
        assert options.user_agent is None
        assert options.enable_tracing is False
        assert options.enable_metrics is False
        assert options.pool_size == 1
        assert options.pool_options == {}
    
    def test_init_custom(self):
        """Test initialization with custom values."""
        tls_config = GrpcTLSConfig()
        retry_config = GrpcRetryConfig()
        call_options = GrpcCallOptions()
        channel_options = GrpcChannelOptions()
        pool_options = {"max_size": 10}
        
        options = GrpcClientOptions(
            address="localhost:50051",
            security=GrpcSecurity.TLS,
            tls_config=tls_config,
            retry_config=retry_config,
            call_options=call_options,
            channel_options=channel_options,
            user_agent="test-client/1.0",
            enable_tracing=True,
            enable_metrics=True,
            pool_size=5,
            pool_options=pool_options
        )
        
        assert options.address == "localhost:50051"
        assert options.security == GrpcSecurity.TLS
        assert options.tls_config == tls_config
        assert options.retry_config == retry_config
        assert options.call_options == call_options
        assert options.channel_options == channel_options
        assert options.user_agent == "test-client/1.0"
        assert options.enable_tracing is True
        assert options.enable_metrics is True
        assert options.pool_size == 5
        assert options.pool_options == pool_options
    
    def test_validate_success(self):
        """Test successful validation."""
        options = GrpcClientOptions(
            address="localhost:50051",
            pool_size=5
        )
        
        # Should not raise any exception
        options.validate()
    
    def test_validate_missing_address(self):
        """Test validation with missing address."""
        options = GrpcClientOptions()
        
        with pytest.raises(ValueError, match="address is required"):
            options.validate()
    
    def test_validate_invalid_pool_size(self):
        """Test validation with invalid pool size."""
        options = GrpcClientOptions(address="localhost:50051", pool_size=0)
        
        with pytest.raises(ValueError, match="pool_size must be positive"):
            options.validate()
    
    def test_get_effective_call_options(self):
        """Test getting effective call options."""
        call_options = GrpcCallOptions(timeout=30.0)
        options = GrpcClientOptions(
            address="localhost:50051",
            call_options=call_options
        )
        
        effective_options = options.get_effective_call_options()
        assert effective_options == call_options
        
        # Test with no call options
        options_no_call = GrpcClientOptions(address="localhost:50051")
        effective_options_no_call = options_no_call.get_effective_call_options()
        assert isinstance(effective_options_no_call, GrpcCallOptions)
    
    def test_get_effective_channel_options(self):
        """Test getting effective channel options."""
        channel_options = GrpcChannelOptions(keepalive_time=60)
        options = GrpcClientOptions(
            address="localhost:50051",
            channel_options=channel_options
        )
        
        effective_options = options.get_effective_channel_options()
        assert effective_options == channel_options
        
        # Test with no channel options
        options_no_channel = GrpcClientOptions(address="localhost:50051")
        effective_options_no_channel = options_no_channel.get_effective_channel_options()
        assert isinstance(effective_options_no_channel, GrpcChannelOptions)


class TestOptionBuilders:
    """Test cases for option builder functions."""
    
    def test_with_compression(self):
        """Test compression option builder."""
        options = GrpcCallOptions()
        updated_options = with_compression(options, GrpcCompression.GZIP)
        
        assert updated_options.compression == GrpcCompression.GZIP
        assert updated_options is not options  # Should return new instance
    
    def test_with_timeout(self):
        """Test timeout option builder."""
        options = GrpcCallOptions()
        updated_options = with_timeout(options, 30.0)
        
        assert updated_options.timeout == 30.0
        assert updated_options is not options
    
    def test_with_metadata(self):
        """Test metadata option builder."""
        options = GrpcCallOptions()
        metadata = {"authorization": "Bearer token"}
        updated_options = with_metadata(options, metadata)
        
        assert updated_options.metadata == metadata
        assert updated_options is not options
    
    def test_with_credentials(self):
        """Test credentials option builder."""
        options = GrpcCallOptions()
        credentials = Mock()
        updated_options = with_credentials(options, credentials)
        
        assert updated_options.credentials == credentials
        assert updated_options is not options
    
    def test_with_retry(self):
        """Test retry option builder."""
        options = GrpcClientOptions(address="localhost:50051")
        retry_config = GrpcRetryConfig(max_attempts=5)
        updated_options = with_retry(options, retry_config)
        
        assert updated_options.retry_config == retry_config
        assert updated_options is not options
    
    def test_with_keepalive(self):
        """Test keepalive option builder."""
        options = GrpcChannelOptions()
        updated_options = with_keepalive(options, time=60, timeout=10)
        
        assert updated_options.keepalive_time == 60
        assert updated_options.keepalive_timeout == 10
        assert updated_options is not options
    
    def test_with_max_message_size(self):
        """Test max message size option builder."""
        options = GrpcCallOptions()
        updated_options = with_max_message_size(options, send=1024, receive=2048)
        
        assert updated_options.max_send_message_length == 1024
        assert updated_options.max_receive_message_length == 2048
        assert updated_options is not options
    
    def test_with_user_agent(self):
        """Test user agent option builder."""
        options = GrpcClientOptions(address="localhost:50051")
        updated_options = with_user_agent(options, "test-client/1.0")
        
        assert updated_options.user_agent == "test-client/1.0"
        assert updated_options is not options


class TestOptionFactories:
    """Test cases for option factory functions."""
    
    def test_new_grpc_call_options_default(self):
        """Test creating default call options."""
        options = new_grpc_call_options()
        
        assert isinstance(options, GrpcCallOptions)
        assert options.timeout is None
        assert options.compression == GrpcCompression.NONE
    
    def test_new_grpc_call_options_custom(self):
        """Test creating custom call options."""
        metadata = {"key": "value"}
        options = new_grpc_call_options(
            timeout=30.0,
            metadata=metadata,
            compression=GrpcCompression.GZIP
        )
        
        assert options.timeout == 30.0
        assert options.metadata == metadata
        assert options.compression == GrpcCompression.GZIP
    
    def test_new_grpc_channel_options_default(self):
        """Test creating default channel options."""
        options = new_grpc_channel_options()
        
        assert isinstance(options, GrpcChannelOptions)
        assert options.keepalive_time == 30
        assert options.compression == GrpcCompression.NONE
    
    def test_new_grpc_channel_options_custom(self):
        """Test creating custom channel options."""
        credentials = Mock()
        options = new_grpc_channel_options(
            target="localhost:50051",
            credentials=credentials,
            keepalive_time=60
        )
        
        assert options.target == "localhost:50051"
        assert options.credentials == credentials
        assert options.keepalive_time == 60
    
    def test_new_grpc_client_options_default(self):
        """Test creating default client options."""
        options = new_grpc_client_options(address="localhost:50051")
        
        assert isinstance(options, GrpcClientOptions)
        assert options.address == "localhost:50051"
        assert options.security == GrpcSecurity.INSECURE
        assert options.pool_size == 1
    
    def test_new_grpc_client_options_custom(self):
        """Test creating custom client options."""
        tls_config = GrpcTLSConfig()
        retry_config = GrpcRetryConfig()
        
        options = new_grpc_client_options(
            address="localhost:50051",
            security=GrpcSecurity.TLS,
            tls_config=tls_config,
            retry_config=retry_config,
            pool_size=5
        )
        
        assert options.address == "localhost:50051"
        assert options.security == GrpcSecurity.TLS
        assert options.tls_config == tls_config
        assert options.retry_config == retry_config
        assert options.pool_size == 5


class TestGrpcOptionsIntegration:
    """Integration tests for gRPC options functionality."""
    
    def test_complete_client_configuration(self):
        """Test complete client configuration."""
        # Create TLS configuration
        tls_config = GrpcTLSConfig(
            ca_cert_data=b"ca_data",
            client_cert_data=b"cert_data",
            client_key_data=b"key_data",
            server_name="example.com"
        )
        
        # Create retry configuration
        retry_config = GrpcRetryConfig(
            max_attempts=5,
            initial_backoff=2.0,
            max_backoff=60.0
        )
        
        # Create call options
        call_options = new_grpc_call_options(
            timeout=30.0,
            metadata={"authorization": "Bearer token"},
            compression=GrpcCompression.GZIP
        )
        
        # Create channel options
        channel_options = new_grpc_channel_options(
            keepalive_time=60,
            keepalive_timeout=10,
            max_send_message_length=1024
        )
        
        # Create client options
        client_options = new_grpc_client_options(
            address="example.com:443",
            security=GrpcSecurity.TLS,
            tls_config=tls_config,
            retry_config=retry_config,
            call_options=call_options,
            channel_options=channel_options,
            user_agent="test-client/1.0",
            enable_tracing=True,
            pool_size=5
        )
        
        # Validate all configurations
        tls_config.validate()
        retry_config.validate()
        call_options.validate()
        channel_options.validate()
        client_options.validate()
        
        # Test option builders
        updated_client = with_retry(client_options, GrpcRetryConfig(max_attempts=10))
        assert updated_client.retry_config.max_attempts == 10
        
        updated_call = with_timeout(call_options, 60.0)
        assert updated_call.timeout == 60.0
        
        updated_channel = with_keepalive(channel_options, time=120, timeout=20)
        assert updated_channel.keepalive_time == 120
        assert updated_channel.keepalive_timeout == 20
    
    def test_option_conversion_to_grpc(self):
        """Test conversion of options to gRPC native options."""
        # Create call options
        call_options = GrpcCallOptions(
            timeout=30.0,
            metadata={"key": "value"},
            compression=GrpcCompression.GZIP,
            wait_for_ready=True
        )
        
        # Convert to gRPC options
        grpc_call_options = call_options.to_grpc_call_options()
        assert grpc_call_options is not None
        
        # Create channel options
        channel_options = GrpcChannelOptions(
            keepalive_time=60,
            keepalive_timeout=10,
            max_send_message_length=1024
        )
        
        # Convert to gRPC options
        grpc_channel_options = channel_options.to_grpc_channel_options()
        assert isinstance(grpc_channel_options, list)
        assert len(grpc_channel_options) > 0
        
        # Test TLS credentials conversion
        tls_config = GrpcTLSConfig(
            ca_cert_data=b"ca_data",
            client_cert_data=b"cert_data",
            client_key_data=b"key_data"
        )
        
        with patch('grpc.ssl_channel_credentials') as mock_ssl_creds:
            mock_credentials = Mock()
            mock_ssl_creds.return_value = mock_credentials
            
            credentials = tls_config.to_grpc_credentials()
            assert credentials == mock_credentials


if __name__ == "__main__":
    pytest.main([__file__])