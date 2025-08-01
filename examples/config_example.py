#!/usr/bin/env python3
"""Configuration management example for py-micro.

This example demonstrates how to use the py-micro configuration system
with various sources, formats, and features.
"""

import asyncio
import os
import tempfile
from pathlib import Path

from py_micro.config import (
    Config,
    ConfigOptions,
    load_config,
    create_config_from_env,
    create_config_from_file,
    FileSource,
    EnvSource,
    MemorySource,
    JSONReader,
    YAMLReader,
)


def basic_usage_example():
    """Demonstrate basic configuration usage."""
    print("=== Basic Usage Example ===")
    
    # Create a simple configuration
    config = Config()
    
    # Add some configuration data
    memory_source = MemorySource({
        'app': {
            'name': 'my-app',
            'version': '1.0.0',
            'debug': True
        },
        'database': {
            'host': 'localhost',
            'port': 5432,
            'name': 'mydb'
        }
    })
    
    config.add_source(memory_source)
    
    # Get configuration values
    app_name = config.get('app.name')
    db_host = config.get('database.host')
    db_port = config.get('database.port')
    
    print(f"App name: {app_name}")
    print(f"Database: {db_host}:{db_port}")
    
    # Set new values
    config.set('app.environment', 'development')
    config.set('database.timeout', 30)
    
    # Check if keys exist
    print(f"Has debug setting: {config.has('app.debug')}")
    print(f"Has cache setting: {config.has('cache.enabled')}")
    
    # Get all configuration as dict
    all_config = config.to_dict()
    print(f"All config: {all_config}")
    
    print()


def file_config_example():
    """Demonstrate file-based configuration."""
    print("=== File Configuration Example ===")
    
    # Create temporary config files
    with tempfile.TemporaryDirectory() as temp_dir:
        # JSON config
        json_config = {
            'server': {
                'host': '0.0.0.0',
                'port': 8080,
                'workers': 4
            },
            'logging': {
                'level': 'INFO',
                'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            }
        }
        
        json_file = Path(temp_dir) / 'config.json'
        with open(json_file, 'w') as f:
            import json
            json.dump(json_config, f, indent=2)
        
        # YAML config
        yaml_content = """
features:
  authentication: true
  caching: false
  rate_limiting: true

auth:
  jwt_secret: "your-secret-key"
  token_expiry: 3600

cache:
  redis_url: "redis://localhost:6379"
  default_ttl: 300
"""
        
        yaml_file = Path(temp_dir) / 'features.yaml'
        with open(yaml_file, 'w') as f:
            f.write(yaml_content)
        
        # Load configuration from files
        config = Config()
        
        # Add JSON source
        json_source = FileSource(str(json_file))
        config.add_source(json_source)
        
        # Add YAML source
        yaml_source = FileSource(str(yaml_file))
        config.add_source(yaml_source)
        
        # Access configuration
        server_port = config.get('server.port')
        auth_enabled = config.get('features.authentication')
        jwt_secret = config.get('auth.jwt_secret')
        
        print(f"Server port: {server_port}")
        print(f"Authentication enabled: {auth_enabled}")
        print(f"JWT secret: {jwt_secret}")
        
        # Show merged configuration
        print(f"Merged config: {config.to_dict()}")
    
    print()


def env_config_example():
    """Demonstrate environment variable configuration."""
    print("=== Environment Configuration Example ===")
    
    # Set some environment variables
    os.environ['MYAPP_DATABASE_HOST'] = 'prod-db.example.com'
    os.environ['MYAPP_DATABASE_PORT'] = '5432'
    os.environ['MYAPP_DATABASE_NAME'] = 'production'
    os.environ['MYAPP_DEBUG'] = 'false'
    os.environ['MYAPP_WORKERS'] = '8'
    
    try:
        # Create config with environment source
        config = create_config_from_env(prefix='MYAPP_')
        
        # Access environment-based configuration
        db_host = config.get('database.host')
        db_port = config.get('database.port')
        debug_mode = config.get('debug')
        workers = config.get('workers')
        
        print(f"Database host: {db_host}")
        print(f"Database port: {db_port}")
        print(f"Debug mode: {debug_mode}")
        print(f"Workers: {workers}")
        
        print(f"All env config: {config.to_dict()}")
        
    finally:
        # Clean up environment variables
        for key in ['MYAPP_DATABASE_HOST', 'MYAPP_DATABASE_PORT', 
                   'MYAPP_DATABASE_NAME', 'MYAPP_DEBUG', 'MYAPP_WORKERS']:
            os.environ.pop(key, None)
    
    print()


def hierarchical_config_example():
    """Demonstrate hierarchical configuration with multiple sources."""
    print("=== Hierarchical Configuration Example ===")
    
    config = Config()
    
    # Base configuration (lowest priority)
    base_config = MemorySource({
        'app': {
            'name': 'my-app',
            'version': '1.0.0',
            'debug': False,
            'port': 3000
        },
        'database': {
            'host': 'localhost',
            'port': 5432,
            'timeout': 30
        }
    })
    
    # Environment-specific configuration (medium priority)
    env_config = MemorySource({
        'app': {
            'debug': True,
            'port': 3001
        },
        'database': {
            'host': 'dev-db.example.com'
        }
    })
    
    # User-specific configuration (highest priority)
    user_config = MemorySource({
        'app': {
            'port': 8080
        },
        'database': {
            'timeout': 60
        }
    })
    
    # Add sources in priority order (last added has highest priority)
    config.add_source(base_config)
    config.add_source(env_config)
    config.add_source(user_config)
    
    # Show how values are merged
    print(f"App name: {config.get('app.name')}")
    print(f"App version: {config.get('app.version')}")
    print(f"App debug: {config.get('app.debug')}")
    print(f"App port: {config.get('app.port')}")
    print(f"DB host: {config.get('database.host')}")
    print(f"DB port: {config.get('database.port')}")
    print(f"DB timeout: {config.get('database.timeout')}")
    
    print(f"Final merged config: {config.to_dict()}")
    
    print()


async def watch_config_example():
    """Demonstrate configuration watching and hot-reloading."""
    print("=== Configuration Watching Example ===")
    
    config = Config()
    
    # Add a memory source for demonstration
    memory_source = MemorySource({
        'feature_flags': {
            'new_ui': False,
            'beta_features': False
        }
    })
    
    config.add_source(memory_source)
    
    # Set up change listener
    def on_config_change(key: str, old_value, new_value):
        print(f"Configuration changed: {key} = {old_value} -> {new_value}")
    
    config.on_change(on_config_change)
    
    # Start watching
    config.start_watching()
    
    print(f"Initial feature flags: {config.get('feature_flags')}")
    
    # Simulate configuration changes
    print("\nSimulating configuration changes...")
    
    # Update the source data (this would trigger change events in real scenarios)
    config.set('feature_flags.new_ui', True)
    await asyncio.sleep(0.1)
    
    config.set('feature_flags.beta_features', True)
    await asyncio.sleep(0.1)
    
    config.set('feature_flags.new_ui', False)
    await asyncio.sleep(0.1)
    
    print(f"\nFinal feature flags: {config.get('feature_flags')}")
    
    # Stop watching
    config.stop_watching()
    
    print()


def convenience_functions_example():
    """Demonstrate convenience functions."""
    print("=== Convenience Functions Example ===")
    
    # Create temporary config file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        config_data = {
            'api': {
                'base_url': 'https://api.example.com',
                'timeout': 30,
                'retries': 3
            }
        }
        import json
        json.dump(config_data, f, indent=2)
        config_file = f.name
    
    try:
        # Load config using convenience function
        config = load_config(config_file)
        
        print(f"API base URL: {config.get('api.base_url')}")
        print(f"API timeout: {config.get('api.timeout')}")
        print(f"API retries: {config.get('api.retries')}")
        
        # Create config from environment
        os.environ['TEST_API_KEY'] = 'secret-key'
        os.environ['TEST_DEBUG'] = 'true'
        
        try:
            env_config = create_config_from_env(prefix='TEST_')
            print(f"API key from env: {env_config.get('api_key')}")
            print(f"Debug from env: {env_config.get('debug')}")
        finally:
            os.environ.pop('TEST_API_KEY', None)
            os.environ.pop('TEST_DEBUG', None)
        
    finally:
        # Clean up
        os.unlink(config_file)
    
    print()


async def main():
    """Run all examples."""
    print("py-micro Configuration Management Examples")
    print("=========================================\n")
    
    # Run synchronous examples
    basic_usage_example()
    file_config_example()
    env_config_example()
    hierarchical_config_example()
    convenience_functions_example()
    
    # Run asynchronous examples
    await watch_config_example()
    
    print("All examples completed!")


if __name__ == '__main__':
    asyncio.run(main())