"""Auth module options and configuration.

This module provides configuration options and builders
that correspond 1:1 with go-micro/auth/options.go.
"""

from typing import List, Dict, Optional, Any, Callable, TYPE_CHECKING
from datetime import timedelta
from dataclasses import dataclass, field


@dataclass
class GenerateOptions:
    """Options for generating an account."""
    secret: Optional[str] = None
    type: Optional[str] = None
    metadata: Optional[Dict[str, str]] = None
    provider: Optional[str] = None
    scopes: Optional[List[str]] = None


@dataclass
class TokenOptions:
    """Options for generating a token."""
    expiry: Optional[timedelta] = None
    credentials: Optional[str] = None
    refresh_token: Optional[str] = None


@dataclass
class VerifyOptions:
    """Options for verifying access."""
    context: Optional[Dict[str, Any]] = None


@dataclass
class ListOptions:
    """Options for listing rules."""
    context: Optional[Dict[str, Any]] = None


# Generate option type and functions
GenerateOption = Callable[[GenerateOptions], None]


def new_generate_options(*opts: GenerateOption) -> GenerateOptions:
    """Create new GenerateOptions with default values and apply option functions."""
    options = GenerateOptions()
    for opt in opts:
        opt(options)
    return options


def with_secret(secret: str) -> GenerateOption:
    """WithSecret sets the secret to use for generating an account."""
    def apply(opts: GenerateOptions) -> None:
        opts.secret = secret
    return apply


def with_type(account_type: str) -> GenerateOption:
    """WithType sets the type of the account to generate."""
    def apply(opts: GenerateOptions) -> None:
        opts.type = account_type
    return apply


def with_metadata(metadata: Dict[str, str]) -> GenerateOption:
    """WithMetadata sets the metadata for the account."""
    def apply(opts: GenerateOptions) -> None:
        opts.metadata = metadata
    return apply


def with_provider(provider: str) -> GenerateOption:
    """WithProvider sets the provider of the account."""
    def apply(opts: GenerateOptions) -> None:
        opts.provider = provider
    return apply


def with_scopes(scopes: List[str]) -> GenerateOption:
    """WithScopes sets the scopes of the account."""
    def apply(opts: GenerateOptions) -> None:
        opts.scopes = scopes
    return apply


# Token option type and functions
TokenOption = Callable[[TokenOptions], None]


def new_token_options(*opts: TokenOption) -> TokenOptions:
    """Create new TokenOptions with default values and apply option functions."""
    options = TokenOptions()
    for opt in opts:
        opt(options)
    return options


def with_expiry(expiry: timedelta) -> TokenOption:
    """WithExpiry sets the expiry of the token."""
    def apply(opts: TokenOptions) -> None:
        opts.expiry = expiry
    return apply


def with_credentials(credentials: str) -> TokenOption:
    """WithCredentials sets the credentials to use for generating a token."""
    def apply(opts: TokenOptions) -> None:
        opts.credentials = credentials
    return apply


def with_token(refresh_token: str) -> TokenOption:
    """WithToken sets the refresh token to use for generating a token."""
    def apply(opts: TokenOptions) -> None:
        opts.refresh_token = refresh_token
    return apply


# Verify option type and functions
VerifyOption = Callable[[VerifyOptions], None]


def verify_context(context: Dict[str, Any]) -> VerifyOption:
    """VerifyContext sets the context for verification."""
    def apply(opts: VerifyOptions) -> None:
        opts.context = context
    return apply


# List option type and functions
ListOption = Callable[[ListOptions], None]


def rules_context(context: Dict[str, Any]) -> ListOption:
    """RulesContext sets the context for listing rules."""
    def apply(opts: ListOptions) -> None:
        opts.context = context
    return apply


# Helper functions to apply options
def apply_generate_options(options: GenerateOptions, *option_funcs) -> GenerateOptions:
    """Apply generate option functions to options."""
    for func in option_funcs:
        func(options)
    return options


def apply_token_options(options: TokenOptions, *option_funcs) -> TokenOptions:
    """Apply token option functions to options."""
    for func in option_funcs:
        func(options)
    return options


def apply_verify_options(options: VerifyOptions, *option_funcs) -> VerifyOptions:
    """Apply verify option functions to options."""
    for func in option_funcs:
        func(options)
    return options


def apply_list_options(options: ListOptions, *option_funcs) -> ListOptions:
    """Apply list option functions to options."""
    for func in option_funcs:
        func(options)
    return options