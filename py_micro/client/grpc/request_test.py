import unittest
from unittest.mock import Mock

from .request import method_to_grpc


class TestMethodToGRPC(unittest.TestCase):
    """Test cases for method_to_grpc function - equivalent to Go's request_test.go"""
    
    def test_method_to_grpc(self):
        """Test methodToGRPC function - equivalent to Go's TestMethodToGRPC"""
        test_data = [
            {
                "service": "helloworld",
                "method": "Greeter.SayHello",
                "expect": "/helloworld.Greeter/SayHello"
            },
            {
                "service": "helloworld",
                "method": "/helloworld.Greeter/SayHello",
                "expect": "/helloworld.Greeter/SayHello"
            },
            {
                "service": "",
                "method": "/helloworld.Greeter/SayHello",
                "expect": "/helloworld.Greeter/SayHello"
            },
            {
                "service": "",
                "method": "Greeter.SayHello",
                "expect": "/Greeter/SayHello"
            }
        ]
        
        for data in test_data:
            with self.subTest(service=data["service"], method=data["method"]):
                result = method_to_grpc(data["service"], data["method"])
                self.assertEqual(
                    result, 
                    data["expect"],
                    f"Expected {data['expect']}, got {result} for service='{data['service']}', method='{data['method']}'"
                )
    
    def test_method_to_grpc_edge_cases(self):
        """Test edge cases for method_to_grpc function"""
        # Test with None values
        result = method_to_grpc(None, "Greeter.SayHello")
        self.assertEqual(result, "/Greeter/SayHello")
        
        # Test with empty method
        result = method_to_grpc("service", "")
        self.assertEqual(result, "/service./")
        
        # Test with method without dot
        result = method_to_grpc("service", "SayHello")
        self.assertEqual(result, "/service.SayHello/")
        
        # Test with multiple dots in method
        result = method_to_grpc("service", "Package.Greeter.SayHello")
        self.assertEqual(result, "/service.Package.Greeter/SayHello")
    
    def test_method_to_grpc_complex_service_names(self):
        """Test method_to_grpc with complex service names"""
        test_cases = [
            {
                "service": "com.example.service",
                "method": "Greeter.SayHello",
                "expect": "/com.example.service.Greeter/SayHello"
            },
            {
                "service": "microservice-v1",
                "method": "UserService.GetUser",
                "expect": "/microservice-v1.UserService/GetUser"
            },
            {
                "service": "api.v2.users",
                "method": "/api.v2.users.UserService/CreateUser",
                "expect": "/api.v2.users.UserService/CreateUser"
            }
        ]
        
        for case in test_cases:
            with self.subTest(service=case["service"], method=case["method"]):
                result = method_to_grpc(case["service"], case["method"])
                self.assertEqual(
                    result,
                    case["expect"],
                    f"Expected {case['expect']}, got {result}"
                )
    
    def test_method_to_grpc_already_formatted(self):
        """Test method_to_grpc with already formatted gRPC methods"""
        # Method already in gRPC format should remain unchanged
        grpc_methods = [
            "/helloworld.Greeter/SayHello",
            "/com.example.UserService/GetUser",
            "/api.v1.OrderService/CreateOrder"
        ]
        
        for method in grpc_methods:
            with self.subTest(method=method):
                # With service name
                result = method_to_grpc("anyservice", method)
                self.assertEqual(result, method)
                
                # Without service name
                result = method_to_grpc("", method)
                self.assertEqual(result, method)
                
                # With None service
                result = method_to_grpc(None, method)
                self.assertEqual(result, method)
    
    def test_method_to_grpc_special_characters(self):
        """Test method_to_grpc with special characters"""
        test_cases = [
            {
                "service": "service-name",
                "method": "Service_Name.Method_Name",
                "expect": "/service-name.Service_Name/Method_Name"
            },
            {
                "service": "service_with_underscores",
                "method": "ServiceName.MethodName",
                "expect": "/service_with_underscores.ServiceName/MethodName"
            }
        ]
        
        for case in test_cases:
            with self.subTest(service=case["service"], method=case["method"]):
                result = method_to_grpc(case["service"], case["method"])
                self.assertEqual(
                    result,
                    case["expect"],
                    f"Expected {case['expect']}, got {result}"
                )


class TestGRPCRequestFormatting(unittest.TestCase):
    """Additional test cases for gRPC request formatting"""
    
    def test_service_method_parsing(self):
        """Test parsing of service and method components"""
        # Test standard format
        service = "helloworld"
        method = "Greeter.SayHello"
        result = method_to_grpc(service, method)
        
        # Verify the result follows gRPC convention
        self.assertTrue(result.startswith("/"))
        self.assertIn(service, result)
        self.assertIn("Greeter", result)
        self.assertIn("SayHello", result)
        self.assertEqual(result.count("/"), 2)  # Should have exactly 2 slashes
    
    def test_method_validation(self):
        """Test validation of method format"""
        # Valid method formats
        valid_methods = [
            "Service.Method",
            "/package.Service/Method",
            "Package.Service.Method"
        ]
        
        for method in valid_methods:
            with self.subTest(method=method):
                result = method_to_grpc("test", method)
                self.assertIsInstance(result, str)
                self.assertTrue(len(result) > 0)
    
    def test_grpc_path_structure(self):
        """Test that generated paths follow gRPC structure"""
        service = "testservice"
        method = "TestService.TestMethod"
        result = method_to_grpc(service, method)
        
        # Should follow pattern: /service.package/method
        parts = result.split("/")
        self.assertEqual(len(parts), 3)  # ['', 'service.package', 'method']
        self.assertEqual(parts[0], "")  # First part should be empty (leading slash)
        self.assertIn(service, parts[1])  # Service should be in the package part
        self.assertEqual(parts[2], "TestMethod")  # Method should be the last part


if __name__ == '__main__':
    unittest.main()