
"""Package jitter provides a random jitter"""

import random
import time
from datetime import timedelta
from typing import Union

# Initialize random generator with current time as seed
_random = random.Random(time.time_ns())

def do(d: Union[timedelta, float]) -> Union[timedelta, float]:
    """
    Do returns a random time to jitter with max cap specified.
    
    Args:
        d: Maximum duration for jitter. Can be timedelta or float (seconds).
        
    Returns:
        Random jitter duration of the same type as input.
        For timedelta input, returns timedelta.
        For float input, returns float (seconds).
    """
    if isinstance(d, timedelta):
        # Convert to nanoseconds, apply jitter, convert back
        nanoseconds = d.total_seconds() * 1_000_000_000
        jittered_ns = _random.random() * nanoseconds
        return timedelta(microseconds=jittered_ns / 1000)
    else:
        # For backward compatibility with float input
        return _random.random() * d


