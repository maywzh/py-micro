"""Auth module core interfaces and data models.

This module provides the core authentication and authorization interfaces
that correspond 1:1 with go-micro/auth/auth.go.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any
from datetime import datetime
from enum import IntEnum
from dataclasses import dataclass, field
import time


# Constants - corresponding to go-micro/auth/auth.go
BEARER_SCHEME = "Bearer "
SCOPE_PUBLIC = ""
SCOPE_ACCOUNT = "*"


class AuthError(Exception):
    """Base authentication error."""
    pass


class InvalidTokenError(AuthError):
    """Invalid token provided error."""
    pass


class ForbiddenError(AuthError):
    """Resource forbidden error."""
    pass


class Access(IntEnum):
    """Access defines the type of access a rule grants."""
    GRANTED = 0
    DENIED = 1


@dataclass
class Account:
    """Account provided by an auth provider."""
    id: str
    type: str = "user"
    issuer: str = "py-micro"
    secret: str = ""
    scopes: List[str] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class Token:
    """Token can be short or long lived."""
    access_token: str
    refresh_token: str = ""
    created: datetime = field(default_factory=datetime.utcnow)
    expiry: datetime = field(default_factory=datetime.utcnow)
    
    def expired(self) -> bool:
        """Returns a boolean indicating if the token needs to be refreshed."""
        return self.expiry.timestamp() < time.time()


@dataclass
class Resource:
    """Resource is an entity such as a user or service."""
    name: str
    type: str = "service"
    endpoint: str = ""


@dataclass
class Rule:
    """Rule is used to verify access to a resource."""
    id: str
    resource: Resource
    scope: str = ""
    access: Access = Access.GRANTED
    priority: int = 0


class Auth(ABC):
    """Auth provides authentication and authorization."""
    
    @abstractmethod
    def init(self, **options) -> None:
        """Init the auth."""
        pass
    
    @abstractmethod
    def options(self) -> Dict[str, Any]:
        """Options set for auth."""
        pass
    
    @abstractmethod
    def generate(self, account_id: str, **generate_options) -> Account:
        """Generate a new account."""
        pass
    
    @abstractmethod
    def inspect(self, token: str) -> Account:
        """Inspect a token."""
        pass
    
    @abstractmethod
    def token(self, **token_options) -> Token:
        """Token generated using refresh token or credentials."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """String returns the name of the implementation."""
        pass


class Rules(ABC):
    """Rules manages access to resources."""
    
    @abstractmethod
    def verify(self, account: Optional[Account], resource: Resource, **verify_options) -> None:
        """Verify an account has access to a resource using the rules.
        
        Raises ForbiddenError if access is denied.
        """
        pass
    
    @abstractmethod
    def grant(self, rule: Rule) -> None:
        """Grant access to a resource."""
        pass
    
    @abstractmethod
    def revoke(self, rule: Rule) -> None:
        """Revoke access to a resource."""
        pass
    
    @abstractmethod
    def list(self, **list_options) -> List[Rule]:
        """List returns all the rules used to verify requests."""
        pass


# Context support for account
_account_context_key = "auth_account"


def account_from_context(context: Dict[str, Any]) -> Optional[Account]:
    """Gets the account from the context.
    
    Returns the account and a boolean indicating if it was found.
    """
    return context.get(_account_context_key)


def context_with_account(context: Dict[str, Any], account: Account) -> Dict[str, Any]:
    """Sets the account in the context."""
    new_context = context.copy()
    new_context[_account_context_key] = account
    return new_context