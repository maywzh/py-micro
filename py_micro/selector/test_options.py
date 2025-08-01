"""Tests for selector options."""

import unittest
from unittest.mock import Mock

from .options import (
    Options, SelectOptions, Option, SelectOption,
    with_registry, with_strategy, with_filter, with_logger,
    with_context, with_filters
)
from .strategy import random_strategy, round_robin_strategy
from .filter import filter_label, filter_version
from ..registry import Registry
from ..logger import Logger


class TestOptions(unittest.TestCase):
    """Test cases for Options dataclass."""
    
    def test_options_default_values(self):
        """Test Options default values."""
        opts = Options()
        
        self.assertIsNone(opts.registry)
        self.assertEqual(opts.strategy, random_strategy)
        self.assertEqual(opts.filters, [])
        self.assertIsNone(opts.logger)
    
    def test_options_with_values(self):
        """Test Options with custom values."""
        registry = Mock(spec=Registry)
        strategy = round_robin_strategy
        filters = [filter_label("zone", "us-east")]
        logger = Mock(spec=Logger)
        
        opts = Options(
            registry=registry,
            strategy=strategy,
            filters=filters,
            logger=logger
        )
        
        self.assertEqual(opts.registry, registry)
        self.assertEqual(opts.strategy, strategy)
        self.assertEqual(opts.filters, filters)
        self.assertEqual(opts.logger, logger)
    
    def test_options_mutability(self):
        """Test that Options fields can be modified."""
        opts = Options()
        
        registry = Mock(spec=Registry)
        opts.registry = registry
        self.assertEqual(opts.registry, registry)
        
        strategy = round_robin_strategy
        opts.strategy = strategy
        self.assertEqual(opts.strategy, strategy)
        
        filters = [filter_label("zone", "us-east")]
        opts.filters = filters
        self.assertEqual(opts.filters, filters)


class TestSelectOptions(unittest.TestCase):
    """Test cases for SelectOptions dataclass."""
    
    def test_select_options_default_values(self):
        """Test SelectOptions default values."""
        opts = SelectOptions()
        
        self.assertEqual(opts.filters, [])
        self.assertIsNone(opts.strategy)
        self.assertIsNone(opts.context)
    
    def test_select_options_with_values(self):
        """Test SelectOptions with custom values."""
        filters = [filter_version("v1.0.0")]
        strategy = round_robin_strategy
        context = {"timeout": 30}
        
        opts = SelectOptions(
            filters=filters,
            strategy=strategy,
            context=context
        )
        
        self.assertEqual(opts.filters, filters)
        self.assertEqual(opts.strategy, strategy)
        self.assertEqual(opts.context, context)
    
    def test_select_options_mutability(self):
        """Test that SelectOptions fields can be modified."""
        opts = SelectOptions()
        
        filters = [filter_label("zone", "us-west")]
        opts.filters = filters
        self.assertEqual(opts.filters, filters)
        
        strategy = round_robin_strategy
        opts.strategy = strategy
        self.assertEqual(opts.strategy, strategy)
        
        context = {"retries": 3}
        opts.context = context
        self.assertEqual(opts.context, context)


class TestOptionFunctions(unittest.TestCase):
    """Test cases for option functions."""
    
    def test_with_registry(self):
        """Test with_registry option function."""
        registry = Mock(spec=Registry)
        option_func = with_registry(registry)
        
        # Should return a callable
        self.assertTrue(callable(option_func))
        
        # Apply to options
        opts = Options()
        option_func(opts)
        self.assertEqual(opts.registry, registry)
    
    def test_with_strategy(self):
        """Test with_strategy option function."""
        strategy = round_robin_strategy
        option_func = with_strategy(strategy)
        
        # Should return a callable
        self.assertTrue(callable(option_func))
        
        # Apply to options
        opts = Options()
        option_func(opts)
        self.assertEqual(opts.strategy, strategy)
    
    def test_with_filter(self):
        """Test with_filter option function."""
        filter_func = filter_label("zone", "us-east")
        option_func = with_filter(filter_func)
        
        # Should return a callable
        self.assertTrue(callable(option_func))
        
        # Apply to options
        opts = Options()
        option_func(opts)
        self.assertIn(filter_func, opts.filters)
        
        # Test adding multiple filters
        filter_func2 = filter_version("v1.0.0")
        option_func2 = with_filter(filter_func2)
        option_func2(opts)
        
        self.assertIn(filter_func, opts.filters)
        self.assertIn(filter_func2, opts.filters)
        self.assertEqual(len(opts.filters), 2)
    
    def test_with_logger(self):
        """Test with_logger option function."""
        logger = Mock(spec=Logger)
        option_func = with_logger(logger)
        
        # Should return a callable
        self.assertTrue(callable(option_func))
        
        # Apply to options
        opts = Options()
        option_func(opts)
        self.assertEqual(opts.logger, logger)


class TestSelectOptionFunctions(unittest.TestCase):
    """Test cases for select option functions."""
    
    def test_with_context(self):
        """Test with_context select option function."""
        context = {"timeout": 30, "retries": 3}
        option_func = with_context(context)
        
        # Should return a callable
        self.assertTrue(callable(option_func))
        
        # Apply to select options
        opts = SelectOptions()
        option_func(opts)
        self.assertEqual(opts.context, context)
    
    def test_with_filters(self):
        """Test with_filters select option function."""
        filters = [
            filter_label("zone", "us-east"),
            filter_version("v1.0.0")
        ]
        option_func = with_filters(filters)
        
        # Should return a callable
        self.assertTrue(callable(option_func))
        
        # Apply to select options
        opts = SelectOptions()
        option_func(opts)
        self.assertEqual(opts.filters, filters)
    
    def test_with_filters_extends_existing(self):
        """Test that with_filters extends existing filters."""
        existing_filter = filter_label("zone", "us-west")
        opts = SelectOptions(filters=[existing_filter])
        
        new_filters = [
            filter_label("zone", "us-east"),
            filter_version("v1.0.0")
        ]
        option_func = with_filters(new_filters)
        option_func(opts)
        
        # Should have all filters
        self.assertEqual(len(opts.filters), 3)
        self.assertIn(existing_filter, opts.filters)
        for f in new_filters:
            self.assertIn(f, opts.filters)


class TestOptionChaining(unittest.TestCase):
    """Test cases for chaining multiple options."""
    
    def test_multiple_options_chaining(self):
        """Test applying multiple options in sequence."""
        registry = Mock(spec=Registry)
        strategy = round_robin_strategy
        filter1 = filter_label("zone", "us-east")
        filter2 = filter_version("v1.0.0")
        logger = Mock(spec=Logger)
        
        opts = Options()
        
        # Apply options in sequence
        with_registry(registry)(opts)
        with_strategy(strategy)(opts)
        with_filter(filter1)(opts)
        with_filter(filter2)(opts)
        with_logger(logger)(opts)
        
        # Check all options were applied
        self.assertEqual(opts.registry, registry)
        self.assertEqual(opts.strategy, strategy)
        self.assertIn(filter1, opts.filters)
        self.assertIn(filter2, opts.filters)
        self.assertEqual(opts.logger, logger)
    
    def test_select_options_chaining(self):
        """Test applying multiple select options in sequence."""
        context = {"timeout": 30}
        filters = [
            filter_label("zone", "us-east"),
            filter_version("v1.0.0")
        ]
        
        opts = SelectOptions()
        
        # Apply options in sequence
        with_context(context)(opts)
        with_filters(filters)(opts)
        
        # Check all options were applied
        self.assertEqual(opts.context, context)
        self.assertEqual(opts.filters, filters)
    
    def test_option_overriding(self):
        """Test that later options override earlier ones."""
        registry1 = Mock(spec=Registry)
        registry2 = Mock(spec=Registry)
        
        opts = Options()
        
        # Apply first registry
        with_registry(registry1)(opts)
        self.assertEqual(opts.registry, registry1)
        
        # Apply second registry (should override)
        with_registry(registry2)(opts)
        self.assertEqual(opts.registry, registry2)
    
    def test_filter_accumulation(self):
        """Test that filters accumulate rather than override."""
        filter1 = filter_label("zone", "us-east")
        filter2 = filter_version("v1.0.0")
        filter3 = filter_label("env", "prod")
        
        opts = Options()
        
        # Apply filters one by one
        with_filter(filter1)(opts)
        self.assertEqual(len(opts.filters), 1)
        self.assertIn(filter1, opts.filters)
        
        with_filter(filter2)(opts)
        self.assertEqual(len(opts.filters), 2)
        self.assertIn(filter1, opts.filters)
        self.assertIn(filter2, opts.filters)
        
        with_filter(filter3)(opts)
        self.assertEqual(len(opts.filters), 3)
        self.assertIn(filter1, opts.filters)
        self.assertIn(filter2, opts.filters)
        self.assertIn(filter3, opts.filters)


class TestTypeAliases(unittest.TestCase):
    """Test cases for type aliases."""
    
    def test_option_type_alias(self):
        """Test Option type alias."""
        # Option should be a callable that takes Options
        registry = Mock(spec=Registry)
        option_func = with_registry(registry)
        
        # Should be compatible with Option type
        self.assertTrue(callable(option_func))
        
        # Should work with Options
        opts = Options()
        option_func(opts)
        self.assertEqual(opts.registry, registry)
    
    def test_select_option_type_alias(self):
        """Test SelectOption type alias."""
        # SelectOption should be a callable that takes SelectOptions
        context = {"timeout": 30}
        option_func = with_context(context)
        
        # Should be compatible with SelectOption type
        self.assertTrue(callable(option_func))
        
        # Should work with SelectOptions
        opts = SelectOptions()
        option_func(opts)
        self.assertEqual(opts.context, context)


if __name__ == '__main__':
    unittest.main()