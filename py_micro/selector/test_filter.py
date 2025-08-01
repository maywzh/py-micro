"""Tests for selector filters."""

import unittest

from .filter import filter_endpoint, filter_label, filter_version
from .filter import FilterEndpoint, FilterLabel, FilterVersion
from .test_common import create_test_services, create_test_service
from ..registry import Service, Node, Endpoint


class TestFilters(unittest.TestCase):
    """Test cases for selector filters."""
    
    def setUp(self):
        """Set up test data."""
        self.services = create_test_services()
        
        # Create services with specific endpoints
        self.service_with_endpoints = Service(
            name="test.service",
            version="v1.0.0",
            metadata={},
            endpoints=[
                Endpoint(
                    name="GetUser",
                    request={"id": "string"},
                    response={"user": "object"},
                    metadata={}
                ),
                Endpoint(
                    name="CreateUser",
                    request={"user": "object"},
                    response={"id": "string"},
                    metadata={}
                )
            ],
            nodes=[
                Node(
                    id="node-1",
                    address="127.0.0.1",
                    port=8080,
                    metadata={"zone": "us-east", "version": "v1.0.0"}
                ),
                Node(
                    id="node-2",
                    address="127.0.0.2",
                    port=8080,
                    metadata={"zone": "us-west", "version": "v1.1.0"}
                )
            ]
        )
    
    def test_filter_endpoint(self):
        """Test endpoint filter."""
        services = [self.service_with_endpoints]
        
        # Filter by existing endpoint
        filtered = filter_endpoint("GetUser")(services)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].name, "test.service")
        
        # Filter by non-existing endpoint
        filtered = filter_endpoint("NonExistentEndpoint")(services)
        self.assertEqual(len(filtered), 0)
        
        # Filter empty services
        filtered = filter_endpoint("GetUser")([])
        self.assertEqual(len(filtered), 0)
    
    def test_filter_label(self):
        """Test label filter."""
        services = [self.service_with_endpoints]
        
        # Filter by existing label
        filtered = filter_label("zone", "us-east")(services)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 1)
        self.assertEqual(filtered[0].nodes[0].id, "node-1")
        
        # Filter by another label value
        filtered = filter_label("zone", "us-west")(services)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 1)
        self.assertEqual(filtered[0].nodes[0].id, "node-2")
        
        # Filter by non-existing label value
        filtered = filter_label("zone", "eu-central")(services)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 0)
        
        # Filter by non-existing label key
        filtered = filter_label("nonexistent", "value")(services)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 0)
        
        # Filter empty services
        filtered = filter_label("zone", "us-east")([])
        self.assertEqual(len(filtered), 0)
    
    def test_filter_version(self):
        """Test version filter."""
        services = [self.service_with_endpoints]
        
        # Filter by existing version in node metadata
        filtered = filter_version("v1.0.0")(services)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 1)
        self.assertEqual(filtered[0].nodes[0].id, "node-1")
        
        # Filter by another version
        filtered = filter_version("v1.1.0")(services)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 1)
        self.assertEqual(filtered[0].nodes[0].id, "node-2")
        
        # Filter by non-existing version
        filtered = filter_version("v2.0.0")(services)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 0)
        
        # Filter empty services
        filtered = filter_version("v1.0.0")([])
        self.assertEqual(len(filtered), 0)
    
    def test_filter_version_service_level(self):
        """Test version filter at service level."""
        # Test with services that have different versions
        services = self.services  # These have different service versions
        
        # Filter by service version
        filtered = filter_version("v1.0.0")(services)
        service_versions = [s.version for s in filtered if s.nodes]
        self.assertIn("v1.0.0", service_versions)
        
        # Filter by another service version
        filtered = filter_version("v2.0.0")(services)
        service_versions = [s.version for s in filtered if s.nodes]
        self.assertIn("v2.0.0", service_versions)
    
    def test_filter_aliases(self):
        """Test Go-style filter aliases."""
        services = [self.service_with_endpoints]
        
        # Test FilterEndpoint alias
        filtered1 = FilterEndpoint("GetUser")(services)
        filtered2 = filter_endpoint("GetUser")(services)
        self.assertEqual(len(filtered1), len(filtered2))
        
        # Test FilterLabel alias
        filtered3 = FilterLabel("zone", "us-east")(services)
        filtered4 = filter_label("zone", "us-east")(services)
        self.assertEqual(len(filtered3), len(filtered4))
        self.assertEqual(len(filtered3[0].nodes), len(filtered4[0].nodes))
        
        # Test FilterVersion alias
        filtered5 = FilterVersion("v1.0.0")(services)
        filtered6 = filter_version("v1.0.0")(services)
        self.assertEqual(len(filtered5), len(filtered6))
        self.assertEqual(len(filtered5[0].nodes), len(filtered6[0].nodes))
    
    def test_filter_chaining(self):
        """Test chaining multiple filters."""
        services = [self.service_with_endpoints]
        
        # Chain endpoint and label filters
        endpoint_filter = filter_endpoint("GetUser")
        label_filter = filter_label("zone", "us-east")
        
        # Apply filters in sequence
        filtered = endpoint_filter(services)
        filtered = label_filter(filtered)
        
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 1)
        self.assertEqual(filtered[0].nodes[0].id, "node-1")
    
    def test_filter_preserves_service_structure(self):
        """Test that filters preserve service structure."""
        services = [self.service_with_endpoints]
        
        # Apply label filter
        filtered = filter_label("zone", "us-east")(services)
        
        # Check that service structure is preserved
        self.assertEqual(len(filtered), 1)
        service = filtered[0]
        self.assertEqual(service.name, "test.service")
        self.assertEqual(service.version, "v1.0.0")
        self.assertEqual(len(service.endpoints), 2)  # Endpoints should be preserved
        self.assertEqual(len(service.nodes), 1)  # Only filtered nodes
    
    def test_filter_with_no_matching_nodes(self):
        """Test filter behavior when no nodes match."""
        services = [self.service_with_endpoints]
        
        # Filter that matches no nodes
        filtered = filter_label("zone", "nonexistent")(services)
        
        # Should return service with empty nodes list
        self.assertEqual(len(filtered), 1)
        self.assertEqual(len(filtered[0].nodes), 0)
        
        # Service metadata should be preserved
        self.assertEqual(filtered[0].name, "test.service")
        self.assertEqual(filtered[0].version, "v1.0.0")


if __name__ == '__main__':
    unittest.main()