"""JWT token generation and validation.

This module provides JWT token implementation
that corresponds 1:1 with go-micro/auth/jwt/token/jwt.go.
"""

from typing import Dict, Any, Optional, Union, cast
from typing import Type
from datetime import datetime, timezone
import jwt as pyjwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from .token import TokenProvider, JWTToken
from .options import TokenOptions
from ...auth import Account, InvalidTokenError


class JWT(TokenProvider):
    """JWT is a jwt implementation of the TokenProvider interface."""
    
    def __init__(self, **options):
        self._options = TokenOptions(**options)
        self._private_key = None
        self._public_key = None
        
        # Load keys if provided
        if self._options.private_key:
            self._load_private_key(self._options.private_key)
        if self._options.public_key:
            self._load_public_key(self._options.public_key)
            
        # Generate keys if none provided
        if not self._private_key and not self._public_key:
            self._generate_keys()
    
    def _load_private_key(self, key_data: Union[str, bytes]) -> None:
        """Load private key from string or bytes."""
        try:
            # Always ensure key_data is bytes
            key_bytes = key_data.encode('utf-8') if isinstance(key_data, str) else key_data
            self._private_key = serialization.load_pem_private_key(
                key_bytes, password=None
            )
        except Exception as e:
            raise InvalidTokenError(f"Failed to load private key: {str(e)}")
    
    def _load_public_key(self, key_data: Union[str, bytes]) -> None:
        """Load public key from string or bytes."""
        try:
            # Always ensure key_data is bytes
            key_bytes = key_data.encode('utf-8') if isinstance(key_data, str) else key_data
            self._public_key = serialization.load_pem_public_key(key_bytes)
        except Exception as e:
            raise InvalidTokenError(f"Failed to load public key: {str(e)}")
    
    def _generate_keys(self) -> None:
        """Generate RSA key pair."""
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )
        self._private_key = private_key
        self._public_key = private_key.public_key()
    
    def generate(self, account: Account, expiry: datetime, **options) -> str:
        """Generate a token for an account."""
        if not self._private_key:
            raise InvalidTokenError("No private key available for token generation")
        
        # Create JWT token
        now = datetime.now(timezone.utc)
        token = JWTToken(
            subject=account.id,
            type=account.type,
            issuer=account.issuer,
            scopes=account.scopes,
            metadata=account.metadata,
            expiry=expiry,
            issued_at=now,
            not_before=now
        )
        
        # Convert to JWT claims
        claims = token.to_dict()
        
        # Sign the token
        try:
            # Cast private key to compatible type for PyJWT
            jwt_token = pyjwt.encode(
                claims,
                cast(Union[bytes, str], self._private_key),
                algorithm='RS256'
            )
            # PyJWT >= 2.0.0 returns a string, < 2.0.0 returns bytes
            if isinstance(jwt_token, bytes):
                jwt_token = jwt_token.decode('utf-8')
            return jwt_token
        except Exception as e:
            raise InvalidTokenError(f"Failed to generate token: {str(e)}")
    
    def decode(self, token: str, **options) -> JWTToken:
        """Decode a token."""
        if not self._public_key:
            raise InvalidTokenError("No public key available for token verification")
        
        try:
            # Decode the JWT token
            claims = pyjwt.decode(
                token,
                cast(Union[bytes, str], self._public_key),
                algorithms=['RS256']
            )
            
            # Convert claims to JWTToken
            return JWTToken.from_dict(claims)
        except pyjwt.ExpiredSignatureError:
            raise InvalidTokenError("Token has expired")
        except pyjwt.InvalidTokenError as e:
            raise InvalidTokenError(f"Invalid token: {str(e)}")
        except Exception as e:
            raise InvalidTokenError(f"Failed to decode token: {str(e)}")
    
    def get_public_key(self) -> Optional[str]:
        """Get the public key in PEM format."""
        if not self._public_key:
            return None
        
        pem = self._public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        return pem.decode('utf-8')
    
    def get_private_key(self) -> Optional[str]:
        """Get the private key in PEM format."""
        if not self._private_key:
            return None
        
        pem = self._private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        return pem.decode('utf-8')