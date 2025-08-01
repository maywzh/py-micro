import pytest
import asyncio
from unittest.mock import AsyncMock

from .mock import MockServer
from py_micro.server import options as server_options


class TestMockServer:
    """Test cases for MockServer implementation"""
    
    @pytest.mark.asyncio
    async def test_mock_server_basic(self):
        """Test basic MockServer functionality"""
        srv = MockServer(
            server_options.name("mock"),
            server_options.version("latest"),
        )
        
        assert srv.options().name == "mock"
        assert srv.options().version == "latest"
        
        # Test init with new version
        await srv.init(server_options.version("test"))
        assert srv.options().version == "test"
    
    @pytest.mark.asyncio
    async def test_mock_server_handler(self):
        """Test handler registration and handling"""
        srv = MockServer()
        
        # Create a test handler function
        def test_handler():
            return "foo"
        
        # Create new handler
        h = srv.new_handler(test_handler)
        
        # Handle the handler
        await srv.handle(h)
        
        # Verify handler was registered
        assert len(srv._handlers) > 0
    
    @pytest.mark.asyncio
    async def test_mock_server_subscriber(self):
        """Test subscriber registration and subscription"""
        srv = MockServer()
        
        # Create a test subscriber function
        def test_subscriber():
            return "foo"
        
        # Create new subscriber
        sub = srv.new_subscriber("test", test_subscriber)
        
        # Subscribe
        await srv.subscribe(sub)
        
        # Verify subscriber properties
        assert sub.topic() == "test"
        assert len(srv._subscribers) > 0
    
    @pytest.mark.asyncio
    async def test_mock_server_lifecycle(self):
        """Test server lifecycle methods"""
        srv = MockServer()
        
        # Test start
        await srv.start()
        assert srv._started
        
        # Test register
        await srv.register()
        assert srv._registered
        
        # Test deregister
        await srv.deregister()
        assert not srv._registered
        
        # Test stop
        await srv.stop()
        assert not srv._started
    
    @pytest.mark.asyncio
    async def test_mock_server_string_representation(self):
        """Test string representation of MockServer"""
        srv = MockServer(server_options.name("test-server"))
        
        str_repr = str(srv)
        assert "MockServer" in str_repr
        assert "test-server" in str_repr
    
    @pytest.mark.asyncio
    async def test_mock_server_options_update(self):
        """Test options update functionality"""
        srv = MockServer()
        
        # Initial options
        initial_name = srv.options().name
        
        # Update options
        await srv.init(
            server_options.name("updated-name"),
            server_options.version("v2.0.0")
        )
        
        # Verify updates
        assert srv.options().name == "updated-name"
        assert srv.options().version == "v2.0.0"
    
    @pytest.mark.asyncio
    async def test_mock_server_error_handling(self):
        """Test error handling in MockServer"""
        srv = MockServer()
        
        # Test handling invalid handler
        with pytest.raises(Exception):
            await srv.handle(None)
        
        # Test subscribing invalid subscriber
        with pytest.raises(Exception):
            await srv.subscribe(None)
    
    @pytest.mark.asyncio
    async def test_mock_server_concurrent_operations(self):
        """Test concurrent operations on MockServer"""
        srv = MockServer()
        
        # Create multiple handlers concurrently
        async def create_handler(i):
            def handler():
                return f"handler_{i}"
            h = srv.new_handler(handler)
            await srv.handle(h)
        
        # Create multiple subscribers concurrently
        async def create_subscriber(i):
            def subscriber():
                return f"subscriber_{i}"
            sub = srv.new_subscriber(f"topic_{i}", subscriber)
            await srv.subscribe(sub)
        
        # Run concurrent operations
        tasks = []
        for i in range(5):
            tasks.append(create_handler(i))
            tasks.append(create_subscriber(i))
        
        await asyncio.gather(*tasks)
        
        # Verify all handlers and subscribers were registered
        assert len(srv._handlers) == 5
        assert len(srv._subscribers) == 5


if __name__ == "__main__":
    pytest.main([__file__])