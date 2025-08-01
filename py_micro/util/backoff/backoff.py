
import math
from datetime import timedelta

def do(attempts: int) -> timedelta:
    """Do is a function x^e multiplied by a factor of 0.1 second.
    Result is limited to 2 minute.
    
    Args:
        attempts: Number of attempts
        
    Returns:
        timedelta: Backoff duration
    """
    if attempts > 13:
        return timedelta(minutes=2)
    return timedelta(milliseconds=math.pow(attempts, math.e) * 100)

