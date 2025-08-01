"""Encoder implementations for py-micro config."""

from .encoder import Encoder
from .json import JSONEncoder
from .yaml import YAMLEncoder
from .toml import TOMLEncoder


# Default encoders registry
_encoders = {
    'json': JSONEncoder(),
    'yaml': YAMLEncoder(),
    'yml': YAMLEncoder(),
    'toml': TOMLEncoder(),
}


def get_encoder(format_type: str) -> Encoder:
    """Get encoder by format type."""
    encoder = _encoders.get(format_type.lower())
    if encoder is None:
        raise ValueError(f"Unsupported encoder format: {format_type}")
    return encoder


def register_encoder(format_type: str, encoder: Encoder) -> None:
    """Register a new encoder."""
    _encoders[format_type.lower()] = encoder


def list_encoders() -> list[str]:
    """List all available encoder formats."""
    return list(_encoders.keys())


def create_encoder(format_type: str, **kwargs) -> Encoder:
    """Create a new encoder instance with custom options."""
    format_type = format_type.lower()
    
    if format_type in ('json',):
        return JSONEncoder(**kwargs)
    elif format_type in ('yaml', 'yml'):
        return YAMLEncoder(**kwargs)
    elif format_type in ('toml',):
        return TOMLEncoder(**kwargs)
    else:
        raise ValueError(f"Unsupported encoder format: {format_type}")


__all__ = [
    'Encoder',
    'JSONEncoder',
    'YAMLEncoder', 
    'TOMLEncoder',
    'get_encoder',
    'register_encoder',
    'list_encoders',
    'create_encoder',
]