"""Configuration readers for py-micro config."""

from .reader import Reader, BaseReader
from .json import JSONReader
from .yaml import YAMLReader
from .toml import TOMLReader

# Optional readers
from .ini import INIReader
from .xml import XMLReader

# Reader registry
_readers = {
    'json': JSONReader,
    'yaml': YAMLReader,
    'yml': YAMLReader,
    'toml': TOMLReader,
}

# Add optional readers
_readers.update({
    'ini': INIReader,
    'cfg': INIReader,
    'conf': INIReader,
})
_readers['xml'] = XMLReader


def get_reader(format: str) -> Reader:
    """Get reader for the specified format."""
    format = format.lower()
    if format not in _readers:
        raise ValueError(f"Unsupported format: {format}")
    return _readers[format]()


def register_reader(format: str, reader_class: type) -> None:
    """Register a new reader for the specified format."""
    _readers[format.lower()] = reader_class


def list_readers() -> list:
    """List all available reader formats."""
    return list(_readers.keys())


def create_reader(format: str, **kwargs) -> Reader:
    """Create a reader instance for the specified format."""
    format = format.lower()
    if format not in _readers:
        raise ValueError(f"Unsupported format: {format}")
    return _readers[format](**kwargs)


__all__ = [
    'Reader',
    'BaseReader',
    'JSONReader',
    'YAMLReader',
    'TOMLReader',
    'INIReader',
    'XMLReader',
    'get_reader',
    'register_reader',
    'list_readers',
    'create_reader',
]