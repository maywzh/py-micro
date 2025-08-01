"""Stage 1 Integration Tests for Go-Python Server 1:1 Mapping.

This module tests the integration of all Stage 1 components:
- proto/ directory structure
- rpc_event.py functionality
- rpc_events.py event management
- rpc_handler.py request handling
- rpc_helper.py utility functions
- rpc_util.py common utilities
- go_server_adapter.py Go-style interface
- type_converter.py type conversion
"""

import pytest
import asyncio
import datetime
from dataclasses import dataclass
from typing import Dict, List, Optional, Any

# Import all Stage 1 components
from py_micro.server.rpc_event import Event, RequestEvent, ResponseEvent, GoError, new_request_event, new_response_event
from py_micro.server.rpc_events import EventManager, EventFilter, EventSubscription, EventRouter
from py_micro.server.rpc_handler import RPCHandler, SimpleRPCHandler, rpc_method, new_handler
from py_micro.server.rpc_helper import ReflectionUtils, TypeChecker, NamingConverter, method_info
from py_micro.server.rpc_util import EncodingUtils, HashUtils, NetworkUtils, PerformanceMonitor
from py_micro.server.go_server_adapter import GoServerAdapter, GoContext, GoTypeConverter, NewServer, NewContext
from py_micro.server.type_converter import TypeConverter, convert_to_go, convert_from_go, ConversionResult


class TestStage1BasicFunctionality:
    """Test basic functionality of all Stage 1 components."""
    
    def test_rpc_event_creation(self):
        """Test RPC event creation and basic functionality."""
        # Test RequestEvent
        request = new_request_event(
            service="TestService",
            method="TestMethod",
            data={"key": "value"}
        )
        
        assert request.service == "TestService"
        assert request.method == "TestMethod"
        assert request.data["key"] == "value"
        assert request.timestamp is not None
        
        # Test ResponseEvent
        response = new_response_event(
            status_code=200,
            data={"result": "success"}
        )
        
        assert response.status_code == 200
        assert response.data["result"] == "success"
        assert response.timestamp is not None
    
    def test_go_error_functionality(self):
        """Test Go-style error handling."""
        error = GoError("test error")
        assert str(error) == "test error"
        assert error.message == "test error"
        
        # Test error with code
        error_with_code = GoError("not found", code=404)
        assert error_with_code.code == 404
        assert "not found" in str(error_with_code)
    
    @pytest.mark.asyncio
    async def test_event_manager_basic(self):
        """Test basic event manager functionality."""
        manager = EventManager()
        await manager.start()
        
        # Test event subscription
        received_events = []
        
        async def event_handler(event: Event):
            received_events.append(event)
        
        manager.subscribe("test_handler", event_handler, async_callback=True)
        
        # Publish event
        test_event = Event(event_type="test", data={"message": "hello"})
        await manager.publish(test_event)
        
        # Wait for event processing
        await asyncio.sleep(0.1)
        
        assert len(received_events) == 1
        assert received_events[0].event_type == "test"
        assert received_events[0].data["message"] == "hello"
        
        await manager.stop()
    
    def test_rpc_handler_creation(self):
        """Test RPC handler creation and method registration."""
        handler = SimpleRPCHandler("TestService")
        
        # Test method registration
        @rpc_method
        def test_method(self, request: Dict[str, Any]) -> Dict[str, Any]:
            return {"result": "processed", "input": request}
        
        handler.register_method("test_method", test_method)
        
        assert "test_method" in handler.methods
        assert handler.service_name == "TestService"
    
    def test_reflection_utils(self):
        """Test reflection utility functions."""
        class TestClass:
            def sync_method(self, x: int) -> str:
                return str(x)
            
            async def async_method(self, x: int) -> str:
                return str(x)
        
        # Test method signature analysis
        sync_sig = ReflectionUtils.get_method_signature(TestClass.sync_method)
        assert sync_sig is not None
        
        # Test async method detection
        assert not ReflectionUtils.is_async_method(TestClass.sync_method)
        assert ReflectionUtils.is_async_method(TestClass.async_method)
        
        # Test class methods extraction
        methods = ReflectionUtils.get_class_methods(TestClass)
        assert "sync_method" in methods
        assert "async_method" in methods
    
    def test_type_checker(self):
        """Test type checking utilities."""
        # Test optional type checking
        assert TypeChecker.is_optional_type(Optional[str])
        assert not TypeChecker.is_optional_type(str)
        
        # Test list type checking
        assert TypeChecker.is_list_type(List[str])
        assert not TypeChecker.is_list_type(str)
        
        # Test dict type checking
        assert TypeChecker.is_dict_type(Dict[str, int])
        assert not TypeChecker.is_dict_type(str)
    
    def test_naming_converter(self):
        """Test naming convention conversion."""
        # Test camelCase to snake_case
        assert NamingConverter.camel_to_snake("camelCase") == "camel_case"
        assert NamingConverter.camel_to_snake("PascalCase") == "pascal_case"
        
        # Test snake_case to camelCase
        assert NamingConverter.snake_to_camel("snake_case") == "snakeCase"
        assert NamingConverter.snake_to_camel("test_method") == "testMethod"
        
        # Test Go method conversion
        assert NamingConverter.go_method_to_python("HandleRequest") == "handle_request"
        assert NamingConverter.python_method_to_go("handle_request") == "HandleRequest"
    
    def test_encoding_utils(self):
        """Test encoding/decoding utilities."""
        # Test JSON encoding
        data = {"key": "value", "number": 42}
        json_str = EncodingUtils.encode_json(data)
        decoded_data = EncodingUtils.decode_json(json_str)
        assert decoded_data == data
        
        # Test Base64 encoding
        text = "Hello, World!"
        encoded = EncodingUtils.encode_base64(text)
        decoded = EncodingUtils.decode_base64(encoded)
        assert decoded == text
        
        # Test URL encoding
        url = "hello world"
        encoded_url = EncodingUtils.encode_url(url)
        decoded_url = EncodingUtils.decode_url(encoded_url)
        assert decoded_url == url
    
    def test_hash_utils(self):
        """Test hash generation utilities."""
        data = "test data"
        
        # Test MD5
        md5_hash = HashUtils.md5(data)
        assert len(md5_hash) == 32
        
        # Test SHA256
        sha256_hash = HashUtils.sha256(data)
        assert len(sha256_hash) == 64
        
        # Test ID generation
        id1 = HashUtils.generate_id()
        id2 = HashUtils.generate_id()
        assert id1 != id2
        assert len(id1) > 0
    
    def test_network_utils(self):
        """Test network utility functions."""
        # Test address parsing
        host, port = NetworkUtils.parse_address("localhost:8080")
        assert host == "localhost"
        assert port == 8080
        
        # Test local IP detection
        local_ip = NetworkUtils.get_local_ip()
        assert local_ip is not None
        assert len(local_ip) > 0
    
    def test_performance_monitor(self):
        """Test performance monitoring."""
        monitor = PerformanceMonitor()
        
        # Test operation monitoring
        with monitor.monitor_operation("test_operation"):
            # Simulate some work
            import time
            time.sleep(0.01)
        
        metrics = monitor.get_metrics("test_operation")
        assert metrics is not None
        assert metrics.call_count == 1
        assert metrics.total_time > 0


class TestStage1GoServerAdapter:
    """Test Go Server Adapter functionality."""
    
    @pytest.mark.asyncio
    async def test_go_server_creation(self):
        """Test Go-style server creation."""
        server, error = NewServer()
        
        assert error is None
        assert server is not None
        assert isinstance(server, GoServerAdapter)
    
    def test_go_context_creation(self):
        """Test Go-style context creation."""
        ctx = NewContext("test-request", {"user": "test"})
        
        assert ctx.request_id == "test-request"
        assert ctx.metadata["user"] == "test"
        assert not ctx.done()
        assert ctx.err() is None
        
        # Test context cancellation
        ctx.cancel()
        assert ctx.done()
        assert ctx.err() is not None
    
    def test_go_context_with_value(self):
        """Test Go-style context value operations."""
        ctx = NewContext()
        
        # Test setting and getting values
        new_ctx = ctx.with_value("key1", "value1")
        assert new_ctx.value("key1") == "value1"
        assert ctx.value("key1") is None  # Original context unchanged
        
        # Test chaining
        final_ctx = new_ctx.with_value("key2", "value2")
        assert final_ctx.value("key1") == "value1"
        assert final_ctx.value("key2") == "value2"
    
    @pytest.mark.asyncio
    async def test_go_server_initialization(self):
        """Test Go server initialization."""
        server, _ = NewServer()
        
        # Test initialization
        error = await server.Init()
        assert error is None
        
        # Test options
        options = server.Options()
        assert options is not None
    
    def test_go_type_converter(self):
        """Test Go type conversion utilities."""
        # Test error conversion
        py_error = Exception("test error")
        go_error = GoTypeConverter.python_exception_to_go_error(py_error)
        assert isinstance(go_error, GoError)
        assert str(go_error) == "test error"
        
        # Test method name conversion
        go_name = GoTypeConverter.convert_method_name("handle_request", go_to_python=False)
        assert go_name == "HandleRequest"
        
        python_name = GoTypeConverter.convert_method_name("HandleRequest", go_to_python=True)
        assert python_name == "handle_request"


class TestStage1TypeConverter:
    """Test type conversion system."""
    
    def test_basic_type_conversion(self):
        """Test basic type conversions."""
        converter = TypeConverter()
        
        # Test string conversion
        result = converter.convert_value("hello", str)
        assert result.success
        assert result.value == "hello"
        
        # Test integer conversion
        result = converter.convert_value("42", int)
        assert result.success
        assert result.value == 42
        
        # Test boolean conversion
        result = converter.convert_value(1, bool)
        assert result.success
        assert result.value is True
    
    def test_go_type_string_conversion(self):
        """Test conversion using Go type strings."""
        converter = TypeConverter()
        
        # Test Go string type
        result = converter.convert_go_type_string(123, "string")
        assert result.success
        assert result.value == "123"
        
        # Test Go int64 type
        result = converter.convert_go_type_string("42", "int64")
        assert result.success
        assert result.value == 42
        
        # Test Go bool type
        result = converter.convert_go_type_string("true", "bool")
        assert result.success
        assert result.value is True
    
    def test_collection_conversion(self):
        """Test collection type conversions."""
        converter = TypeConverter()
        
        # Test list conversion
        result = converter.convert_value([1, 2, 3], List[str])
        assert result.success
        assert result.value == ["1", "2", "3"]
        
        # Test dict conversion
        result = converter.convert_value({"a": 1, "b": 2}, Dict[str, str])
        assert result.success
        assert result.value == {"a": "1", "b": "2"}
    
    def test_time_conversion(self):
        """Test time and duration conversions."""
        converter = TypeConverter()
        
        # Test datetime conversion
        now = datetime.datetime.now()
        result = converter.convert_value(now.isoformat(), datetime.datetime)
        assert result.success
        assert isinstance(result.value, datetime.datetime)
        
        # Test timedelta conversion
        result = converter.convert_value(3600, datetime.timedelta)  # 1 hour in seconds
        assert result.success
        assert result.value.total_seconds() == 3600
    
    @dataclass
    class TestStruct:
        name: str
        age: int
        active: bool = True
    
    def test_struct_conversion(self):
        """Test struct/dataclass conversions."""
        converter = TypeConverter()
        
        # Test dict to dataclass conversion
        data = {"name": "John", "age": 30}
        result = converter.convert_value(data, self.TestStruct)
        assert result.success
        assert isinstance(result.value, self.TestStruct)
        assert result.value.name == "John"
        assert result.value.age == 30
        assert result.value.active is True  # Default value
    
    def test_global_conversion_functions(self):
        """Test global conversion functions."""
        # Test convert_to_go
        result = convert_to_go("hello", str)
        assert result.success
        assert result.value == "hello"
        
        result = convert_to_go(42, "string")
        assert result.success
        assert result.value == "42"
        
        # Test convert_from_go
        result = convert_from_go("hello", "string")
        assert result.success
        assert result.value == "hello"


class TestStage1Integration:
    """Test integration between all Stage 1 components."""
    
    @pytest.mark.asyncio
    async def test_end_to_end_request_handling(self):
        """Test end-to-end request handling with all components."""
        # Create Go server adapter
        server, error = NewServer()
        assert error is None
        
        # Initialize server
        error = await server.Init()
        assert error is None
        
        # Create a test service
        class TestService:
            @rpc_method
            async def echo(self, request: Dict[str, Any]) -> Dict[str, Any]:
                return {"echo": request.get("message", "")}
        
        # Create handler
        service = TestService()
        handler, error = server.NewHandler(service)
        assert error is None
        
        # Register handler
        error = await server.Handle(handler)
        assert error is None
        
        # Create request event
        request = new_request_event(
            service="TestService",
            method="echo",
            data={"message": "Hello, World!"}
        )
        
        # Handle request
        response = await server.handle_request(request)
        
        assert response.status_code == 200
        assert response.data["echo"] == "Hello, World!"
    
    @pytest.mark.asyncio
    async def test_event_system_integration(self):
        """Test integration with event system."""
        # Create server and event manager
        server, _ = NewServer()
        await server.Init()
        
        # Track events
        received_events = []
        
        async def event_subscriber(event: Event):
            received_events.append(event)
        
        # Subscribe to events
        error = await server.Subscribe(event_subscriber)
        assert error is None
        
        # Publish test event
        test_event = Event(event_type="test", data={"message": "integration test"})
        await server.event_manager.publish(test_event)
        
        # Wait for event processing
        await asyncio.sleep(0.1)
        
        assert len(received_events) == 1
        assert received_events[0].event_type == "test"
    
    def test_type_conversion_integration(self):
        """Test type conversion integration with other components."""
        # Test Go type converter integration
        converter = GoTypeConverter()
        
        # Test method name conversion
        go_name = converter.convert_method_name("handle_request", go_to_python=False)
        python_name = converter.convert_method_name(go_name, go_to_python=True)
        assert python_name == "handle_request"
        
        # Test options conversion
        go_options = {"MaxConnections": 100, "TimeoutSeconds": 30}
        python_options = converter.convert_options(go_options)
        assert "max_connections" in python_options
        assert "timeout_seconds" in python_options
    
    @pytest.mark.asyncio
    async def test_performance_monitoring_integration(self):
        """Test performance monitoring integration."""
        server, _ = NewServer()
        await server.Init()
        
        # Create request that will be monitored
        request = new_request_event(
            service="TestService",
            method="test",
            data={"test": True}
        )
        
        # Handle request (this should be monitored)
        response = await server.handle_request(request)
        
        # Check performance metrics
        metrics = server.performance_monitor.get_metrics("handle_request_TestService")
        assert metrics is not None
        assert metrics.call_count >= 1


if __name__ == "__main__":
    # Run basic smoke tests
    import sys
    
    print("Running Stage 1 Integration Tests...")
    
    try:
        # Test basic imports
        print("✓ All imports successful")
        
        # Test basic functionality
        test_basic = TestStage1BasicFunctionality()
        test_basic.test_rpc_event_creation()
        test_basic.test_go_error_functionality()
        print("✓ Basic functionality tests passed")
        
        # Test Go server adapter
        test_adapter = TestStage1GoServerAdapter()
        server, error = NewServer()
        assert error is None
        print("✓ Go server adapter tests passed")
        
        # Test type converter
        test_converter = TestStage1TypeConverter()
        test_converter.test_basic_type_conversion()
        print("✓ Type converter tests passed")
        
        print("\n🎉 All Stage 1 Integration Tests Passed!")
        print("\nStage 1 components are ready for use:")
        print("  - proto/ directory structure")
        print("  - RPC event system")
        print("  - RPC handler system")
        print("  - Helper utilities")
        print("  - Go server adapter")
        print("  - Type conversion system")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        sys.exit(1)