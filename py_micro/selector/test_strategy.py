"""Tests for selector strategies."""

import unittest
from typing import Set

from .strategy import random_strategy, round_robin_strategy, Random, RoundRobin
from .test_common import create_test_services, create_test_service
from ..registry import Node


class TestStrategies(unittest.TestCase):
    """Test cases for selector strategies."""
    
    def setUp(self):
        """Set up test data."""
        self.services = create_test_services()
        self.single_service = [create_test_service("test.service", "v1.0.0", 5)]
        self.empty_services = []
    
    def test_random_strategy(self):
        """Test random strategy."""
        # Test with services
        next_func = random_strategy(self.single_service)
        
        # Should return a node
        node = next_func()
        self.assertIsNotNone(node)
        self.assertIsInstance(node, Node)
        
        # Test multiple calls return different nodes (with high probability)
        nodes = set()
        for _ in range(20):
            node = next_func()
            if node:
                nodes.add(node.id)
        
        # Should have some variety (not always the same node)
        self.assertGreater(len(nodes), 1)
    
    def test_random_strategy_empty(self):
        """Test random strategy with empty services."""
        next_func = random_strategy(self.empty_services)
        node = next_func()
        self.assertIsNone(node)
    
    def test_round_robin_strategy(self):
        """Test round robin strategy."""
        # Test with services
        next_func = round_robin_strategy(self.single_service)
        
        # Should return nodes in round robin fashion
        nodes = []
        for _ in range(10):
            node = next_func()
            self.assertIsNotNone(node)
            nodes.append(node.id)
        
        # Should cycle through all nodes
        unique_nodes = set(nodes)
        expected_nodes = {node.id for node in self.single_service[0].nodes}
        self.assertEqual(unique_nodes, expected_nodes)
        
        # Should repeat the pattern
        self.assertEqual(nodes[0], nodes[5])  # After 5 nodes, should repeat
    
    def test_round_robin_strategy_empty(self):
        """Test round robin strategy with empty services."""
        next_func = round_robin_strategy(self.empty_services)
        node = next_func()
        self.assertIsNone(node)
    
    def test_round_robin_thread_safety(self):
        """Test round robin strategy thread safety."""
        import threading
        import time
        
        next_func = round_robin_strategy(self.single_service)
        results = []
        
        def worker():
            for _ in range(10):
                node = next_func()
                if node:
                    results.append(node.id)
                time.sleep(0.001)  # Small delay to encourage race conditions
        
        # Start multiple threads
        threads = []
        for _ in range(5):
            t = threading.Thread(target=worker)
            threads.append(t)
            t.start()
        
        # Wait for all threads to complete
        for t in threads:
            t.join()
        
        # Should have results from all threads
        self.assertEqual(len(results), 50)  # 5 threads * 10 calls each
        
        # All results should be valid node IDs
        expected_nodes = {node.id for node in self.single_service[0].nodes}
        for node_id in results:
            self.assertIn(node_id, expected_nodes)
    
    def test_strategy_aliases(self):
        """Test Go-style strategy aliases."""
        # Test Random alias
        next_func1 = Random(self.single_service)
        next_func2 = random_strategy(self.single_service)
        
        # Both should return valid nodes
        node1 = next_func1()
        node2 = next_func2()
        self.assertIsNotNone(node1)
        self.assertIsNotNone(node2)
        
        # Test RoundRobin alias
        next_func3 = RoundRobin(self.single_service)
        next_func4 = round_robin_strategy(self.single_service)
        
        # Both should return valid nodes
        node3 = next_func3()
        node4 = next_func4()
        self.assertIsNotNone(node3)
        self.assertIsNotNone(node4)
    
    def test_multiple_services(self):
        """Test strategies with multiple services."""
        # Test with multiple services
        next_func = random_strategy(self.services)
        
        # Should return nodes from any service
        nodes = set()
        for _ in range(50):
            node = next_func()
            if node:
                nodes.add(node.id)
        
        # Should have nodes from multiple services
        expected_nodes = set()
        for service in self.services:
            for node in service.nodes:
                expected_nodes.add(node.id)
        
        # Should have some variety
        self.assertGreater(len(nodes), 1)
        self.assertTrue(nodes.issubset(expected_nodes))


if __name__ == '__main__':
    unittest.main()