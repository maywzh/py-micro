"""Retry functions for py-micro client."""

import contextvars
from typing import Callable, Optional, Tuple

from ..errors import errors

# RetryFunc type definition
RetryFunc = Callable[[contextvars.Context, 'Request', int, Exception], Tuple[bool, Optional[Exception]]]


def retry_always(ctx: contextvars.Context, req: 'Request', retry_count: int, err: Exception) -> Tuple[bool, Optional[Exception]]:
    """Always retry on error.
    
    Args:
        ctx: Context
        req: Request
        retry_count: Number of retries attempted
        err: Error that occurred
        
    Returns:
        tuple: (should_retry, error)
    """
    return True, None


def retry_on_error(ctx: contextvars.Context, req: 'Request', retry_count: int, err: Exception) -> Tuple[bool, Optional[Exception]]:
    """Retry a request on a 500 or timeout error.
    
    Args:
        ctx: Context
        req: Request
        retry_count: Number of retries attempted
        err: Error that occurred
        
    Returns:
        tuple: (should_retry, error)
    """
    if err is None:
        return False, None
    
    e = errors.parse(str(err))
    if e is None:
        return False, None
    
    # Retry on timeout, not on 500 internal server error, as that is a business
    # logic error that should be handled by the user.
    if e.code == 408:
        return True, None
    
    return False, None