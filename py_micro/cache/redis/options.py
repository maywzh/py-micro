"""Redis cache options and configuration.

This module provides Redis-specific cache configuration options that match
the go-micro Redis cache options structure and patterns.
"""

from typing import Any, Dict, Optional

import redis

from ..options import Options, Option


def with_redis_options(redis_opts: Dict[str, Any]) -> Option:
    """Set Redis client options.
    
    This function matches the go-micro WithRedisOptions function.
    
    Args:
        redis_opts: Redis client configuration options
        
    Returns:
        Option: Option function to set Redis options
    """
    def _option(opts: Options) -> None:
        if not hasattr(opts, 'redis_options'):
            opts.redis_options = {}
        opts.redis_options.update(redis_opts)
    return _option


def new_universal_client(opts: Options) -> Any:
    """Create a new Redis universal client.
    
    This function matches the go-micro newUniversalClient function.
    
    Args:
        opts: Cache options with Redis configuration
        
    Returns:
        Redis client instance
        
    Raises:
        ImportError: If redis package is not installed
        Exception: If Redis configuration is invalid
    """
    if redis is None:
        raise ImportError("redis package is required for Redis cache. Install with: pip install redis")
    
    # Default Redis configuration
    redis_config = {
        'host': 'localhost',
        'port': 6379,
        'db': 0,
        'decode_responses': False,  # We handle decoding manually
        'socket_timeout': 5,
        'socket_connect_timeout': 5,
        'retry_on_timeout': True,
        'health_check_interval': 30,
    }
    
    # Parse addresses if provided
    if opts.address:
        # Use first address for single Redis instance
        address = opts.address[0]
        if '://' in address:
            # Handle redis:// URLs
            redis_config['host'] = address
        else:
            # Handle host:port format
            if ':' in address:
                host, port = address.rsplit(':', 1)
                redis_config['host'] = host
                try:
                    redis_config['port'] = int(port)
                except ValueError:
                    raise Exception(f"Invalid port in address: {address}")
            else:
                redis_config['host'] = address
    
    # Apply Redis-specific options if provided
    if hasattr(opts, 'redis_options'):
        redis_config.update(opts.redis_options)
    
    # Create Redis client
    try:
        # Check if we should use Redis Cluster or Sentinel
        if len(opts.address) > 1 or redis_config.get('cluster_mode', False):
            # Multiple addresses suggest cluster mode
            startup_nodes = []
            for addr in opts.address:
                if ':' in addr:
                    host, port = addr.rsplit(':', 1)
                    startup_nodes.append({'host': host, 'port': int(port)})
                else:
                    startup_nodes.append({'host': addr, 'port': 6379})
            
            # Use Redis Cluster if available
            if hasattr(redis, 'RedisCluster'):
                cluster_config = redis_config.copy()
                cluster_config.pop('host', None)
                cluster_config.pop('port', None)
                return redis.RedisCluster(startup_nodes=startup_nodes, **cluster_config)
            else:
                # Fallback to regular Redis with first node
                if startup_nodes:
                    redis_config['host'] = startup_nodes[0]['host']
                    redis_config['port'] = startup_nodes[0]['port']
        
        # Create regular Redis client
        return redis.Redis(**redis_config)
        
    except Exception as e:
        raise Exception(f"Failed to create Redis client: {e}")


def with_redis_address(*addresses: str) -> Option:
    """Set Redis server addresses.
    
    Args:
        *addresses: Redis server addresses
        
    Returns:
        Option: Option function to set Redis addresses
    """
    def _option(opts: Options) -> None:
        opts.address = list(addresses)
    return _option


def with_redis_password(password: str) -> Option:
    """Set Redis password.
    
    Args:
        password: Redis password
        
    Returns:
        Option: Option function to set Redis password
    """
    def _option(opts: Options) -> None:
        if not hasattr(opts, 'redis_options'):
            opts.redis_options = {}
        opts.redis_options['password'] = password
    return _option


def with_redis_db(db: int) -> Option:
    """Set Redis database number.
    
    Args:
        db: Redis database number
        
    Returns:
        Option: Option function to set Redis database
    """
    def _option(opts: Options) -> None:
        if not hasattr(opts, 'redis_options'):
            opts.redis_options = {}
        opts.redis_options['db'] = db
    return _option


def with_redis_pool_size(size: int) -> Option:
    """Set Redis connection pool size.
    
    Args:
        size: Maximum number of connections in the pool
        
    Returns:
        Option: Option function to set pool size
    """
    def _option(opts: Options) -> None:
        if not hasattr(opts, 'redis_options'):
            opts.redis_options = {}
        opts.redis_options['max_connections'] = size
    return _option


def with_redis_timeout(timeout: int) -> Option:
    """Set Redis connection timeout.
    
    Args:
        timeout: Connection timeout in seconds
        
    Returns:
        Option: Option function to set timeout
    """
    def _option(opts: Options) -> None:
        if not hasattr(opts, 'redis_options'):
            opts.redis_options = {}
        opts.redis_options['socket_timeout'] = timeout
        opts.redis_options['socket_connect_timeout'] = timeout
    return _option