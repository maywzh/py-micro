#!/usr/bin/env python3
"""Tests for the configuration management system."""

import asyncio
import json
import os
import tempfile
import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from py_micro.config import (
    Config,
    ConfigOptions,
    ConfigValue,
    ChangeSet,
    load_config,
    create_config_from_env,
    create_config_from_file,
)
from py_micro.config.source import (
    MemorySource,
    FileSource,
    EnvSource,
)
from py_micro.config.reader import (
    JSONReader,
    YAMLReader,
)
from py_micro.config.loader import (
    MemoryLoader,
    FileLoader,
)


class TestConfigValue:
    """Test ConfigValue data class."""
    
    def test_config_value_creation(self):
        """Test ConfigValue creation."""
        value = ConfigValue(value="test", exists=True)
        assert value.value == "test"
        assert value.exists is True
        
        value = ConfigValue()
        assert value.value is None
        assert value.exists is False
    
    def test_config_value_equality(self):
        """Test ConfigValue equality."""
        value1 = ConfigValue(value="test", exists=True)
        value2 = ConfigValue(value="test", exists=True)
        value3 = ConfigValue(value="other", exists=True)
        
        assert value1 == value2
        assert value1 != value3


class TestChangeSet:
    """Test ChangeSet data class."""
    
    def test_changeset_creation(self):
        """Test ChangeSet creation."""
        changeset = ChangeSet(
            key="test.key",
            old_value="old",
            new_value="new",
            source="test_source"
        )
        
        assert changeset.key == "test.key"
        assert changeset.old_value == "old"
        assert changeset.new_value == "new"
        assert changeset.source == "test_source"
        assert changeset.timestamp is not None


class TestMemorySource:
    """Test MemorySource."""
    
    def test_memory_source_creation(self):
        """Test MemorySource creation."""
        data = {"key": "value", "nested": {"key": "nested_value"}}
        source = MemorySource(data)
        
        assert source.name == "memory"
        assert source.data == data
    
    def test_memory_source_read(self):
        """Test MemorySource read operation."""
        data = {"key": "value", "nested": {"key": "nested_value"}}
        source = MemorySource(data)
        
        result = source.read()
        assert result.data == data
        assert result.format == "dict"
        assert result.source == "memory"
    
    def test_memory_source_write(self):
        """Test MemorySource write operation."""
        source = MemorySource()
        new_data = {"new_key": "new_value"}
        
        source.write(new_data)
        result = source.read()
        assert result.data == new_data


class TestJSONReader:
    """Test JSONReader."""
    
    def test_json_reader_creation(self):
        """Test JSONReader creation."""
        reader = JSONReader()
        assert reader.supports_format("json")
        assert reader.get_format() == "json"
    
    def test_json_reader_read(self):
        """Test JSONReader read operation."""
        reader = JSONReader()
        data = '{"key": "value", "number": 42}'
        
        result = reader.read(data.encode('utf-8'))
        assert result.data == {"key": "value", "number": 42}
        assert result.format == "json"
    
    def test_json_reader_invalid_data(self):
        """Test JSONReader with invalid JSON."""
        reader = JSONReader()
        invalid_data = '{"key": "value",}'
        
        with pytest.raises(Exception):
            reader.read(invalid_data.encode('utf-8'))


class TestMemoryLoader:
    """Test MemoryLoader."""
    
    def test_memory_loader_creation(self):
        """Test MemoryLoader creation."""
        loader = MemoryLoader()
        assert loader.supports_uri("memory://test")
        assert not loader.supports_uri("file://test")
    
    def test_memory_loader_load_save(self):
        """Test MemoryLoader load and save operations."""
        loader = MemoryLoader()
        data = b'{"key": "value"}'
        
        # Save data
        result = loader.save("memory://test", data)
        assert result.success
        
        # Load data
        result = loader.load("memory://test")
        assert result.success
        assert result.data == data
    
    def test_memory_loader_exists_delete(self):
        """Test MemoryLoader exists and delete operations."""
        loader = MemoryLoader()
        data = b'{"key": "value"}'
        
        # Initially doesn't exist
        assert not loader.exists("memory://test")
        
        # Save data
        loader.save("memory://test", data)
        assert loader.exists("memory://test")
        
        # Delete data
        result = loader.delete("memory://test")
        assert result.success
        assert not loader.exists("memory://test")


class TestConfig:
    """Test Config class."""
    
    def test_config_creation(self):
        """Test Config creation."""
        config = Config()
        assert config.options is not None
        assert len(config.sources) == 0
    
    def test_config_with_options(self):
        """Test Config creation with options."""
        options = ConfigOptions(
            auto_reload=False,
            cache_enabled=False
        )
        config = Config(options=options)
        assert config.options.auto_reload is False
        assert config.options.cache_enabled is False
    
    def test_config_add_source(self):
        """Test adding sources to config."""
        config = Config()
        source = MemorySource({"key": "value"})
        
        config.add_source(source)
        assert len(config.sources) == 1
        assert config.sources[0] == source
    
    def test_config_get_set(self):
        """Test config get and set operations."""
        config = Config()
        source = MemorySource({"existing": "value"})
        config.add_source(source)
        
        # Get existing value
        value = config.get("existing")
        assert value == "value"
        
        # Get non-existing value with default
        value = config.get("nonexistent", "default")
        assert value == "default"
        
        # Set new value
        config.set("new_key", "new_value")
        assert config.get("new_key") == "new_value"
    
    def test_config_nested_keys(self):
        """Test config with nested keys."""
        config = Config()
        source = MemorySource({
            "database": {
                "host": "localhost",
                "port": 5432
            }
        })
        config.add_source(source)
        
        # Get nested values
        assert config.get("database.host") == "localhost"
        assert config.get("database.port") == 5432
        
        # Set nested values
        config.set("database.timeout", 30)
        assert config.get("database.timeout") == 30
    
    def test_config_has_delete(self):
        """Test config has and delete operations."""
        config = Config()
        source = MemorySource({"key": "value"})
        config.add_source(source)
        
        # Check existence
        assert config.has("key")
        assert not config.has("nonexistent")
        
        # Delete key
        config.delete("key")
        assert not config.has("key")
    
    def test_config_to_dict(self):
        """Test config to_dict operation."""
        data = {
            "app": {"name": "test", "version": "1.0"},
            "debug": True
        }
        config = Config()
        source = MemorySource(data)
        config.add_source(source)
        
        result = config.to_dict()
        assert result == data
    
    def test_config_multiple_sources(self):
        """Test config with multiple sources."""
        config = Config()
        
        # Add sources in priority order
        source1 = MemorySource({"key1": "value1", "shared": "from_source1"})
        source2 = MemorySource({"key2": "value2", "shared": "from_source2"})
        
        config.add_source(source1)
        config.add_source(source2)
        
        # Last added source should have higher priority
        assert config.get("key1") == "value1"
        assert config.get("key2") == "value2"
        assert config.get("shared") == "from_source2"
    
    def test_config_keys(self):
        """Test config keys operation."""
        data = {
            "app": {"name": "test"},
            "database": {"host": "localhost"},
            "debug": True
        }
        config = Config()
        source = MemorySource(data)
        config.add_source(source)
        
        keys = list(config.keys())
        assert "app.name" in keys
        assert "database.host" in keys
        assert "debug" in keys


class TestFileOperations:
    """Test file-based operations."""
    
    def test_file_source_json(self):
        """Test FileSource with JSON file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            data = {"key": "value", "number": 42}
            json.dump(data, f)
            file_path = f.name
        
        try:
            source = FileSource(file_path)
            result = source.read()
            
            assert result.data == data
            assert result.format == "json"
        finally:
            os.unlink(file_path)
    
    def test_file_loader(self):
        """Test FileLoader operations."""
        with tempfile.NamedTemporaryFile(delete=False) as f:
            file_path = f.name
        
        try:
            loader = FileLoader()
            data = b'{"key": "value"}'
            
            # Save data
            result = loader.save(f"file://{file_path}", data)
            assert result.success
            
            # Load data
            result = loader.load(f"file://{file_path}")
            assert result.success
            assert result.data == data
            
            # Check existence
            assert loader.exists(f"file://{file_path}")
            
            # Delete file
            result = loader.delete(f"file://{file_path}")
            assert result.success
            assert not loader.exists(f"file://{file_path}")
        finally:
            if os.path.exists(file_path):
                os.unlink(file_path)


class TestEnvironmentVariables:
    """Test environment variable operations."""
    
    def test_env_source(self):
        """Test EnvSource."""
        # Set test environment variables
        os.environ['TEST_KEY'] = 'test_value'
        os.environ['TEST_NESTED_KEY'] = 'nested_value'
        os.environ['OTHER_KEY'] = 'other_value'
        
        try:
            source = EnvSource(prefix='TEST_')
            result = source.read()
            
            # Should only include variables with TEST_ prefix
            assert 'key' in result.data
            assert 'nested.key' in result.data
            assert 'other_key' not in result.data
            
            assert result.data['key'] == 'test_value'
            assert result.data['nested.key'] == 'nested_value'
        finally:
            # Clean up
            for key in ['TEST_KEY', 'TEST_NESTED_KEY', 'OTHER_KEY']:
                os.environ.pop(key, None)


class TestConvenienceFunctions:
    """Test convenience functions."""
    
    def test_load_config(self):
        """Test load_config function."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            data = {"app": {"name": "test"}}
            json.dump(data, f)
            file_path = f.name
        
        try:
            config = load_config(file_path)
            assert config.get("app.name") == "test"
        finally:
            os.unlink(file_path)
    
    def test_create_config_from_env(self):
        """Test create_config_from_env function."""
        os.environ['TESTAPP_DEBUG'] = 'true'
        os.environ['TESTAPP_PORT'] = '8080'
        
        try:
            config = create_config_from_env(prefix='TESTAPP_')
            assert config.get('debug') == 'true'
            assert config.get('port') == '8080'
        finally:
            os.environ.pop('TESTAPP_DEBUG', None)
            os.environ.pop('TESTAPP_PORT', None)
    
    def test_create_config_from_file(self):
        """Test create_config_from_file function."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            data = {"database": {"host": "localhost"}}
            json.dump(data, f)
            file_path = f.name
        
        try:
            config = create_config_from_file(file_path)
            assert config.get("database.host") == "localhost"
        finally:
            os.unlink(file_path)


class TestConfigWatching:
    """Test configuration watching functionality."""
    
    @pytest.mark.asyncio
    async def test_config_change_listener(self):
        """Test configuration change listeners."""
        config = Config()
        source = MemorySource({"key": "initial_value"})
        config.add_source(source)
        
        # Set up change listener
        changes = []
        def on_change(key, old_value, new_value):
            changes.append((key, old_value, new_value))
        
        config.on_change(on_change)
        
        # Make changes
        config.set("key", "new_value")
        config.set("new_key", "new_value")
        
        # Allow some time for async operations
        await asyncio.sleep(0.1)
        
        # Check that changes were recorded
        assert len(changes) >= 1


if __name__ == '__main__':
    pytest.main([__file__])