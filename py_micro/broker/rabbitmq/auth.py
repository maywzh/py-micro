"""RabbitMQ authentication module.

This module provides authentication mechanisms for RabbitMQ connections.
Corresponds to go-micro/broker/rabbitmq/auth.go
"""

from abc import ABC, abstractmethod
from typing import Optional


class Authentication(ABC):
    """Abstract base class for RabbitMQ authentication mechanisms."""
    
    @abstractmethod
    def mechanism(self) -> str:
        """Return the authentication mechanism name."""
        pass
    
    @abstractmethod
    def response(self) -> str:
        """Return the authentication response."""
        pass


class ExternalAuthentication(Authentication):
    """External authentication mechanism.
    
    Corresponds to ExternalAuthentication struct in go-micro.
    """
    
    def mechanism(self) -> str:
        """Return the EXTERNAL mechanism name.
        
        Returns:
            str: The authentication mechanism name "EXTERNAL"
        """
        return "EXTERNAL"
    
    def response(self) -> str:
        """Return empty response for external authentication.
        
        Returns:
            str: Empty string response
        """
        return ""


# Factory function for creating authentication instances
def new_external_authentication() -> ExternalAuthentication:
    """Create a new ExternalAuthentication instance.
    
    Returns:
        ExternalAuthentication: New external authentication instance
    """
    return ExternalAuthentication()