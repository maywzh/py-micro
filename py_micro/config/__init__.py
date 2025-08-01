"""Configuration management package for py-micro.

This package provides a comprehensive configuration management system with support for:
- Multiple configuration sources (files, environment variables, command line, HTTP, etc.)
- Various data formats (JSON, YAML, TOML, etc.)
- Configuration watching and hot-reloading
- Data validation and transformation
- Hierarchical configuration merging
- Secrets management
- Caching and performance optimization

Basic usage:
    from py_micro.config import Config, load_config
    
    # Load configuration from file
    config = load_config('config.yaml')
    
    # Get configuration values
    value = config.get('database.host', 'localhost')
    
    # Watch for changes
    config.on_change(lambda key, old, new: print(f'{key} changed'))
    config.start_watching()
"""

from typing import Optional

from .config import (
    Config,
    ChangeSet,
    load_config,
    load_config_file,
)

from .options import (
    ConfigOptions,
)

# Options functions
from .options import (
    # Python-style option functions
    with_sources,
    with_reader,
    with_loader,
    with_encoder,
    with_secrets,
    with_poll_interval,
    with_watch,
    with_auto_reload,
    with_fail_fast,
    with_validation,
    with_strict_mode,
    with_cache,
    with_encryption,
    with_logging,
    with_context,
    
    # Go-style option functions
    WithSources,
    WithReader,
    WithLoader,
    WithEncoder,
    WithSecrets,
    WithPollInterval,
    WithWatch,
    WithAutoReload,
    WithFailFast,
    WithValidation,
    WithStrictMode,
    WithCache,
    WithEncryption,
    WithLogging,
    WithContext,
)

# Core interfaces
# Note: These interfaces are not yet implemented in config.py
# from .config import (
#     Watcher,
#     Reader as ConfigReader,
#     Source as ConfigSource,
#     Loader as ConfigLoader,
#     Encoder as ConfigEncoder,
#     Secrets as ConfigSecrets,
# )

# Source implementations
from .source import (
    Source,
    ChangeSet,
    FileSource,
    EnvSource,
    CLISource,
    MemorySource,
    EtcdSource,
    ConsulSource,
    VaultSource,
    get_source,
    register_source,
    list_sources,
    create_source,
)

# Reader implementations
from .reader import (
    Reader,
    JSONReader,
    YAMLReader,
    TOMLReader,
    get_reader,
    register_reader,
    list_readers,
    create_reader,
)

# Loader implementations
from .loader import (
    Loader,
    MemoryLoader,
    FileLoader,
    HTTPLoader,
    get_loader,
    register_loader,
    list_loaders,
    create_loader,
    is_loader_available,
    get_loader_info,
    get_all_loader_info,
)

# Encoder implementations
from .encoder import (
    Encoder,
    JSONEncoder,
    YAMLEncoder,
    TOMLEncoder,
    get_encoder,
    register_encoder,
    list_encoders,
    create_encoder,
)

# Merger implementations
from .merger import (
    Merger,
    DefaultMerger,
    DeepMerger,
    OverrideMerger,
    get_merger,
    register_merger,
    list_mergers,
    create_merger,
)

# Validator implementations
from .validator import (
    Validator,
    SchemaValidator,
    TypeValidator,
    RangeValidator,
    get_validator,
    register_validator,
    list_validators,
    create_validator,
)

# Transformer implementations
from .transformer import (
    Transformer,
    TypeTransformer,
    KeyTransformer,
    ValueTransformer,
    get_transformer,
    register_transformer,
    list_transformers,
    create_transformer,
)

# Secrets implementations
from .secrets import (
    Secrets,
    VaultSecrets,
    AWSSecrets,
    AzureSecrets,
    get_secrets,
    register_secrets,
    list_secrets,
    create_secrets,
)


# Utility functions
def get_default_config(**kwargs) -> Config:
    """Create a default configuration instance with common settings.
    
    Args:
        **kwargs: Additional options to pass to Config constructor
        
    Returns:
        Config: A configured Config instance
    """
    options = ConfigOptions(
        auto_reload=True,
        cache_enabled=True,
        validate_on_load=True,
        **kwargs
    )
    return Config(options=options)

def create_config_from_env(prefix: str = 'APP_', **kwargs) -> Config:
    """Create a configuration instance that loads from environment variables.
    
    Args:
        prefix: Environment variable prefix to filter by
        **kwargs: Additional options to pass to Config constructor
        
    Returns:
        Config: A configured Config instance
    """
    config = get_default_config(**kwargs)
    env_source = EnvSource(prefix=prefix)
    config.add_source(env_source)
    return config

def create_config_from_file(file_path: str, **kwargs) -> Config:
    """Create a configuration instance that loads from a file.
    
    Args:
        file_path: Path to the configuration file
        **kwargs: Additional options to pass to Config constructor
        
    Returns:
        Config: A configured Config instance
    """
    config = get_default_config(**kwargs)
    file_source = FileSource(file_path)
    config.add_source(file_source)
    return config

# Default config instance
_default_config: Optional[Config] = None

def get_config() -> Optional[Config]:
    """Get the default config instance."""
    return _default_config

def set_config(config: Config) -> None:
    """Set the default config instance."""
    global _default_config
    _default_config = config


# Go-style convenience functions
def NewConfig(*options) -> Config:
    """Create a new Config instance (Go-style naming).
    
    Args:
        *options: Configuration option functions
        
    Returns:
        Config: A new Config instance
    """
    config_options = ConfigOptions()
    for option in options:
        config_options = option(config_options)
    return Config(options=config_options)


def New(config_type: str = "default", *options) -> Config:
    """Create a new Config instance.
    
    Args:
        config_type: Type of config (currently only "default" supported)
        *options: Configuration option functions passed to NewConfig
        
    Returns:
        Config: A new Config instance
    """
    # For now, ignore config_type and just pass options to NewConfig
    return NewConfig(*options)


def LoadConfig(*sources) -> Config:
    """Load configuration from sources (Go-style naming).
    
    Args:
        *sources: Configuration sources
        
    Returns:
        Config: A loaded Config instance
    """
    config = NewConfig(WithSources(*sources))
    config.Load()
    return config


def GetDefaultConfig(**kwargs) -> Config:
    """Create a default configuration instance (Go-style naming).
    
    Args:
        **kwargs: Additional options to pass to Config constructor
        
    Returns:
        Config: A configured Config instance
    """
    return get_default_config(**kwargs)


def CreateConfigFromEnv(prefix: str = 'APP_', **kwargs) -> Config:
    """Create a configuration instance from environment variables (Go-style naming).
    
    Args:
        prefix: Environment variable prefix to filter by
        **kwargs: Additional options to pass to Config constructor
        
    Returns:
        Config: A configured Config instance
    """
    return create_config_from_env(prefix, **kwargs)


def CreateConfigFromFile(file_path: str, **kwargs) -> Config:
    """Create a configuration instance from a file (Go-style naming).
    
    Args:
        file_path: Path to the configuration file
        **kwargs: Additional options to pass to Config constructor
        
    Returns:
        Config: A configured Config instance
    """
    return create_config_from_file(file_path, **kwargs)

# Version information
__version__ = '0.1.0'
__author__ = 'py-micro team'
__email__ = 'team@py-micro.dev'

# Package metadata
__all__ = [
    # Main classes
    'Config',
    'ConfigOptions',
    'ConfigValue',
    'ChangeSet',
    
    # Core interfaces
    'Watcher',
    'ConfigReader',
    'ConfigSource',
    'ConfigLoader',
    'ConfigEncoder',
    'ConfigSecrets',
    
    # Option functions (Python-style)
    'with_sources',
    'with_reader',
    'with_loader',
    'with_encoder',
    'with_secrets',
    'with_poll_interval',
    'with_watch',
    'with_auto_reload',
    'with_fail_fast',
    'with_validation',
    'with_strict_mode',
    'with_cache',
    'with_encryption',
    'with_logging',
    'with_context',
    
    # Option functions (Go-style)
    'WithSources',
    'WithReader',
    'WithLoader',
    'WithEncoder',
    'WithSecrets',
    'WithPollInterval',
    'WithWatch',
    'WithAutoReload',
    'WithFailFast',
    'WithValidation',
    'WithStrictMode',
    'WithCache',
    'WithEncryption',
    'WithLogging',
    'WithContext',
    
    # Source implementations
    'Source',
    'FileSource',
    'EnvSource',
    'CLISource',
    'MemorySource',
    'HTTPSource',
    'SystemEnvSource',
    'AppEnvSource',
    'FlagSource',
    'ArgumentSource',
    
    # Reader implementations
    'Reader',
    'JSONReader',
    'YAMLReader',
    'TOMLReader',
    'get_reader',
    'register_reader',
    'list_readers',
    'create_reader',
    
    # Loader implementations
    'Loader',
    'MemoryLoader',
    'FileLoader',
    'HTTPLoader',
    'get_loader',
    'register_loader',
    'list_loaders',
    'create_loader',
    'is_loader_available',
    'get_loader_info',
    'get_all_loader_info',
    
    # Utility functions (Python-style)
    'load_config',
    'load_config_file',
    'get_default_config',
    'create_config_from_env',
    'create_config_from_file',
    'get_config',
    'set_config',
    
    # Utility functions (Go-style)
    'New',
    'NewConfig',
    'LoadConfig',
    'GetDefaultConfig',
    'CreateConfigFromEnv',
    'CreateConfigFromFile',
    
    # Version info
    '__version__',
    '__author__',
    '__email__',
]
