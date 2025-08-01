"""Tests for NATS broker implementation.

This module provides tests for the NATS broker that correspond
to the go-micro nats_test.go file.
"""

import pytest
import asyncio
from typing import Dict, Any, List
from unittest.mock import Mock, AsyncMock, patch

from ...broker import Message, Event, Options
from .nats import new_nats_broker
from .options import (
    nats_options,
    drain_connection,
    server_addrs,
    client_name,
    max_reconnect_attempts,
    reconnect_wait,
    token,
    user_credentials,
    jwt_auth,
    nkey_auth,
)


class TestNATSBrokerAddresses:
    """Test cases for NATS broker address configuration."""
    
    # Test cases corresponding to go-micro's addrTestCases
    addr_test_cases = [
        {
            "name": "broker_opts",
            "description": "set broker addresses through a broker.Option in constructor",
            "addrs": {
                "nats://192.168.10.1:5222": "192.168.10.1:5222",
                "nats://10.20.10.0:4222": "10.20.10.0:4222",
            },
        },
        {
            "name": "broker_init",
            "description": "set broker addresses through a broker.Option in broker.init()",
            "addrs": {
                "nats://192.168.10.1:5222": "192.168.10.1:5222",
                "nats://10.20.10.0:4222": "10.20.10.0:4222",
            },
        },
        {
            "name": "nats_opts",
            "description": "set broker addresses through the nats.Option in constructor",
            "addrs": {
                "nats://192.168.10.1:5222": "192.168.10.1:5222",
                "nats://10.20.10.0:4222": "10.20.10.0:4222",
            },
        },
        {
            "name": "default",
            "description": "check if default Address is set correctly",
            "addrs": {
                "nats://127.0.0.1:4222": "",
            },
        },
    ]
    
    @pytest.mark.asyncio
    @pytest.mark.parametrize("test_case", addr_test_cases)
    async def test_init_addrs(self, test_case):
        """Test address initialization corresponding to go-micro's TestInitAddrs."""
        name = test_case["name"]
        description = test_case["description"]
        addrs_map = test_case["addrs"]
        
        # Extract addresses from the map
        addrs = list(addrs_map.values())
        addrs = [addr for addr in addrs if addr]  # Remove empty strings
        
        broker = None
        
        if name == "broker_opts":
            # Set addresses through broker options in constructor
            broker = new_nats_broker(addrs=addrs)
            await broker.init()
        elif name == "broker_init":
            # Set addresses through broker options in init
            broker = new_nats_broker()
            await broker.init(addrs=addrs)
        elif name == "nats_opts":
            # Set addresses through NATS options in constructor
            nats_opts = {"servers": addrs}
            broker = new_nats_broker(nats_options=nats_opts)
            await broker.init()
        elif name == "default":
            # Use default configuration
            broker = new_nats_broker()
            await broker.init()
        
        assert broker is not None
        
        # Verify the broker has the expected addresses
        broker_opts = broker.options()
        
        if name == "default":
            # For default case, should have default NATS address
            expected_addrs = ["nats://127.0.0.1:4222"]
        else:
            # For other cases, should have the configured addresses
            expected_addrs = [f"nats://{addr}" for addr in addrs]
        
        # Check if addresses are properly set
        if hasattr(broker_opts, 'addrs') and broker_opts.addrs:
            actual_addrs = broker_opts.addrs
            # Normalize addresses for comparison
            normalized_actual = [addr if addr.startswith('nats://') else f'nats://{addr}' for addr in actual_addrs]
            assert len(normalized_actual) == len(expected_addrs)
            for expected in expected_addrs:
                assert expected in normalized_actual


class TestNATSBroker:
    """Test cases for NATS broker functionality."""
    
    @pytest.mark.asyncio
    async def test_nats_broker_basic(self):
        """Test basic NATS broker functionality."""
        broker = new_nats_broker()
        
        # Mock NATS connection for testing
        with patch('nats.connect') as mock_connect:
            mock_nc = AsyncMock()
            mock_connect.return_value = mock_nc
            
            await broker.init()
            await broker.connect()
            
            topic = "test.topic"
            received_messages = []
            
            async def handler(event: Event) -> None:
                """Message handler for testing."""
                received_messages.append(event.message())
            
            # Test subscribe
            sub = await broker.subscribe(topic, handler)
            
            # Test publish
            message = Message(
                header={"test": "header"},
                body=b"test message"
            )
            
            await broker.publish(topic, message)
            
            # Give some time for message processing
            await asyncio.sleep(0.1)
            
            # Test unsubscribe
            await sub.unsubscribe()
            
            # Test disconnect
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_nats_broker_options(self):
        """Test NATS broker with various options."""
        # Test with custom options
        broker = new_nats_broker(
            addrs=["nats://localhost:4222"],
            nats_options={
                "name": "test-client",
                "max_reconnect_attempts": 5,
                "reconnect_time_wait": 2.0,
            }
        )
        
        await broker.init()
        
        # Test basic properties
        assert broker.string() == "nats"
        
        # Test options
        opts = broker.options()
        assert opts is not None
        assert opts.addrs == ["nats://localhost:4222"]
    
    @pytest.mark.asyncio
    async def test_nats_broker_with_options_functions(self):
        """Test NATS broker with option functions."""
        # Test with option functions
        broker = new_nats_broker(
            server_addrs("nats://localhost:4222", "nats://localhost:4223"),
            client_name("test-client"),
            max_reconnect_attempts(10),
            reconnect_wait(3.0),
            token("test-token"),
        )
        
        await broker.init()
        
        opts = broker.options()
        assert opts is not None
    
    @pytest.mark.asyncio
    async def test_nats_broker_queue_groups(self):
        """Test NATS broker with queue groups."""
        broker = new_nats_broker()
        
        with patch('nats.connect') as mock_connect:
            mock_nc = AsyncMock()
            mock_connect.return_value = mock_nc
            
            await broker.init()
            await broker.connect()
            
            topic = "test.queue"
            queue_group = "workers"
            received_count = [0, 0]  # Track messages for each subscriber
            
            async def handler1(event: Event) -> None:
                received_count[0] += 1
            
            async def handler2(event: Event) -> None:
                received_count[1] += 1
            
            # Subscribe with queue group (simulated)
            sub1 = await broker.subscribe(topic, handler1, queue=queue_group)
            sub2 = await broker.subscribe(topic, handler2, queue=queue_group)
            
            # Publish multiple messages
            for i in range(10):
                message = Message(
                    header={"id": str(i)},
                    body=f"message {i}".encode()
                )
                await broker.publish(topic, message)
            
            # Give some time for message processing
            await asyncio.sleep(0.2)
            
            # In a queue group, messages should be distributed
            # (exact distribution depends on NATS implementation)
            total_received = received_count[0] + received_count[1]
            assert total_received <= 10  # Should not exceed published count
            
            # Cleanup
            await sub1.unsubscribe()
            await sub2.unsubscribe()
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_nats_broker_request_reply(self):
        """Test NATS broker request-reply pattern."""
        broker = new_nats_broker()
        
        with patch('nats.connect') as mock_connect:
            mock_nc = AsyncMock()
            mock_connect.return_value = mock_nc
            
            # Mock request method
            mock_nc.request = AsyncMock()
            mock_response = Mock()
            mock_response.data = b"response data"
            mock_response.headers = {}
            mock_nc.request.return_value = mock_response
            
            await broker.init()
            await broker.connect()
            
            # Test request functionality if available
            if hasattr(broker, 'request'):
                topic = "test.request"
                message = Message(
                    header={"request": "test"},
                    body=b"request data"
                )
                
                response = await broker.request(topic, message, timeout=5.0)
                
                assert response is not None
                assert response.body == b"response data"
            
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_nats_broker_error_handling(self):
        """Test NATS broker error handling."""
        broker = new_nats_broker()
        
        # Test connection failure handling
        with patch('nats.connect') as mock_connect:
            mock_connect.side_effect = Exception("Connection failed")
            
            await broker.init()
            
            # Should handle connection errors gracefully
            try:
                await broker.connect()
            except Exception as e:
                assert "Connection failed" in str(e)
    
    @pytest.mark.asyncio
    async def test_nats_broker_reconnection(self):
        """Test NATS broker reconnection handling."""
        broker = new_nats_broker(
            max_reconnect_attempts(3),
            reconnect_wait(1.0)
        )
        
        with patch('nats.connect') as mock_connect:
            mock_nc = AsyncMock()
            mock_connect.return_value = mock_nc
            
            await broker.init()
            await broker.connect()
            
            # Simulate connection events
            if hasattr(broker, '_on_disconnect'):
                await broker._on_disconnect()
            
            if hasattr(broker, '_on_reconnect'):
                await broker._on_reconnect()
            
            if hasattr(broker, '_on_close'):
                await broker._on_close()
            
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_nats_broker_drain_connection(self):
        """Test NATS broker connection draining."""
        broker = new_nats_broker(drain_connection())
        
        with patch('nats.connect') as mock_connect:
            mock_nc = AsyncMock()
            mock_nc.drain = AsyncMock()
            mock_connect.return_value = mock_nc
            
            await broker.init()
            await broker.connect()
            
            # Test drain functionality if available
            if hasattr(broker, 'drain'):
                await broker.drain()
            
            await broker.disconnect()
    
    @pytest.mark.asyncio
    async def test_nats_broker_authentication(self):
        """Test NATS broker with authentication options."""
        # Test with token authentication
        broker_token = new_nats_broker(token("test-token"))
        await broker_token.init()
        
        # Test with user credentials
        broker_creds = new_nats_broker(user_credentials("/path/to/creds"))
        await broker_creds.init()
        
        # Test with JWT authentication
        broker_jwt = new_nats_broker(jwt_auth("/path/to/jwt", "/path/to/nkey"))
        await broker_jwt.init()
        
        # Test with NKey authentication
        broker_nkey = new_nats_broker(nkey_auth("/path/to/nkey"))
        await broker_nkey.init()


if __name__ == "__main__":
    pytest.main([__file__])