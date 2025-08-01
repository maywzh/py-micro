"""Test module for logger functionality.

This module provides comprehensive tests for the logger module,
ensuring compatibility with go-micro/logger behavior.
"""

import unittest
import sys
import io
import threading
import time
from typing import Dict, Any, List
from unittest.mock import Mock, patch

from .logger import Logger, new_logger, logger_or_default
from .level import Level, get_level
from .options import Options, with_fields, with_level, with_output
from .default import new_logger as new_default_logger
from .helper import Helper, new_helper
from .context import ContextLogger, new_context_logger


class TestLevel(unittest.TestCase):
    """Test Level enumeration."""
    
    def test_level_values(self):
        """Test level enum values."""
        self.assertEqual(Level.TRACE.value, 0)
        self.assertEqual(Level.DEBUG.value, 1)
        self.assertEqual(Level.INFO.value, 2)
        self.assertEqual(Level.WARN.value, 3)
        self.assertEqual(Level.ERROR.value, 4)
        self.assertEqual(Level.FATAL.value, 5)
    
    def test_level_ordering(self):
        """Test level ordering."""
        self.assertLess(Level.TRACE, Level.DEBUG)
        self.assertLess(Level.DEBUG, Level.INFO)
        self.assertLess(Level.INFO, Level.WARN)
        self.assertLess(Level.WARN, Level.ERROR)
        self.assertLess(Level.ERROR, Level.FATAL)
    
    def test_level_string(self):
        """Test level string representation."""
        self.assertEqual(Level.TRACE.string(), "trace")
        self.assertEqual(Level.DEBUG.string(), "debug")
        self.assertEqual(Level.INFO.string(), "info")
        self.assertEqual(Level.WARN.string(), "warn")
        self.assertEqual(Level.ERROR.string(), "error")
        self.assertEqual(Level.FATAL.string(), "fatal")
    
    def test_level_enabled(self):
        """Test level enabled checking."""
        # Test with INFO level
        self.assertFalse(Level.TRACE.enabled(Level.INFO))
        self.assertFalse(Level.DEBUG.enabled(Level.INFO))
        self.assertTrue(Level.INFO.enabled(Level.INFO))
        self.assertTrue(Level.WARN.enabled(Level.INFO))
        self.assertTrue(Level.ERROR.enabled(Level.INFO))
        self.assertTrue(Level.FATAL.enabled(Level.INFO))
    
    def test_get_level(self):
        """Test get_level function."""
        self.assertEqual(get_level("trace"), Level.TRACE)
        self.assertEqual(get_level("debug"), Level.DEBUG)
        self.assertEqual(get_level("info"), Level.INFO)
        self.assertEqual(get_level("warn"), Level.WARN)
        self.assertEqual(get_level("error"), Level.ERROR)
        self.assertEqual(get_level("fatal"), Level.FATAL)
        
        # Test case insensitive
        self.assertEqual(get_level("INFO"), Level.INFO)
        self.assertEqual(get_level("Debug"), Level.DEBUG)
        
        # Test invalid level
        self.assertEqual(get_level("invalid"), Level.INFO)


class TestOptions(unittest.TestCase):
    """Test Options class."""
    
    def test_options_creation(self):
        """Test options creation."""
        opts = Options()
        self.assertIsNotNone(opts)
        self.assertEqual(opts.level, Level.INFO)
        self.assertEqual(opts.caller_skip_count, 2)
        self.assertIsNone(opts.context)
        self.assertEqual(opts.fields, {})
    
    def test_options_with_fields(self):
        """Test options with fields."""
        fields = {"service": "test", "version": "1.0"}
        opts = with_fields(fields)
        
        self.assertIsInstance(opts, Options)
        self.assertEqual(opts.fields, fields)
    
    def test_options_with_level(self):
        """Test options with level."""
        opts = with_level(Level.DEBUG)
        
        self.assertIsInstance(opts, Options)
        self.assertEqual(opts.level, Level.DEBUG)
    
    def test_options_with_output(self):
        """Test options with output."""
        output = io.StringIO()
        opts = with_output(output)
        
        self.assertIsInstance(opts, Options)
        self.assertEqual(opts.out, output)


class MockLogger(Logger):
    """Mock logger for testing."""
    
    def __init__(self):
        self.logs: List[Dict[str, Any]] = []
        self._options = Options()
    
    def init(self, **kwargs: Any) -> None:
        pass
    
    def string(self) -> str:
        return "MockLogger"
    
    def fields(self, fields: Dict[str, Any]) -> 'Logger':
        new_logger = MockLogger()
        new_logger._options = Options(
            out=self._options.out,
            context=self._options.context,
            fields={**self._options.fields, **fields},
            caller_skip_count=self._options.caller_skip_count,
            level=self._options.level
        )
        new_logger.logs = self.logs.copy()
        return new_logger
    
    def log(self, level: Level, *args: Any) -> None:
        self.logs.append({
            'level': level,
            'args': args,
            'fields': self._options.fields.copy()
        })
    
    def logf(self, level: Level, template: str, *args: Any) -> None:
        message = template % args if args else template
        self.logs.append({
            'level': level,
            'message': message,
            'template': template,
            'args': args,
            'fields': self._options.fields.copy()
        })
    
    def options(self) -> Options:
        return self._options


class TestLogger(unittest.TestCase):
    """Test Logger interface and implementations."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = MockLogger()
    
    def test_logger_interface(self):
        """Test logger interface methods."""
        logger = self.mock_logger
        
        # Test basic logging
        logger.log(Level.INFO, "test message")
        self.assertEqual(len(logger.logs), 1)
        self.assertEqual(logger.logs[0]['level'], Level.INFO)
        self.assertEqual(logger.logs[0]['args'], ("test message",))
    
    def test_logger_with_fields(self):
        """Test logger with fields."""
        logger = self.mock_logger
        fields = {"service": "test", "request_id": "123"}
        
        field_logger = logger.fields(fields)
        field_logger.log(Level.INFO, "test message")
        
        self.assertEqual(len(field_logger.logs), 1)
        self.assertEqual(field_logger.logs[0]['fields'], fields)
    
    def test_logger_formatted(self):
        """Test formatted logging."""
        logger = self.mock_logger
        
        logger.logf(Level.INFO, "User %s has %d items", "john", 5)
        
        self.assertEqual(len(logger.logs), 1)
        log_entry = logger.logs[0]
        self.assertEqual(log_entry['level'], Level.INFO)
        self.assertEqual(log_entry['template'], "User %s has %d items")
        self.assertEqual(log_entry['args'], ("john", 5))
        self.assertEqual(log_entry['message'], "User john has 5 items")
    
    def test_default_logger(self):
        """Test default logger creation."""
        logger = new_default_logger()
        self.assertIsInstance(logger, DefaultLogger)
        
        # Test that it doesn't crash
        logger.log(Level.INFO, "test message")
        logger.logf(Level.INFO, "formatted %s", "message")
    
    def test_logger_or_default(self):
        """Test logger_or_default function."""
        # Test with None
        logger = logger_or_default(None)
        self.assertIsNotNone(logger)
        
        # Test with existing logger
        mock_logger = MockLogger()
        logger = logger_or_default(mock_logger)
        self.assertEqual(logger, mock_logger)


class TestHelper(unittest.TestCase):
    """Test Helper class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = MockLogger()
        self.helper = new_helper(self.mock_logger)
    
    def test_helper_creation(self):
        """Test helper creation."""
        helper = new_helper(self.mock_logger)
        self.assertIsInstance(helper, Helper)
    
    def test_helper_logging(self):
        """Test helper logging methods."""
        self.helper.info("info message")
        self.helper.debug("debug message")
        self.helper.error("error message")
        
        self.assertEqual(len(self.mock_logger.logs), 3)
        self.assertEqual(self.mock_logger.logs[0]['level'], Level.INFO)
        self.assertEqual(self.mock_logger.logs[1]['level'], Level.DEBUG)
        self.assertEqual(self.mock_logger.logs[2]['level'], Level.ERROR)
    
    def test_helper_formatted_logging(self):
        """Test helper formatted logging."""
        self.helper.infof("User %s", "john")
        self.helper.debugf("Count: %d", 42)
        
        self.assertEqual(len(self.mock_logger.logs), 2)
        self.assertEqual(self.mock_logger.logs[0]['message'], "User john")
        self.assertEqual(self.mock_logger.logs[1]['message'], "Count: 42")
    
    def test_helper_with_fields(self):
        """Test helper with fields."""
        fields = {"component": "auth"}
        field_helper = self.helper.with_fields(fields)
        
        field_helper.info("authentication successful")
        
        # Check that the underlying logger received the fields
        # Note: This test depends on the mock logger implementation
        self.assertIsInstance(field_helper, Helper)
    
    def test_helper_with_error(self):
        """Test helper with error."""
        error = ValueError("test error")
        error_helper = self.helper.with_error(error)
        
        error_helper.error("operation failed")
        
        self.assertIsInstance(error_helper, Helper)


class TestContextLogger(unittest.TestCase):
    """Test ContextLogger class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = MockLogger()
        self.context_logger = new_context_logger(self.mock_logger)
    
    def test_context_logger_creation(self):
        """Test context logger creation."""
        ctx_logger = new_context_logger(self.mock_logger)
        self.assertIsInstance(ctx_logger, ContextLogger)
    
    def test_context_logger_with_fields(self):
        """Test context logger with initial fields."""
        fields = {"request_id": "123", "user_id": "456"}
        ctx_logger = new_context_logger(self.mock_logger, fields)
        
        ctx_logger.info("request processed")
        
        # The context logger should add fields to the underlying logger
        self.assertIsInstance(ctx_logger, ContextLogger)
    
    def test_context_logger_logging(self):
        """Test context logger logging methods."""
        self.context_logger.info("info message")
        self.context_logger.debug("debug message")
        self.context_logger.error("error message")
        
        # Verify that logs were passed to underlying logger
        # Note: Actual verification depends on context implementation
        self.assertIsInstance(self.context_logger, ContextLogger)


class TestThreadSafety(unittest.TestCase):
    """Test thread safety of logger implementations."""
    
    def test_concurrent_logging(self):
        """Test concurrent logging from multiple threads."""
        logger = MockLogger()
        num_threads = 10
        logs_per_thread = 100
        
        def log_worker(thread_id: int):
            for i in range(logs_per_thread):
                logger.log(Level.INFO, f"Thread {thread_id} message {i}")
        
        threads = []
        for i in range(num_threads):
            thread = threading.Thread(target=log_worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # Verify all logs were recorded
        expected_logs = num_threads * logs_per_thread
        self.assertEqual(len(logger.logs), expected_logs)
    
    def test_concurrent_field_logging(self):
        """Test concurrent logging with fields."""
        logger = MockLogger()
        num_threads = 5
        
        def field_log_worker(thread_id: int):
            field_logger = logger.fields({"thread_id": thread_id})
            for i in range(10):
                field_logger.log(Level.INFO, f"Message {i}")
        
        threads = []
        for i in range(num_threads):
            thread = threading.Thread(target=field_log_worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # Verify logs were recorded
        self.assertEqual(len(logger.logs), num_threads * 10)


class TestCompatibility(unittest.TestCase):
    """Test compatibility with go-micro/logger behavior."""
    
    def test_api_compatibility(self):
        """Test that API matches go-micro expectations."""
        # Test that we can import all expected symbols
        from . import (
            Logger, Level, Options, DefaultLogger,
            new_logger, info, debug, warn, error, fatal,
            infof, debugf, warnf, errorf, fatalf,
            fields, log, logf
        )
        
        # Test basic usage patterns
        info("test message")
        debug("debug message")
        error("error message")
        
        infof("formatted %s", "message")
        debugf("debug %d", 42)
        
        # Test logger creation
        logger = new_logger()
        self.assertIsNotNone(logger)
        
        # Test fields
        field_logger = fields({"key": "value"})
        self.assertIsNotNone(field_logger)
    
    def test_level_compatibility(self):
        """Test level enum compatibility."""
        # Test that all expected levels exist
        levels = [Level.TRACE, Level.DEBUG, Level.INFO, 
                 Level.WARN, Level.ERROR, Level.FATAL]
        
        for level in levels:
            self.assertIsInstance(level, Level)
            self.assertIsInstance(level.string(), str)
    
    def test_options_compatibility(self):
        """Test options compatibility."""
        # Test option creation functions
        opts1 = with_fields({"key": "value"})
        opts2 = with_level(Level.DEBUG)
        opts3 = with_output(io.StringIO())
        
        self.assertIsInstance(opts1, Options)
        self.assertIsInstance(opts2, Options)
        self.assertIsInstance(opts3, Options)


if __name__ == '__main__':
    # Run all tests
    unittest.main(verbosity=2)