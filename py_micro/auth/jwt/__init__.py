"""JWT authentication module.

This module provides JWT-based authentication implementation
that corresponds to go-micro/auth/jwt/.
"""

from .jwt import JWTAuth, new_auth
from .rules import JWTRules, new_rules
from .token.token import JWTToken, new_token_provider

__all__ = ['JWTAuth', 'new_auth', 'JWTRules', 'new_rules', 'JWTToken', 'new_token_provider']