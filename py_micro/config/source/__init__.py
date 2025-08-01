"""Configuration sources for py-micro config."""

from .source import Source, ChangeSet
from .memory import MemorySource
from .file import FileSource
from .env import EnvSource
from .cli import CLISource

# Try to import optional sources
from .etcd import EtcdSource
from .consul import ConsulSource
from .vault import VaultSource


# Default sources registry
_sources = {
    'memory': MemorySource,
    'file': FileSource,
    'env': EnvSource,
    'cli': CLISource,
}

# Register optional sources
_sources['etcd'] = EtcdSource
_sources['consul'] = ConsulSource
_sources['vault'] = VaultSource


def get_source(source_type: str) -> type:
    """Get source class by type."""
    source_class = _sources.get(source_type.lower())
    if source_class is None:
        raise ValueError(f"Unsupported source type: {source_type}")
    return source_class


def register_source(source_type: str, source_class: type) -> None:
    """Register a new source class."""
    _sources[source_type.lower()] = source_class


def list_sources() -> list[str]:
    """List all available source types."""
    return list(_sources.keys())


def create_source(source_type: str, **kwargs) -> Source:
    """Create a new source instance."""
    source_class = get_source(source_type)
    return source_class(**kwargs)


__all__ = [
    'Source',
    'ChangeSet',
    'MemorySource',
    'FileSource',
    'EnvSource',
    'CLISource',
    'EtcdSource',
    'ConsulSource',
    'VaultSource',
    'get_source',
    'register_source',
    'list_sources',
    'create_source',
]