"""Auth module for py-micro.

This module provides authentication and authorization functionality
that corresponds 1:1 with go-micro/auth module.
"""

# Import core interfaces and data models
from .auth import (
    Auth, Rules, Account, Token, Resource, Rule, Access,
    AuthError, InvalidTokenError, ForbiddenError,
    BEARER_SCHEME, SCOPE_PUBLIC, SCOPE_ACCOUNT,
    account_from_context, context_with_account
)

# Import implementations
from .noop import NoOpAuth, NoOpRules, new_auth as new_noop_auth, new_rules as new_noop_rules
from .jwt import JWTAuth, JWTRules, JWTToken, new_token_provider
from .jwt.jwt import new_auth as new_jwt_auth
from .jwt.rules import new_rules as new_jwt_rules

# Import options
from .options import (
    GenerateOptions, TokenOptions, VerifyOptions, ListOptions,
    with_secret, with_type, with_metadata, with_provider, with_scopes,
    with_expiry, with_credentials, with_token,
    verify_context, rules_context
)

# Import rules verification
from .rules import verify as verify_rules

from typing import Optional, Dict, Any


# Global instances
_default_auth: Optional[Auth] = None
_default_rules: Optional[Rules] = None


def New(**options) -> Auth:
    """New returns a new auth interface."""
    auth_type = options.get('type', 'noop')
    
    if auth_type == 'jwt':
        return new_jwt_auth(**options)
    elif auth_type == 'noop':
        return new_noop_auth(**options)
    else:
        # Default to noop
        return new_noop_auth(**options)


def NewRules(**options) -> Rules:
    """NewRules returns a new rules interface."""
    rules_type = options.get('type', 'noop')
    
    if rules_type == 'jwt':
        return new_jwt_rules()
    elif rules_type == 'noop':
        return new_noop_rules()
    else:
        # Default to noop
        return new_noop_rules()


def init_auth(auth: Auth) -> None:
    """Initialize the default auth."""
    global _default_auth
    _default_auth = auth


def get_auth() -> Auth:
    """Get the default auth."""
    global _default_auth
    if _default_auth is None:
        _default_auth = New()
    return _default_auth


def init_rules(rules: Rules) -> None:
    """Initialize the default rules."""
    global _default_rules
    _default_rules = rules


def get_rules() -> Rules:
    """Get the default rules."""
    global _default_rules
    if _default_rules is None:
        _default_rules = NewRules()
    return _default_rules


# Backward compatibility - keep MemoryRules as alias
MemoryRules = NoOpRules


__all__ = [
    # Core interfaces and data models
    'Auth', 'Rules', 'Account', 'Token', 'Resource', 'Rule', 'Access',
    'AuthError', 'InvalidTokenError', 'ForbiddenError',
    'BEARER_SCHEME', 'SCOPE_PUBLIC', 'SCOPE_ACCOUNT',
    
    # Implementations
    'NoOpAuth', 'NoOpRules', 'JWTAuth', 'JWTRules', 'JWTToken',
    'MemoryRules',  # Backward compatibility
    
    # Factory functions
    'New', 'NewRules', 'new_token_provider',
    
    # Global management
    'init_auth', 'get_auth', 'init_rules', 'get_rules',
    
    # Context functions
    'account_from_context', 'context_with_account',
    
    # Options
    'GenerateOptions', 'TokenOptions', 'VerifyOptions', 'ListOptions',
    'with_secret', 'with_type', 'with_metadata', 'with_provider', 'with_scopes',
    'with_expiry', 'with_credentials', 'with_token',
    'verify_context', 'rules_context',
    
    # Rules verification
    'verify_rules'
]
