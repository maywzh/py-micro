"""Package signal provides utilities for handling system signals"""

import signal
from typing import List


def shutdown() -> List[signal.Signals]:
    """
    Shutdown returns all the signals that are being watched for to shut down services.
    
    Returns:
        List of signals that indicate shutdown requests
    """
    return [
        signal.SIGTERM,  # Termination signal
        signal.SIGINT,   # Interrupt signal (Ctrl+C)
        signal.SIGQUIT,  # Quit signal
        # Note: SIGKILL cannot be caught or ignored in Python
        # so we don't include it in the list
    ]