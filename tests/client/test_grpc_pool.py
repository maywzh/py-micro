"""Tests for gRPC connection pool implementation.

This module contains unit tests for the gRPC connection pool functionality,
testing pool creation, connection management, and resource cleanup.
"""

import pytest
import grpc
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from typing import Any, Dict, List

from py_micro.client.grpc_pool import (
    PoolOptions, PoolConnection, GrpcPool, DefaultGrpcPool, NoOpGrpcPool,
    new_grpc_pool, new_noop_grpc_pool
)


class TestPoolOptions:
    """Test cases for PoolOptions."""
    
    def test_init_defaults(self):
        """Test default initialization."""
        options = PoolOptions()
        
        assert options.max_size == 10
        assert options.min_size == 1
        assert options.max_idle_time == 300.0
        assert options.max_lifetime == 3600.0
        assert options.health_check_interval == 60.0
        assert options.connection_timeout == 30.0
        assert options.enable_health_check is True
        assert options.enable_keepalive is True
        assert options.keepalive_time == 30.0
        assert options.keepalive_timeout == 5.0
        assert options.keepalive_without_calls is False
    
    def test_init_custom(self):
        """Test initialization with custom values."""
        options = PoolOptions(
            max_size=20,
            min_size=5,
            max_idle_time=600.0,
            max_lifetime=7200.0,
            health_check_interval=120.0,
            connection_timeout=60.0,
            enable_health_check=False,
            enable_keepalive=False,
            keepalive_time=60.0,
            keepalive_timeout=10.0,
            keepalive_without_calls=True
        )
        
        assert options.max_size == 20
        assert options.min_size == 5
        assert options.max_idle_time == 600.0
        assert options.max_lifetime == 7200.0
        assert options.health_check_interval == 120.0
        assert options.connection_timeout == 60.0
        assert options.enable_health_check is False
        assert options.enable_keepalive is False
        assert options.keepalive_time == 60.0
        assert options.keepalive_timeout == 10.0
        assert options.keepalive_without_calls is True
    
    def test_validation(self):
        """Test options validation."""
        # Test invalid max_size
        with pytest.raises(ValueError, match="max_size must be positive"):
            PoolOptions(max_size=0)
        
        # Test invalid min_size
        with pytest.raises(ValueError, match="min_size must be non-negative"):
            PoolOptions(min_size=-1)
        
        # Test min_size > max_size
        with pytest.raises(ValueError, match="min_size cannot be greater than max_size"):
            PoolOptions(min_size=10, max_size=5)
        
        # Test invalid timeouts
        with pytest.raises(ValueError, match="max_idle_time must be positive"):
            PoolOptions(max_idle_time=0)
        
        with pytest.raises(ValueError, match="max_lifetime must be positive"):
            PoolOptions(max_lifetime=0)
        
        with pytest.raises(ValueError, match="connection_timeout must be positive"):
            PoolOptions(connection_timeout=0)


class TestPoolConnection:
    """Test cases for PoolConnection."""
    
    def test_init(self):
        """Test connection initialization."""
        mock_channel = Mock(spec=grpc.Channel)
        address = "localhost:50051"
        
        connection = PoolConnection(
            channel=mock_channel,
            address=address
        )
        
        assert connection.channel == mock_channel
        assert connection.address == address
        assert connection.created_at is not None
        assert connection.last_used is not None
        assert connection.use_count == 0
        assert connection.is_healthy is True
    
    def test_init_with_optional_params(self):
        """Test initialization with optional parameters."""
        mock_channel = Mock(spec=grpc.Channel)
        address = "localhost:50051"
        created_at = 1234567890.0
        last_used = 1234567900.0
        
        connection = PoolConnection(
            channel=mock_channel,
            address=address,
            created_at=created_at,
            last_used=last_used,
            use_count=5,
            is_healthy=False
        )
        
        assert connection.created_at == created_at
        assert connection.last_used == last_used
        assert connection.use_count == 5
        assert connection.is_healthy is False
    
    def test_update_last_used(self):
        """Test updating last used timestamp."""
        mock_channel = Mock(spec=grpc.Channel)
        connection = PoolConnection(mock_channel, "localhost:50051")
        
        original_last_used = connection.last_used
        
        # Wait a bit and update
        import time
        time.sleep(0.01)
        connection.update_last_used()
        
        assert connection.last_used > original_last_used
    
    def test_increment_use_count(self):
        """Test incrementing use count."""
        mock_channel = Mock(spec=grpc.Channel)
        connection = PoolConnection(mock_channel, "localhost:50051")
        
        assert connection.use_count == 0
        
        connection.increment_use_count()
        assert connection.use_count == 1
        
        connection.increment_use_count()
        assert connection.use_count == 2
    
    def test_is_expired(self):
        """Test connection expiration check."""
        mock_channel = Mock(spec=grpc.Channel)
        connection = PoolConnection(mock_channel, "localhost:50051")
        
        # Fresh connection should not be expired
        assert not connection.is_expired(max_lifetime=3600.0)
        
        # Set old creation time
        connection.created_at = connection.created_at - 7200.0  # 2 hours ago
        
        # Should be expired with 1 hour max lifetime
        assert connection.is_expired(max_lifetime=3600.0)
    
    def test_is_idle(self):
        """Test connection idle check."""
        mock_channel = Mock(spec=grpc.Channel)
        connection = PoolConnection(mock_channel, "localhost:50051")
        
        # Fresh connection should not be idle
        assert not connection.is_idle(max_idle_time=300.0)
        
        # Set old last used time
        connection.last_used = connection.last_used - 600.0  # 10 minutes ago
        
        # Should be idle with 5 minute max idle time
        assert connection.is_idle(max_idle_time=300.0)
    
    def test_close(self):
        """Test closing connection."""
        mock_channel = Mock(spec=grpc.Channel)
        mock_channel.close = Mock()
        
        connection = PoolConnection(mock_channel, "localhost:50051")
        connection.close()
        
        mock_channel.close.assert_called_once()
        assert not connection.is_healthy


class TestGrpcPool:
    """Test cases for GrpcPool abstract base class."""
    
    def test_cannot_instantiate_abstract_class(self):
        """Test that GrpcPool cannot be instantiated directly."""
        with pytest.raises(TypeError):
            GrpcPool()
    
    def test_abstract_methods_defined(self):
        """Test that all abstract methods are defined."""
        abstract_methods = GrpcPool.__abstractmethods__
        expected_methods = {
            'get_connection', 'return_connection', 'close', 'size', 'stats'
        }
        
        assert abstract_methods == expected_methods


class TestDefaultGrpcPool:
    """Test cases for DefaultGrpcPool."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.options = PoolOptions(max_size=5, min_size=1)
        self.pool = DefaultGrpcPool(options=self.options)
    
    def teardown_method(self):
        """Clean up after tests."""
        self.pool.close()
    
    def test_init(self):
        """Test pool initialization."""
        assert self.pool.options == self.options
        assert len(self.pool._connections) == 0
        assert len(self.pool._available) == 0
        assert not self.pool._closed
    
    @pytest.mark.asyncio
    async def test_get_connection_new(self):
        """Test getting new connection."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel = Mock(spec=grpc.aio.Channel)
            mock_channel_factory.return_value = mock_channel
            
            connection = await self.pool.get_connection(address)
            
            assert connection is not None
            assert connection.address == address
            assert connection.channel == mock_channel
            assert connection.use_count == 1
            
            mock_channel_factory.assert_called_once_with(address)
    
    @pytest.mark.asyncio
    async def test_get_connection_reuse(self):
        """Test reusing existing connection."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel = Mock(spec=grpc.aio.Channel)
            mock_channel_factory.return_value = mock_channel
            
            # Get first connection
            connection1 = await self.pool.get_connection(address)
            
            # Return it to pool
            await self.pool.return_connection(connection1)
            
            # Get second connection (should reuse)
            connection2 = await self.pool.get_connection(address)
            
            assert connection1 == connection2
            assert connection2.use_count == 2
            
            # Should only create channel once
            mock_channel_factory.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_connection_max_size_limit(self):
        """Test connection pool size limit."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel_factory.return_value = Mock(spec=grpc.aio.Channel)
            
            # Get max_size connections
            connections = []
            for i in range(self.options.max_size):
                conn = await self.pool.get_connection(address)
                connections.append(conn)
            
            # Pool should be at capacity
            assert self.pool.size() == self.options.max_size
            
            # Trying to get another connection should raise error
            with pytest.raises(RuntimeError, match="Connection pool is full"):
                await self.pool.get_connection(address)
    
    @pytest.mark.asyncio
    async def test_return_connection(self):
        """Test returning connection to pool."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel_factory.return_value = Mock(spec=grpc.aio.Channel)
            
            connection = await self.pool.get_connection(address)
            
            # Pool should have 1 connection in use
            assert self.pool.size() == 1
            assert len(self.pool._available[address]) == 0
            
            await self.pool.return_connection(connection)
            
            # Connection should be available for reuse
            assert len(self.pool._available[address]) == 1
    
    @pytest.mark.asyncio
    async def test_return_unhealthy_connection(self):
        """Test returning unhealthy connection."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel = Mock(spec=grpc.aio.Channel)
            mock_channel.close = Mock()
            mock_channel_factory.return_value = mock_channel
            
            connection = await self.pool.get_connection(address)
            connection.is_healthy = False
            
            await self.pool.return_connection(connection)
            
            # Unhealthy connection should be closed and removed
            assert len(self.pool._available[address]) == 0
            assert address not in self.pool._connections or len(self.pool._connections[address]) == 0
            mock_channel.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cleanup_expired_connections(self):
        """Test cleanup of expired connections."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel = Mock(spec=grpc.aio.Channel)
            mock_channel.close = Mock()
            mock_channel_factory.return_value = mock_channel
            
            connection = await self.pool.get_connection(address)
            
            # Make connection expired
            connection.created_at = connection.created_at - 7200.0  # 2 hours ago
            
            await self.pool.return_connection(connection)
            
            # Trigger cleanup
            await self.pool._cleanup_connections()
            
            # Expired connection should be removed
            assert len(self.pool._available[address]) == 0
            mock_channel.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cleanup_idle_connections(self):
        """Test cleanup of idle connections."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel = Mock(spec=grpc.aio.Channel)
            mock_channel.close = Mock()
            mock_channel_factory.return_value = mock_channel
            
            connection = await self.pool.get_connection(address)
            
            # Make connection idle
            connection.last_used = connection.last_used - 600.0  # 10 minutes ago
            
            await self.pool.return_connection(connection)
            
            # Trigger cleanup
            await self.pool._cleanup_connections()
            
            # Idle connection should be removed
            assert len(self.pool._available[address]) == 0
            mock_channel.close.assert_called_once()
    
    def test_size(self):
        """Test getting pool size."""
        assert self.pool.size() == 0
        
        # Add some mock connections
        address = "localhost:50051"
        mock_connection = Mock(spec=PoolConnection)
        
        self.pool._connections[address] = [mock_connection]
        
        assert self.pool.size() == 1
    
    def test_stats(self):
        """Test getting pool statistics."""
        stats = self.pool.stats()
        
        assert "total_connections" in stats
        assert "available_connections" in stats
        assert "connections_by_address" in stats
        assert stats["total_connections"] == 0
        assert stats["available_connections"] == 0
    
    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing the pool."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel = Mock(spec=grpc.aio.Channel)
            mock_channel.close = Mock()
            mock_channel_factory.return_value = mock_channel
            
            # Create some connections
            connection1 = await self.pool.get_connection(address)
            await self.pool.return_connection(connection1)
            
            connection2 = await self.pool.get_connection(address)
            await self.pool.return_connection(connection2)
            
            # Close the pool
            await self.pool.close()
            
            # All connections should be closed
            assert self.pool._closed
            assert len(self.pool._connections) == 0
            assert len(self.pool._available) == 0
            
            # Channels should be closed
            assert mock_channel.close.call_count >= 1
    
    @pytest.mark.asyncio
    async def test_get_connection_after_close(self):
        """Test getting connection after pool is closed."""
        await self.pool.close()
        
        with pytest.raises(RuntimeError, match="Connection pool is closed"):
            await self.pool.get_connection("localhost:50051")
    
    @pytest.mark.asyncio
    async def test_health_check(self):
        """Test connection health checking."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel = Mock(spec=grpc.aio.Channel)
            mock_channel_factory.return_value = mock_channel
            
            # Mock health check
            with patch.object(self.pool, '_check_connection_health') as mock_health_check:
                mock_health_check.return_value = True
                
                connection = await self.pool.get_connection(address)
                await self.pool.return_connection(connection)
                
                # Get connection again (should trigger health check)
                connection2 = await self.pool.get_connection(address)
                
                assert connection == connection2
                mock_health_check.assert_called()


class TestNoOpGrpcPool:
    """Test cases for NoOpGrpcPool."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.pool = NoOpGrpcPool()
    
    @pytest.mark.asyncio
    async def test_get_connection(self):
        """Test getting connection (creates new each time)."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel1 = Mock(spec=grpc.aio.Channel)
            mock_channel2 = Mock(spec=grpc.aio.Channel)
            mock_channel_factory.side_effect = [mock_channel1, mock_channel2]
            
            connection1 = await self.pool.get_connection(address)
            connection2 = await self.pool.get_connection(address)
            
            # Should create new connections each time
            assert connection1 != connection2
            assert connection1.channel == mock_channel1
            assert connection2.channel == mock_channel2
            
            assert mock_channel_factory.call_count == 2
    
    @pytest.mark.asyncio
    async def test_return_connection(self):
        """Test returning connection (closes immediately)."""
        address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel_factory:
            mock_channel = Mock(spec=grpc.aio.Channel)
            mock_channel.close = Mock()
            mock_channel_factory.return_value = mock_channel
            
            connection = await self.pool.get_connection(address)
            await self.pool.return_connection(connection)
            
            # Connection should be closed immediately
            mock_channel.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing no-op pool."""
        # Should not raise any errors
        await self.pool.close()
    
    def test_size(self):
        """Test getting pool size (always 0)."""
        assert self.pool.size() == 0
    
    def test_stats(self):
        """Test getting pool statistics."""
        stats = self.pool.stats()
        
        assert stats["total_connections"] == 0
        assert stats["available_connections"] == 0
        assert stats["pool_type"] == "no-op"


class TestGrpcPoolFactories:
    """Test cases for pool factory functions."""
    
    def test_new_grpc_pool_default(self):
        """Test creating default pool."""
        pool = new_grpc_pool()
        
        assert isinstance(pool, DefaultGrpcPool)
        assert pool.options.max_size == 10  # Default value
    
    def test_new_grpc_pool_with_options(self):
        """Test creating pool with custom options."""
        options = PoolOptions(max_size=20, min_size=5)
        pool = new_grpc_pool(options=options)
        
        assert isinstance(pool, DefaultGrpcPool)
        assert pool.options == options
        assert pool.options.max_size == 20
        assert pool.options.min_size == 5
    
    def test_new_noop_grpc_pool(self):
        """Test creating no-op pool."""
        pool = new_noop_grpc_pool()
        
        assert isinstance(pool, NoOpGrpcPool)


class TestGrpcPoolIntegration:
    """Integration tests for gRPC pool functionality."""
    
    @pytest.mark.asyncio
    async def test_pool_lifecycle(self):
        """Test complete pool lifecycle."""
        options = PoolOptions(max_size=3, min_size=1)
        pool = new_grpc_pool(options=options)
        
        try:
            address = "localhost:50051"
            
            with patch('grpc.aio.insecure_channel') as mock_channel_factory:
                mock_channels = [Mock(spec=grpc.aio.Channel) for _ in range(3)]
                for mock_channel in mock_channels:
                    mock_channel.close = Mock()
                mock_channel_factory.side_effect = mock_channels
                
                # Get multiple connections
                connections = []
                for i in range(3):
                    conn = await pool.get_connection(address)
                    connections.append(conn)
                
                # Pool should be at capacity
                assert pool.size() == 3
                
                # Return connections
                for conn in connections:
                    await pool.return_connection(conn)
                
                # Get connections again (should reuse)
                reused_connections = []
                for i in range(3):
                    conn = await pool.get_connection(address)
                    reused_connections.append(conn)
                
                # Should reuse existing connections
                assert len(set(id(conn) for conn in reused_connections)) <= 3
                
                # Return connections again
                for conn in reused_connections:
                    await pool.return_connection(conn)
                
                # Check stats
                stats = pool.stats()
                assert stats["total_connections"] == 3
                assert stats["available_connections"] == 3
        
        finally:
            await pool.close()
    
    @pytest.mark.asyncio
    async def test_concurrent_access(self):
        """Test concurrent pool access."""
        options = PoolOptions(max_size=5)
        pool = new_grpc_pool(options=options)
        
        try:
            address = "localhost:50051"
            
            with patch('grpc.aio.insecure_channel') as mock_channel_factory:
                mock_channel_factory.return_value = Mock(spec=grpc.aio.Channel)
                
                async def worker(worker_id):
                    """Worker function for concurrent testing."""
                    connection = await pool.get_connection(address)
                    await asyncio.sleep(0.01)  # Simulate work
                    await pool.return_connection(connection)
                    return worker_id
                
                # Run multiple workers concurrently
                tasks = [worker(i) for i in range(10)]
                results = await asyncio.gather(*tasks)
                
                # All workers should complete successfully
                assert len(results) == 10
                assert set(results) == set(range(10))
        
        finally:
            await pool.close()


if __name__ == "__main__":
    pytest.main([__file__])