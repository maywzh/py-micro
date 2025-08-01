"""Tests for default selector implementation."""

import unittest
from unittest.mock import Mock, patch, MagicMock
import threading
import time

from .default import RegistrySelector, new_selector
from .selector import ErrNotFound, ErrNoneAvailable
from .options import Options, SelectOptions, with_registry, with_strategy, with_filter
from .strategy import random_strategy, round_robin_strategy
from .filter import filter_label
from .test_common import create_test_services, create_test_service
from ..registry import Registry, Service, Node
from ..registry.cache import Cache
from ..logger import Logger


class MockRegistry(Registry):
    """Mock registry for testing."""
    
    def __init__(self, services=None):
        self.services = services or []
        self._options = Mock()
    
    def init(self, *opts):
        pass
    
    def options(self):
        return self._options
    
    def register(self, service, *opts):
        pass
    
    def deregister(self, service, *opts):
        pass
    
    def get_service(self, name, *opts):
        matching = [s for s in self.services if s.name == name]
        if not matching:
            raise ErrNotFound(f"Service {name} not found")
        return matching
    
    def list_services(self, *opts):
        return [s.name for s in self.services]
    
    def watch(self, *opts):
        pass
    
    def string(self):
        return "mock"


class MockCache(Cache):
    """Mock cache for testing."""
    
    def __init__(self, registry):
        self.registry = registry
        self._options = Mock()
    
    def init(self, *opts):
        pass
    
    def options(self):
        return self._options
    
    def register(self, service, *opts):
        pass
    
    def deregister(self, service, *opts):
        pass
    
    def get_service(self, name, *opts):
        return self.registry.get_service(name, *opts)
    
    def list_services(self, *opts):
        return self.registry.list_services(*opts)
    
    def watch(self, *opts):
        pass
    
    def stop(self):
        pass
    
    def string(self):
        return "mock-cache"


class TestRegistrySelector(unittest.TestCase):
    """Test cases for RegistrySelector."""
    
    def setUp(self):
        """Set up test data."""
        self.services = create_test_services()
        self.registry = MockRegistry(self.services)
        self.cache = MockCache(self.registry)
        
        self.opts = Options(
            registry=self.registry,
            strategy=random_strategy,
            filters=[],
            logger=Mock(spec=Logger)
        )
    
    def test_init(self):
        """Test selector initialization."""
        selector = RegistrySelector()
        
        # Test init with options
        selector.init(with_registry(self.registry))
        self.assertEqual(selector.opts.registry, self.registry)
        
        # Test init with strategy
        selector.init(with_strategy(round_robin_strategy))
        self.assertEqual(selector.opts.strategy, round_robin_strategy)
    
    def test_options(self):
        """Test getting selector options."""
        selector = RegistrySelector(self.opts)
        options = selector.options()
        self.assertEqual(options.registry, self.registry)
        self.assertEqual(options.strategy, random_strategy)
    
    @patch('py_micro.registry.cache.new_cache')
    def test_select_success(self, mock_new_cache):
        """Test successful service selection."""
        mock_new_cache.return_value = self.cache
        
        selector = RegistrySelector(self.opts)
        
        # Test selecting existing service
        select_opts = SelectOptions()
        next_func = selector.select("test.service.1", select_opts)
        
        # Should return a next function
        self.assertIsNotNone(next_func)
        
        # Next function should return a node
        node = next_func()
        self.assertIsNotNone(node)
        self.assertIsInstance(node, Node)
    
    @patch('py_micro.registry.cache.new_cache')
    def test_select_not_found(self, mock_new_cache):
        """Test selecting non-existent service."""
        mock_new_cache.return_value = self.cache
        
        selector = RegistrySelector(self.opts)
        
        # Test selecting non-existent service
        select_opts = SelectOptions()
        with self.assertRaises(ErrNotFound):
            selector.select("nonexistent.service", select_opts)
    
    @patch('py_micro.registry.cache.new_cache')
    def test_select_with_filters(self, mock_new_cache):
        """Test service selection with filters."""
        mock_new_cache.return_value = self.cache
        
        # Create selector with filter
        opts = Options(
            registry=self.registry,
            strategy=random_strategy,
            filters=[filter_label("zone", "zone-0")],
            logger=Mock(spec=Logger)
        )
        selector = RegistrySelector(opts)
        
        select_opts = SelectOptions()
        next_func = selector.select("test.service.1", select_opts)
        
        # Should return a next function
        self.assertIsNotNone(next_func)
        
        # Next function should return a filtered node
        node = next_func()
        if node:  # Filter might result in no nodes
            self.assertIsInstance(node, Node)
    
    @patch('py_micro.registry.cache.new_cache')
    def test_select_with_select_options_filters(self, mock_new_cache):
        """Test service selection with SelectOptions filters."""
        mock_new_cache.return_value = self.cache
        
        selector = RegistrySelector(self.opts)
        
        # Test with SelectOptions filters
        select_opts = SelectOptions(
            filters=[filter_label("zone", "zone-1")]
        )
        next_func = selector.select("test.service.1", select_opts)
        
        # Should return a next function
        self.assertIsNotNone(next_func)
    
    @patch('py_micro.registry.cache.new_cache')
    def test_select_no_nodes_available(self, mock_new_cache):
        """Test selection when no nodes are available after filtering."""
        # Create service with no nodes
        empty_service = Service(
            name="empty.service",
            version="v1.0.0",
            metadata={},
            endpoints=[],
            nodes=[]
        )
        registry = MockRegistry([empty_service])
        cache = MockCache(registry)
        mock_new_cache.return_value = cache
        
        opts = Options(
            registry=registry,
            strategy=random_strategy,
            filters=[],
            logger=Mock(spec=Logger)
        )
        selector = RegistrySelector(opts)
        
        select_opts = SelectOptions()
        with self.assertRaises(ErrNoneAvailable):
            selector.select("empty.service", select_opts)
    
    def test_mark(self):
        """Test marking a service."""
        selector = RegistrySelector(self.opts)
        
        # Mark should not raise an error
        service = self.services[0]
        node = service.nodes[0]
        selector.mark(service, node, None)
    
    def test_reset(self):
        """Test resetting a service."""
        selector = RegistrySelector(self.opts)
        
        # Reset should not raise an error
        service = "test.service"
        selector.reset(service)
    
    @patch('py_micro.registry.cache.new_cache')
    def test_close(self, mock_new_cache):
        """Test closing the selector."""
        mock_cache = Mock()
        mock_new_cache.return_value = mock_cache
        
        selector = RegistrySelector(self.opts)
        
        # Initialize cache by calling select
        try:
            selector.select("test.service.1", SelectOptions())
        except:
            pass  # We don't care about the result, just want to initialize cache
        
        # Close should call cache.stop()
        selector.close()
        mock_cache.stop.assert_called_once()
    
    def test_string(self):
        """Test string representation."""
        selector = RegistrySelector(self.opts)
        result = selector.string()
        self.assertEqual(result, "registry")
    
    def test_thread_safety(self):
        """Test selector thread safety."""
        with patch('py_micro.registry.cache.new_cache') as mock_new_cache:
            mock_new_cache.return_value = self.cache
            
            selector = RegistrySelector(self.opts)
            results = []
            errors = []
            
            def worker():
                try:
                    select_opts = SelectOptions()
                    next_func = selector.select("test.service.1", select_opts)
                    node = next_func()
                    if node:
                        results.append(node.id)
                except Exception as e:
                    errors.append(e)
            
            # Start multiple threads
            threads = []
            for _ in range(10):
                t = threading.Thread(target=worker)
                threads.append(t)
                t.start()
            
            # Wait for all threads to complete
            for t in threads:
                t.join()
            
            # Should have some results and no errors
            self.assertGreater(len(results), 0)
            self.assertEqual(len(errors), 0)


class TestNewSelector(unittest.TestCase):
    """Test cases for new_selector function."""
    
    def test_new_selector_default(self):
        """Test creating new selector with default options."""
        selector = new_selector()
        self.assertIsInstance(selector, RegistrySelector)
    
    def test_new_selector_with_options(self):
        """Test creating new selector with custom options."""
        registry = MockRegistry()
        selector = new_selector(with_registry(registry))
        
        self.assertIsInstance(selector, RegistrySelector)
        self.assertEqual(selector.opts.registry, registry)
    
    def test_new_selector_multiple_options(self):
        """Test creating new selector with multiple options."""
        registry = MockRegistry()
        strategy = round_robin_strategy
        
        selector = new_selector(
            with_registry(registry),
            with_strategy(strategy)
        )
        
        self.assertIsInstance(selector, RegistrySelector)
        self.assertEqual(selector.opts.registry, registry)
        self.assertEqual(selector.opts.strategy, strategy)


if __name__ == '__main__':
    unittest.main()