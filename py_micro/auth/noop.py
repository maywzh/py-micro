"""No-op auth implementation.

This module provides a no-operation authentication implementation
that corresponds 1:1 with go-micro/auth/noop.go.
"""

from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
import uuid

from .auth import Auth, Rules, Account, Token, Resource, Rule, ForbiddenError
from .options import GenerateOptions, TokenOptions, VerifyOptions, ListOptions


class NoOpAuth(Auth):
    """NoOpAuth is an auth implementation that always returns valid responses."""
    
    def __init__(self, **options):
        self._options = options
    
    def init(self, **options) -> None:
        """Init the auth."""
        self._options.update(options)
    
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
    
    def inspect(self, token: str) -> Account:
        """Inspect a token."""
        return Account(
            id="noop",
            type="user",
            issuer="py-micro",
            secret="",
            scopes=[],
            metadata={}
        )
    
    def token(self, **token_options) -> Token:
        """Token generated using refresh token or credentials."""
        opts = TokenOptions(**token_options)
        
        now = datetime.utcnow()
        expiry = now + (opts.expiry or timedelta(hours=24))
        
        return Token(
            access_token=str(uuid.uuid4()),
            refresh_token=str(uuid.uuid4()),
            created=now,
            expiry=expiry
        )
    
    def string(self) -> str:
        """String returns the name of the implementation."""
        return "noop"


class NoOpRules(Rules):
    """NoOpRules is a rules implementation that allows all access."""
    
    def __init__(self):
        self._rules: List[Rule] = []
    
    def verify(self, account: Optional[Account], resource: Resource, **verify_options) -> None:
        """Verify an account has access to a resource using the rules.
        
        NoOp implementation always allows access.
        """
        # NoOp always allows access
        pass
    
    def grant(self, rule: Rule) -> None:
        """Grant access to a resource."""
        # Check if rule already exists
        for i, existing_rule in enumerate(self._rules):
            if existing_rule.id == rule.id:
                self._rules[i] = rule
                return
        
        # Add new rule
        self._rules.append(rule)
    
    def revoke(self, rule: Rule) -> None:
        """Revoke access to a resource."""
        self._rules = [r for r in self._rules if r.id != rule.id]
    
    def list(self, **list_options) -> List[Rule]:
        """List returns all the rules used to verify requests."""
        return self._rules.copy()


def new_auth(**options) -> Auth:
    """NewAuth returns a new noop auth."""
    return NoOpAuth(**options)


def new_rules() -> Rules:
    """NewRules returns a new noop rules."""
    return NoOpRules()