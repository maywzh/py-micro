"""JWT token module.

This module provides JWT token generation and validation
that corresponds to go-micro/auth/jwt/token/.
"""

from .token import TokenProvider, JWTToken, new_token_provider
from .jwt import JWT
from .options import TokenOptions

__all__ = ['TokenProvider', 'JWTToken', 'new_token_provider', 'JWT', 'TokenOptions']