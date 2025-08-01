"""JWT token options and configuration.

This module provides token options and configuration
that corresponds 1:1 with go-micro/auth/jwt/token/options.go.
"""

from typing import Optional, Callable, TYPE_CHECKING
from datetime import timedelta
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from py_micro.store import Store

from py_micro.store import Store, get_default_store


@dataclass
class Options:
    """Token provider options - corresponds to go-micro token Options struct."""
    store: Optional['Store'] = None
    public_key: str = ""
    private_key: str = ""
    
    def __post_init__(self):
        if self.store is None:
            self.store = get_default_store()


# Option type for configuring token provider
Option = Callable[['Options'], None]


def new_options(*opts: Option) -> Options:
    """Create new Options with default values and apply option functions."""
    options = Options()
    for opt in opts:
        opt(options)
    return options


# Token provider option functions
def with_store(s: 'Store') -> Option:
    """WithStore sets the token providers store."""
    def apply(opts: Options) -> None:
        opts.store = s
    return apply


def with_public_key(key: str) -> Option:
    """WithPublicKey sets the JWT public key."""
    def apply(opts: Options) -> None:
        opts.public_key = key
    return apply


def with_private_key(key: str) -> Option:
    """WithPrivateKey sets the JWT private key."""
    def apply(opts: Options) -> None:
        opts.private_key = key
    return apply


@dataclass
class GenerateOptions:
    """Options for generating a token."""
    expiry: Optional[timedelta] = None


# Generate option type and functions
GenerateOption = Callable[[GenerateOptions], None]


def new_generate_options(*opts: GenerateOption) -> GenerateOptions:
    """Create new GenerateOptions with default values and apply option functions."""
    options = GenerateOptions()
    for opt in opts:
        opt(options)
    return options


def with_expiry(d: timedelta) -> GenerateOption:
    """WithExpiry sets the expiry duration for the token."""
    def apply(opts: GenerateOptions) -> None:
        opts.expiry = d
    return apply


# Legacy compatibility - keep old TokenOptions for backward compatibility
@dataclass
class TokenOptions:
    """Legacy token options for backward compatibility."""
    private_key: Optional[str] = None
    public_key: Optional[str] = None
    
    def __init__(self, **kwargs):
        self.private_key = kwargs.get('private_key')
        self.public_key = kwargs.get('public_key')


# Legacy functions for backward compatibility
def with_keys(private_key: str, public_key: str) -> 'TokenOptions':
    """WithKeys sets both private and public keys (legacy)."""
    return TokenOptions(private_key=private_key, public_key=public_key)