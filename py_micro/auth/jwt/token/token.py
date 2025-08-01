"""JWT token provider and token structure.

This module provides token provider interface and JWT token implementation
that corresponds 1:1 with go-micro/auth/jwt/token/token.go.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any
from datetime import datetime
from dataclasses import dataclass, field

from ...auth import Account


class TokenProvider(ABC):
    """TokenProvider generates and inspects tokens."""
    
    @abstractmethod
    def generate(self, account: Account, expiry: datetime, **options) -> str:
        """Generate a token for an account."""
        pass
    
    @abstractmethod
    def decode(self, token: str, **options) -> 'JWTToken':
        """Decode a token."""
        pass


@dataclass
class JWTToken:
    """JWTToken represents a JWT token."""
    subject: str
    type: str = "user"
    issuer: str = "py-micro"
    scopes: List[str] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)
    expiry: Optional[datetime] = None
    issued_at: Optional[datetime] = None
    not_before: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert token to dictionary for JWT claims."""
        claims = {
            'sub': self.subject,
            'type': self.type,
            'iss': self.issuer,
            'scopes': self.scopes,
            'metadata': self.metadata
        }
        
        if self.expiry:
            claims['exp'] = int(self.expiry.timestamp())
        if self.issued_at:
            claims['iat'] = int(self.issued_at.timestamp())
        if self.not_before:
            claims['nbf'] = int(self.not_before.timestamp())
            
        return claims
    
    @classmethod
    def from_dict(cls, claims: Dict[str, Any]) -> 'JWTToken':
        """Create token from JWT claims dictionary."""
        expiry = None
        issued_at = None
        not_before = None
        
        if 'exp' in claims:
            expiry = datetime.fromtimestamp(claims['exp'])
        if 'iat' in claims:
            issued_at = datetime.fromtimestamp(claims['iat'])
        if 'nbf' in claims:
            not_before = datetime.fromtimestamp(claims['nbf'])
            
        return cls(
            subject=claims.get('sub', ''),
            type=claims.get('type', 'user'),
            issuer=claims.get('iss', 'py-micro'),
            scopes=claims.get('scopes', []),
            metadata=claims.get('metadata', {}),
            expiry=expiry,
            issued_at=issued_at,
            not_before=not_before
        )


def new_token_provider(**options) -> TokenProvider:
    """NewTokenProvider returns a new token provider."""
    from .jwt import JWT
    return JWT(**options)