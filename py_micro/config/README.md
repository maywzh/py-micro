# Configuration Management

The py-micro configuration management system provides a comprehensive, flexible, and powerful way to handle application configuration. It supports multiple sources, formats, validation, transformation, and real-time updates.

## Features

### Core Features
- **Multiple Configuration Sources**: Files, environment variables, command line arguments, HTTP endpoints, memory, and more
- **Multiple Data Formats**: JSON, YAML, TOML, with extensible reader system
- **Hierarchical Configuration**: Merge configurations from multiple sources with priority ordering
- **Hot Reloading**: Watch for configuration changes and update automatically
- **Type Safety**: Built-in type conversion and validation
- **Caching**: Intelligent caching for performance optimization
- **Extensible**: Plugin architecture for custom sources, readers, validators, and transformers

### Advanced Features
- **Configuration Validation**: Schema-based validation with custom validators
- **Data Transformation**: Transform configuration data during loading
- **Secrets Management**: Integration with secret management systems
- **Configuration Merging**: Sophisticated merging strategies for complex configurations
- **Metadata Support**: Track configuration source, timestamps, and other metadata
- **Statistics**: Monitor configuration usage and performance

## Quick Start

### Basic Usage

```python
from py_micro.config import Config, load_config

# Load configuration from a file
config = load_config('config.yaml')

# Get configuration values
db_host = config.get('database.host', 'localhost')
db_port = config.get('database.port', 5432)

# Set configuration values
config.set('app.debug', True)

# Check if a key exists
if config.has('features.authentication'):
    auth_enabled = config.get('features.authentication')
```

### Environment Variables

```python
from py_micro.config import create_config_from_env

# Load configuration from environment variables with prefix
config = create_config_from_env(prefix='MYAPP_')

# MYAPP_DATABASE_HOST -> database.host
# MYAPP_DATABASE_PORT -> database.port
# MYAPP_DEBUG -> debug
```

### Multiple Sources

```python
from py_micro.config import Config, FileSource, EnvSource

config = Config()

# Add sources in priority order (last added wins)
config.add_source(FileSource('config/default.yaml'))  # Base config
config.add_source(FileSource('config/production.yaml'))  # Environment-specific
config.add_source(EnvSource(prefix='APP_'))  # Environment variables
```

### Configuration Watching

```python
from py_micro.config import Config

config = Config()

# Set up change listener
def on_change(key, old_value, new_value):
    print(f"Config changed: {key} = {old_value} -> {new_value}")

config.on_change(on_change)
config.start_watching()

# Configuration will be automatically reloaded when files change
```

## Configuration Sources

### File Sources

Supports various file formats with automatic format detection:

```python
from py_micro.config import FileSource

# Automatic format detection
json_source = FileSource('config.json')
yaml_source = FileSource('config.yaml')
toml_source = FileSource('config.toml')

# Explicit format specification
source = FileSource('config.conf', format='yaml')
```

### Environment Variables

```python
from py_micro.config import EnvSource, SystemEnvSource, AppEnvSource

# Custom prefix and options
env_source = EnvSource(
    prefix='MYAPP_',
    case_sensitive=False,
    nested_separator='__',
    type_conversion=True
)

# System environment (no prefix)
system_env = SystemEnvSource()

# Application environment (APP_ prefix)
app_env = AppEnvSource()
```

### Command Line Arguments

```python
from py_micro.config import CLISource, FlagSource, ArgumentSource

# Parse command line flags
flag_source = FlagSource()

# Parse positional arguments
arg_source = ArgumentSource()

# Custom CLI parsing
cli_source = CLISource(
    parser_type='argparse',
    prefix='--config-',
    nested_separator='.'
)
```

### HTTP Sources

```python
from py_micro.config import HTTPSource

# Load configuration from HTTP endpoint
http_source = HTTPSource(
    url='https://config.example.com/app-config',
    headers={'Authorization': 'Bearer token'},
    timeout=30,
    retry_count=3
)
```

### Memory Sources

```python
from py_micro.config import MemorySource

# In-memory configuration
memory_source = MemorySource({
    'database': {
        'host': 'localhost',
        'port': 5432
    },
    'debug': True
})
```

## Configuration Readers

Readers handle parsing of different data formats:

### JSON Reader

```python
from py_micro.config.reader import JSONReader

reader = JSONReader(
    strict=True,
    allow_comments=True,
    allow_trailing_commas=True
)
```

### YAML Reader

```python
from py_micro.config.reader import YAMLReader

reader = YAMLReader(
    loader='safe',  # safe, full, unsafe
    allow_duplicate_keys=False,
    multi_document=True
)
```

### TOML Reader

```python
from py_micro.config.reader import TOMLReader

reader = TOMLReader(
    backend='tomllib',  # tomllib, toml
    datetime_format='iso'
)
```

## Configuration Loaders

Loaders handle data retrieval from various sources:

### File Loader

```python
from py_micro.config.loader import FileLoader

loader = FileLoader(
    encoding='utf-8',
    create_dirs=True,
    backup_on_save=True,
    atomic_write=True
)
```

### HTTP Loader

```python
from py_micro.config.loader import HTTPLoader

loader = HTTPLoader(
    client='aiohttp',  # aiohttp, httpx
    timeout=30,
    retry_count=3,
    ssl_verify=True
)
```

### Memory Loader

```python
from py_micro.config.loader import MemoryLoader

loader = MemoryLoader(
    namespace='default',
    case_sensitive=True
)
```

## Advanced Configuration

### Configuration Options

```python
from py_micro.config import Config, ConfigOptions

options = ConfigOptions(
    auto_reload=True,
    cache_enabled=True,
    cache_ttl=300,
    validation_enabled=True,
    transformation_enabled=True,
    merge_strategy='deep',
    watch_interval=1.0,
    max_depth=10
)

config = Config(options=options)
```

### Custom Validation

```python
from py_micro.config import Config
from py_micro.config.validator import SchemaValidator

# JSON Schema validation
schema = {
    "type": "object",
    "properties": {
        "database": {
            "type": "object",
            "properties": {
                "host": {"type": "string"},
                "port": {"type": "integer", "minimum": 1, "maximum": 65535}
            },
            "required": ["host", "port"]
        }
    }
}

validator = SchemaValidator(schema)
config = Config()
config.add_validator(validator)
```

### Data Transformation

```python
from py_micro.config import Config
from py_micro.config.transformer import TypeTransformer, KeyTransformer

config = Config()

# Convert string values to appropriate types
type_transformer = TypeTransformer({
    'port': int,
    'debug': bool,
    'timeout': float
})

# Transform key names
key_transformer = KeyTransformer({
    'db_host': 'database.host',
    'db_port': 'database.port'
})

config.add_transformer(type_transformer)
config.add_transformer(key_transformer)
```

### Configuration Merging

```python
from py_micro.config import Config
from py_micro.config.merger import DeepMerger, OverrideMerger

config = Config()

# Deep merge strategy (default)
deep_merger = DeepMerger()
config.set_merger(deep_merger)

# Override merge strategy
override_merger = OverrideMerger()
config.set_merger(override_merger)
```

## Error Handling

```python
from py_micro.config import Config, ConfigError
from py_micro.config.exceptions import (
    ConfigNotFoundError,
    ConfigValidationError,
    ConfigParseError
)

try:
    config = Config()
    config.load_from_file('nonexistent.yaml')
except ConfigNotFoundError as e:
    print(f"Configuration file not found: {e}")
except ConfigParseError as e:
    print(f"Failed to parse configuration: {e}")
except ConfigValidationError as e:
    print(f"Configuration validation failed: {e}")
except ConfigError as e:
    print(f"Configuration error: {e}")
```

## Best Practices

### 1. Configuration Hierarchy

Organize your configuration sources in a logical hierarchy:

```python
config = Config()

# 1. Default configuration (lowest priority)
config.add_source(FileSource('config/defaults.yaml'))

# 2. Environment-specific configuration
config.add_source(FileSource(f'config/{env}.yaml'))

# 3. Local overrides
config.add_source(FileSource('config/local.yaml'))

# 4. Environment variables (highest priority)
config.add_source(EnvSource(prefix='APP_'))
```

### 2. Configuration Validation

Always validate your configuration:

```python
from py_micro.config.validator import SchemaValidator

# Define your configuration schema
schema = {
    "type": "object",
    "properties": {
        "database": {
            "type": "object",
            "properties": {
                "host": {"type": "string"},
                "port": {"type": "integer"},
                "name": {"type": "string"}
            },
            "required": ["host", "port", "name"]
        }
    },
    "required": ["database"]
}

config.add_validator(SchemaValidator(schema))
```

### 3. Environment-Specific Configuration

Use environment variables for sensitive or environment-specific settings:

```python
# config/production.yaml
database:
  host: ${DATABASE_HOST}
  port: ${DATABASE_PORT}
  password: ${DATABASE_PASSWORD}

# Environment variables
export DATABASE_HOST=prod-db.example.com
export DATABASE_PORT=5432
export DATABASE_PASSWORD=secret
```

### 4. Configuration Documentation

Document your configuration structure:

```python
# config/schema.yaml
# Configuration schema documentation

app:
  name: str  # Application name
  version: str  # Application version
  debug: bool  # Enable debug mode
  port: int  # Server port (1-65535)

database:
  host: str  # Database hostname
  port: int  # Database port
  name: str  # Database name
  username: str  # Database username
  password: str  # Database password (use environment variable)

logging:
  level: str  # Log level (DEBUG, INFO, WARNING, ERROR)
  format: str  # Log format string
```

### 5. Testing Configuration

Test your configuration setup:

```python
import pytest
from py_micro.config import Config, MemorySource

def test_database_config():
    config = Config()
    config.add_source(MemorySource({
        'database': {
            'host': 'localhost',
            'port': 5432,
            'name': 'testdb'
        }
    }))
    
    assert config.get('database.host') == 'localhost'
    assert config.get('database.port') == 5432
    assert config.get('database.name') == 'testdb'
```

## Examples

See the [examples](../../examples/config_example.py) directory for complete working examples demonstrating various features of the configuration system.

## API Reference

For detailed API documentation, see the docstrings in the source code or generate documentation using your preferred documentation tool.