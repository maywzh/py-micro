"""Backoff functions for py-micro client."""

from typing import Optional
from datetime import timedelta

from ..util.backoff import backoff


class BackoffFunc:
    """Backoff function type."""
    def __call__(self, ctx, req, attempts: int) -> tuple[timedelta, Optional[Exception]]:
        """Execute backoff function.
        
        Args:
            ctx: Context
            req: Request
            attempts: Number of attempts
            
        Returns:
            tuple: (duration, error)
        """
        pass


def exponential_backoff(ctx, req, attempts: int) -> tuple[timedelta, Optional[Exception]]:
    """Exponential backoff function.
    
    Args:
        ctx: Context
        req: Request
        attempts: Number of attempts
        
    Returns:
        tuple: (duration, error)
    """
    return backoff.do(attempts), None