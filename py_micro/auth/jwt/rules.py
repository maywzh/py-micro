"""JWT rules implementation.

This module provides JWT-based rules implementation
that corresponds 1:1 with go-micro/auth/jwt/jwt.go JWTRules.
"""

from typing import List, Optional
import threading

from ..auth import Rules, Rule, Account, Resource, ForbiddenError
from ..rules import verify as rules_verify
from ..options import VerifyOptions, ListOptions


class JWTRules(Rules):
    """JWTRules is a jwt implementation of the Rules interface."""
    
    def __init__(self):
        self._lock = threading.Lock()
        self._rules: List[Rule] = []
    
    def verify(self, account: Account, resource: Resource, **verify_options) -> bool:
        """Verify an account has access to a resource."""
        with self._lock:
            opts = VerifyOptions(**verify_options)
            try:
                # The rules_verify function raises ForbiddenError if access is denied
                rules_verify(account, resource, self._rules)
                return True
            except ForbiddenError:
                return False
    
    def grant(self, rule: Rule) -> None:
        """Grant access to a resource."""
        with self._lock:
            self._rules.append(rule)
    
    def revoke(self, rule: Rule) -> None:
        """Revoke access to a resource."""
        with self._lock:
            # Remove rules with matching ID
            self._rules = [r for r in self._rules if r.id != rule.id]
    
    def list(self, **list_options) -> List[Rule]:
        """List returns all the rules used to verify requests."""
        with self._lock:
            opts = ListOptions(**list_options)
            return self._rules.copy()


def new_rules() -> Rules:
    """NewRules returns a new instance of the Rules service."""
    return JWTRules()