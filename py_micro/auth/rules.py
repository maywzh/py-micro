"""Auth module rules verification.

This module provides rule verification logic
that corresponds 1:1 with go-micro/auth/rules.go.
"""

from typing import List, Optional

from .auth import Account, Resource, Rule, Access, ForbiddenError, SCOPE_PUBLIC, SCOPE_ACCOUNT


def verify(account: Optional[Account], resource: Resource, rules: List[Rule]) -> None:
    """Verify an account has access to a resource using the rules.
    
    This function corresponds to the Verify function in go-micro/auth/rules.go.
    
    Args:
        account: The account to verify (can be None for public access)
        resource: The resource being accessed
        rules: List of rules to check against
        
    Raises:
        ForbiddenError: If access is denied
    """
    # Sort rules by priority (higher priority first)
    sorted_rules = sorted(rules, key=lambda r: r.priority, reverse=True)
    
    for rule in sorted_rules:
        # Check if the rule applies to this resource
        if not _resource_matches(rule.resource, resource):
            continue
            
        # Check scope
        if rule.scope == SCOPE_PUBLIC:
            # Public scope - rule applies to everyone
            if rule.access == Access.DENIED:
                raise ForbiddenError(f"Access denied to resource {resource.name}")
            return  # Access granted
            
        elif rule.scope == SCOPE_ACCOUNT:
            # Account scope - rule applies to any authenticated account
            if account is None:
                continue  # No account, rule doesn't apply
            if rule.access == Access.DENIED:
                raise ForbiddenError(f"Access denied to resource {resource.name}")
            return  # Access granted
            
        else:
            # Specific scope - check if account has this scope
            if account is None:
                continue  # No account, rule doesn't apply
            if _include(account.scopes, rule.scope):
                if rule.access == Access.DENIED:
                    raise ForbiddenError(f"Access denied to resource {resource.name}")
                return  # Access granted
    
    # No matching rule found - default to forbidden
    raise ForbiddenError(f"Access denied to resource {resource.name}")


def _include(scopes: List[str], scope: str) -> bool:
    """Check if a scope is included in the list of scopes.
    
    This function corresponds to the include function in go-micro/auth/rules.go.
    
    Args:
        scopes: List of scopes to check
        scope: Scope to look for
        
    Returns:
        True if scope is found in scopes, False otherwise
    """
    return scope in scopes


def _resource_matches(rule_resource: Resource, target_resource: Resource) -> bool:
    """Check if a rule resource matches the target resource.
    
    Args:
        rule_resource: Resource defined in the rule
        target_resource: Resource being accessed
        
    Returns:
        True if the resources match, False otherwise
    """
    # Check resource name (exact match or wildcard)
    if rule_resource.name != "*" and rule_resource.name != target_resource.name:
        return False
        
    # Check resource type (exact match or wildcard)
    if rule_resource.type != "*" and rule_resource.type != target_resource.type:
        return False
        
    # Check endpoint (exact match, wildcard, or empty)
    if (rule_resource.endpoint != "" and 
        rule_resource.endpoint != "*" and 
        rule_resource.endpoint != target_resource.endpoint):
        return False
        
    return True