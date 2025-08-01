"""JWT authentication implementation.

This module provides JWT-based authentication
that corresponds 1:1 with go-micro/auth/jwt/jwt.go.
"""

from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
import uuid
import jwt as pyjwt
import json

from ..auth import Auth, Account, Token, InvalidTokenError
from ..options import GenerateOptions, TokenOptions
from .token.token import TokenProvider, new_token_provider

# Register JWT auth with cmd module
from py_micro.cmd import register_auth
register_auth("jwt", lambda **opts: JWTAuth(**opts))


class JWTAuth(Auth):
    """JWT is a jwt implementation of the Auth interface."""
    
    def __init__(self, **options):
        self._options = options
        self._token_provider: Optional[TokenProvider] = None
        
        # Initialize token provider if options are provided
        if 'private_key' in options or 'public_key' in options:
            self._token_provider = new_token_provider(
                private_key=options.get('private_key'),
                public_key=options.get('public_key')
            )
    
    def init(self, **options) -> None:
        """Init the auth."""
        self._options.update(options)
        
        # Reinitialize token provider if keys are updated
        if 'private_key' in options or 'public_key' in options:
            self._token_provider = new_token_provider(
                private_key=options.get('private_key', self._options.get('private_key')),
                public_key=options.get('public_key', self._options.get('public_key'))
            )
    
    def options(self) -> Dict[str, Any]:
        """Options set for auth."""
        return self._options.copy()
    
    def generate(self, account_id: str, **generate_options) -> Account:
        """Generate a new account."""
        opts = GenerateOptions(**generate_options)
        
        return Account(
            id=account_id,
            type=opts.type or "user",
            issuer=opts.provider or "py-micro",
            secret=opts.secret or "",
            scopes=opts.scopes or [],
            metadata=opts.metadata or {}
        )
    
    def inspect(self, token_str: str) -> Account:
        """Inspect a token."""
        if not self._token_provider:
            raise InvalidTokenError("No token provider configured")
        
        try:
            # Decode the JWT token
            token = self._token_provider.decode(token_str)
            
            # Extract account information from token
            return Account(
                id=token.subject,
                type=token.type,
                issuer=token.issuer,
                secret="",
                scopes=token.scopes,
                metadata=token.metadata
            )
        except Exception as e:
            raise InvalidTokenError(f"Invalid token: {str(e)}")
    
    def token(self, **token_options) -> Token:
        """Token generated using refresh token or credentials."""
        if not self._token_provider:
            raise InvalidTokenError("No token provider configured")
        
        opts = TokenOptions(**token_options)
        
        # Parse credentials if provided
        account_id = "anonymous"
        account_secret = ""
        
        if opts.credentials:
            try:
                creds = json.loads(opts.credentials)
                account_id = creds.get("id", "anonymous")
                account_secret = creds.get("secret", "")
            except (json.JSONDecodeError, AttributeError):
                # Treat credentials as account ID if not JSON
                account_id = opts.credentials
        
        # Generate account
        account = self.generate(account_id, secret=account_secret)
        
        # Create token
        now = datetime.utcnow()
        expiry = now + (opts.expiry or timedelta(hours=24))
        
        # Generate JWT token
        access_token = self._token_provider.generate(
            account=account,
            expiry=expiry
        )
        
        # Generate refresh token (simple UUID for now)
        refresh_token = str(uuid.uuid4())
        
        return Token(
            access_token=access_token,
            refresh_token=refresh_token,
            created=now,
            expiry=expiry
        )
    
    def string(self) -> str:
        """String returns the name of the implementation."""
        return "jwt"


def new_auth(**options) -> Auth:
    """NewAuth returns a new instance of the Auth service."""
    return JWTAuth(**options)