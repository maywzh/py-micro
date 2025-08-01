import asyncio
import unittest
from unittest.mock import Mock, patch, AsyncMock
import time
from typing import Any, Dict

import grpc
from grpc import aio

from .grpc_pool import Pool, new_pool
from ...errors import Error


class GreeterServicer:
    """Mock greeter server for testing - equivalent to Go's greeterServer"""
    
    async def say_hello(self, request, context):
        """SayHello implements helloworld.GreeterServer"""
        if request.name == "Error":
            error = Error(id="1", code=99, detail="detail")
            context.set_code(grpc.StatusCode.UNKNOWN)
            context.set_details(str(error))
            raise error
        
        # Mock response object
        response = Mock()
        response.message = f"Hello {request.name}"
        return response


class TestGRPCPool(unittest.TestCase):
    """Test cases for gRPC connection pool - equivalent to Go's grpc_pool_test.go"""
    
    def setUp(self):
        """Set up test environment"""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
    
    def tearDown(self):
        """Clean up test environment"""
        self.loop.close()
    
    async def test_pool(self, size: int, ttl: float, idle: int, ms: int):
        """Test pool functionality with different parameters"""
        # Setup mock server
        server_address = "localhost:50051"
        
        # Create pool
        pool = new_pool(size, ttl, idle, ms)
        
        # Mock gRPC channel and stub
        with patch('grpc.aio.insecure_channel') as mock_channel:
            mock_channel_instance = AsyncMock()
            mock_channel.return_value = mock_channel_instance
            
            # Mock the invoke method
            mock_channel_instance.unary_unary = Mock()
            mock_call = AsyncMock()
            mock_channel_instance.unary_unary.return_value = mock_call
            
            # Mock response
            mock_response = Mock()
            mock_response.message = "Hello John"
            mock_call.return_value = mock_response
            
            for i in range(10):
                # Get a connection
                conn = await pool.get_conn(server_address, insecure=True)
                self.assertIsNotNone(conn)
                
                # Mock request
                mock_request = Mock()
                mock_request.name = "John"
                
                # Simulate gRPC call
                response = await mock_call(mock_request)
                self.assertEqual(response.message, "Hello John")
                
                # Release the connection
                await pool.release(server_address, conn, None)
                
                # Check pool size constraints
                async with pool._lock:
                    if server_address in pool._conns:
                        conn_count = pool._conns[server_address].count
                        if conn_count > size > 0:
                            self.fail(f"pool size {conn_count} is greater than expected {size}")
    
    def test_grpc_pool(self):
        """Test GRPC pool with different configurations - equivalent to Go's TestGRPCPool"""
        # Test with zero pool size
        self.loop.run_until_complete(self.test_pool(0, 60.0, 10, 2))
        
        # Test with limited pool size
        self.loop.run_until_complete(self.test_pool(2, 60.0, 10, 1))
    
    async def test_pool_timeout(self):
        """Test pool connection timeout"""
        pool = new_pool(1, 0.1, 1, 1)  # Very short TTL
        server_address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel:
            mock_channel_instance = AsyncMock()
            mock_channel.return_value = mock_channel_instance
            
            # Get connection
            conn = await pool.get_conn(server_address, insecure=True)
            await pool.release(server_address, conn, None)
            
            # Wait for TTL to expire
            await asyncio.sleep(0.2)
            
            # Connection should be cleaned up
            async with pool._lock:
                if server_address in pool._conns:
                    self.assertEqual(pool._conns[server_address].count, 0)
    
    def test_pool_timeout_sync(self):
        """Synchronous wrapper for timeout test"""
        self.loop.run_until_complete(self.test_pool_timeout())
    
    async def test_pool_error_handling(self):
        """Test pool error handling"""
        pool = new_pool(1, 60.0, 1, 1)
        server_address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel:
            # Simulate connection error
            mock_channel.side_effect = Exception("Connection failed")
            
            with self.assertRaises(Exception):
                await pool.get_conn(server_address, insecure=True)
    
    def test_pool_error_handling_sync(self):
        """Synchronous wrapper for error handling test"""
        self.loop.run_until_complete(self.test_pool_error_handling())
    
    async def test_pool_concurrent_access(self):
        """Test pool with concurrent access"""
        pool = new_pool(2, 60.0, 5, 2)
        server_address = "localhost:50051"
        
        with patch('grpc.aio.insecure_channel') as mock_channel:
            mock_channel_instance = AsyncMock()
            mock_channel.return_value = mock_channel_instance
            
            # Create multiple concurrent tasks
            async def get_and_release():
                conn = await pool.get_conn(server_address, insecure=True)
                await asyncio.sleep(0.01)  # Simulate some work
                await pool.release(server_address, conn, None)
                return conn
            
            # Run multiple concurrent operations
            tasks = [get_and_release() for _ in range(5)]
            results = await asyncio.gather(*tasks)
            
            # All tasks should complete successfully
            self.assertEqual(len(results), 5)
            for result in results:
                self.assertIsNotNone(result)
    
    def test_pool_concurrent_access_sync(self):
        """Synchronous wrapper for concurrent access test"""
        self.loop.run_until_complete(self.test_pool_concurrent_access())


if __name__ == '__main__':
    unittest.main()