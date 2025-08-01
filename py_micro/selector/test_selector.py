"""Tests for selector interface and core functionality."""

import unittest
from unittest.mock import Mock

from .selector import Selector, ErrNotFound, ErrNoneAvailable
from .options import Options, SelectOptions
from .default import RegistrySelector
from .test_common import create_test_services
from ..registry import Registry
from ..logger import Logger


class MockSelector(Selector):
    """Mock selector implementation for testing."""
    
    def __init__(self):
        self.initialized = False
        self.closed = False
        self._options = Options()
    
    def init(self, *opts):
        """Initialize the selector."""
        for opt in opts:
            opt(self._options)
        self.initialized = True
    
    def options(self):
        """Get selector options."""
        return self._options
    
    def select(self, service, opts=None):
        """Select a service."""
        if not self.initialized:
            raise RuntimeError("Selector not initialized")
        
        if service == "notfound":
            raise ErrNotFound("Service not found")
        
        if service == "noneAvailable":
            raise ErrNoneAvailable("No nodes available")
        
        # Return a mock next function
        def next_func():
            return Mock(id="mock-node")
        
        return next_func
    
    def mark(self, service, node, err):
        """Mark a service node."""
        pass
    
    def reset(self, service):
        """Reset a service."""
        pass
    
    def close(self):
        """Close the selector."""
        self.closed = True
    
    def string(self):
        """String representation."""
        return "mock"


class TestSelectorInterface(unittest.TestCase):
    """Test cases for Selector interface."""
    
    def test_selector_abstract_methods(self):
        """Test that Selector is abstract and requires implementation."""
        # Should not be able to instantiate Selector directly
        with self.assertRaises(TypeError):
            Selector()
    
    def test_mock_selector_implementation(self):
        """Test mock selector implementation."""
        selector = MockSelector()
        
        # Test initialization
        self.assertFalse(selector.initialized)
        selector.init()
        self.assertTrue(selector.initialized)
        
        # Test options
        options = selector.options()
        self.assertIsInstance(options, Options)
        
        # Test successful selection
        next_func = selector.select("test.service")
        self.assertIsNotNone(next_func)
        
        node = next_func()
        self.assertIsNotNone(node)
        self.assertEqual(node.id, "mock-node")
        
        # Test error cases
        with self.assertRaises(ErrNotFound):
            selector.select("notfound")
        
        with self.assertRaises(ErrNoneAvailable):
            selector.select("noneAvailable")
        
        # Test mark and reset (should not raise)
        selector.mark("service", Mock(), None)
        selector.reset("service")
        
        # Test close
        self.assertFalse(selector.closed)
        selector.close()
        self.assertTrue(selector.closed)
        
        # Test string representation
        self.assertEqual(selector.string(), "mock")


class TestSelectorErrors(unittest.TestCase):
    """Test cases for selector errors."""
    
    def test_err_not_found(self):
        """Test ErrNotFound exception."""
        err = ErrNotFound("Service not found")
        self.assertIsInstance(err, Exception)
        self.assertEqual(str(err), "Service not found")
    
    def test_err_none_available(self):
        """Test ErrNoneAvailable exception."""
        err = ErrNoneAvailable("No nodes available")
        self.assertIsInstance(err, Exception)
        self.assertEqual(str(err), "No nodes available")
    
    def test_error_inheritance(self):
        """Test that selector errors inherit from Exception."""
        err1 = ErrNotFound("test")
        err2 = ErrNoneAvailable("test")
        
        self.assertIsInstance(err1, Exception)
        self.assertIsInstance(err2, Exception)
        
        # Test catching as generic Exception
        try:
            raise ErrNotFound("test")
        except Exception as e:
            self.assertIsInstance(e, ErrNotFound)
        
        try:
            raise ErrNoneAvailable("test")
        except Exception as e:
            self.assertIsInstance(e, ErrNoneAvailable)


class TestSelectorIntegration(unittest.TestCase):
    """Integration tests for selector functionality."""
    
    def test_registry_selector_implements_interface(self):
        """Test that RegistrySelector properly implements Selector interface."""
        selector = RegistrySelector()
        
        # Should be instance of Selector
        self.assertIsInstance(selector, Selector)
        
        # Should have all required methods
        self.assertTrue(hasattr(selector, 'init'))
        self.assertTrue(hasattr(selector, 'options'))
        self.assertTrue(hasattr(selector, 'select'))
        self.assertTrue(hasattr(selector, 'mark'))
        self.assertTrue(hasattr(selector, 'reset'))
        self.assertTrue(hasattr(selector, 'close'))
        self.assertTrue(hasattr(selector, 'string'))
        
        # Methods should be callable
        self.assertTrue(callable(selector.init))
        self.assertTrue(callable(selector.options))
        self.assertTrue(callable(selector.select))
        self.assertTrue(callable(selector.mark))
        self.assertTrue(callable(selector.reset))
        self.assertTrue(callable(selector.close))
        self.assertTrue(callable(selector.string))
    
    def test_selector_lifecycle(self):
        """Test complete selector lifecycle."""
        from .options import with_registry
        from ..registry import Registry
        
        # Create mock registry
        registry = Mock(spec=Registry)
        registry.get_service.return_value = create_test_services()[:1]
        
        # Create and initialize selector
        selector = RegistrySelector()
        selector.init(with_registry(registry))
        
        # Test options
        options = selector.options()
        self.assertEqual(options.registry, registry)
        
        # Test string representation
        self.assertEqual(selector.string(), "registry")
        
        # Test close
        selector.close()  # Should not raise
    
    def test_selector_with_different_options(self):
        """Test selector with various option combinations."""
        from .options import with_registry, with_strategy, with_filter
        from .strategy import round_robin_strategy
        from .filter import filter_label
        from ..registry import Registry
        
        registry = Mock(spec=Registry)
        strategy = round_robin_strategy
        filter_func = filter_label("zone", "us-east")
        
        selector = RegistrySelector()
        selector.init(
            with_registry(registry),
            with_strategy(strategy),
            with_filter(filter_func)
        )
        
        options = selector.options()
        self.assertEqual(options.registry, registry)
        self.assertEqual(options.strategy, strategy)
        self.assertIn(filter_func, options.filters)


if __name__ == '__main__':
    unittest.main()