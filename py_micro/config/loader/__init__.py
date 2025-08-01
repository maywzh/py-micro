"""Configuration loaders for py-micro config.

This module provides various loaders for configuration data:
- Loader: Abstract base interface for all loaders
- MemoryLoader: In-memory configuration loader
- FileLoader: File-based configuration loader
- HTTPLoader: HTTP/HTTPS configuration loader
- DatabaseLoader: Database configuration loader (optional)
- VaultLoader: HashiCorp Vault configuration loader (optional)
- EtcdLoader: etcd configuration loader (optional)
- ConsulLoader: Consul configuration loader (optional)
"""

from typing import Dict, List, Optional, Type, Any
from .loader import Loader, LoadResult
from .memory import MemoryLoader
from .file import FileLoader
from .http import HTTPLoader

# Optional loaders
from .database import DatabaseLoader
from .vault import VaultLoader
from .etcd import EtcdLoader
from .consul import ConsulLoader


# Global loader registry
_LOADERS: Dict[str, Type[Loader]] = {
    'memory': MemoryLoader,
    'file': FileLoader,
    'http': HTTPLoader,
    'https': HTTPLoader,
}

# Register optional loaders if available
if DatabaseLoader is not None:
    _LOADERS['database'] = DatabaseLoader
    _LOADERS['db'] = DatabaseLoader
    _LOADERS['sql'] = DatabaseLoader

_LOADERS['vault'] = VaultLoader
_LOADERS['hashicorp-vault'] = VaultLoader

_LOADERS['etcd'] = EtcdLoader
_LOADERS['etcd3'] = EtcdLoader

_LOADERS['consul'] = ConsulLoader
_LOADERS['hashicorp-consul'] = ConsulLoader


def get_loader(name: str) -> Optional[Type[Loader]]:
    """Get a loader class by name.
    
    Args:
        name: Name of the loader
        
    Returns:
        Loader class or None if not found
    """
    return _LOADERS.get(name.lower())


def register_loader(name: str, loader_class: Type[Loader]) -> None:
    """Register a new loader.
    
    Args:
        name: Name to register the loader under
        loader_class: Loader class to register
    """
    if not issubclass(loader_class, Loader):
        raise TypeError(f"Loader class must inherit from Loader, got {loader_class}")
    
    _LOADERS[name.lower()] = loader_class


def list_loaders() -> List[str]:
    """List all registered loader names.
    
    Returns:
        List of loader names
    """
    return list(_LOADERS.keys())


def create_loader(name: str, **kwargs) -> Loader:
    """Create a loader instance by name.
    
    Args:
        name: Name of the loader
        **kwargs: Arguments to pass to the loader constructor
        
    Returns:
        Loader instance
        
    Raises:
        ValueError: If loader is not found
    """
    loader_class = get_loader(name)
    if loader_class is None:
        available = ', '.join(list_loaders())
        raise ValueError(f"Unknown loader '{name}'. Available loaders: {available}")
    
    return loader_class(**kwargs)


def is_loader_available(name: str) -> bool:
    """Check if a loader is available.
    
    Args:
        name: Name of the loader
        
    Returns:
        True if loader is available, False otherwise
    """
    return name.lower() in _LOADERS


def get_loader_info(name: str) -> Optional[Dict[str, Any]]:
    """Get information about a loader.
    
    Args:
        name: Name of the loader
        
    Returns:
        Dictionary with loader information or None if not found
    """
    loader_class = get_loader(name)
    if loader_class is None:
        return None
    
    return {
        'name': name,
        'class': loader_class.__name__,
        'module': loader_class.__module__,
        'doc': loader_class.__doc__,
        'available': True
    }


def get_all_loader_info() -> Dict[str, Dict[str, Any]]:
    """Get information about all registered loaders.
    
    Returns:
        Dictionary mapping loader names to their information
    """
    return {
        name: get_loader_info(name)
        for name in list_loaders()
    }


# Export public API
__all__ = [
    # Core classes
    'Loader',
    'LoadResult',
    
    # Built-in loaders
    'MemoryLoader',
    'FileLoader', 
    'HTTPLoader',
    
    # Optional loaders (may be None)
    'DatabaseLoader',
    'VaultLoader',
    'EtcdLoader',
    'ConsulLoader',
    
    # Management functions
    'get_loader',
    'register_loader',
    'list_loaders',
    'create_loader',
    'is_loader_available',
    'get_loader_info',
    'get_all_loader_info',
]