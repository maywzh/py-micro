"""Default logger implementation.

This module provides the default logger implementation,
corresponding to go-micro/logger/default.go.
"""

import sys
import threading
import inspect
import os
from datetime import datetime
from typing import Dict, Any, Optional, TextIO, TYPE_CHECKING
import json

if TYPE_CHECKING:
    from .logger import Logger
    from .level import Level
    from .options import Options


class DefaultLogger:
    """Default logger implementation corresponding to Go's defaultLogger."""
    
    def __init__(self, opts: Optional['Options'] = None) -> None:
        """Initialize default logger.
        
        Args:
            opts: Logger options, uses default if None
        """
        self._lock = threading.Lock()
        self._opts: Optional['Options'] = None
        
        if opts is None:
            from .options import get_options
            opts = get_options()
        
        self.init(opts)
    
    def init(self, opts: 'Options') -> None:
        """Initialize logger with options.
        
        Args:
            opts: Logger options
        """
        with self._lock:
            self._opts = opts
    
    def string(self) -> str:
        """Return string representation of logger.
        
        Returns:
            String representation
        """
        return "default"
    
    def fields(self, fields: Dict[str, Any]) -> 'Logger':
        """Create logger with additional fields.
        
        Args:
            fields: Additional fields to add
            
        Returns:
            New logger instance with additional fields
        """
        from .options import Options, with_fields
        
        # Create new options with merged fields
        new_opts = Options()
        if self._opts:
            new_opts.out = self._opts.out
            new_opts.context = self._opts.context
            new_opts.fields = self._opts.fields.copy()
            new_opts.caller_skip_count = self._opts.caller_skip_count
            new_opts.level = self._opts.level
        
        # Merge new fields
        new_opts.fields.update(fields)
        
        return DefaultLogger(new_opts)
    
    def log(self, level: 'Level', *args: Any) -> None:
        """Log message at specified level.
        
        Args:
            level: Log level
            *args: Message arguments
        """
        if not self._should_log(level):
            return
            
        # Format message
        if len(args) == 1:
            message = str(args[0])
        else:
            message = ' '.join(str(arg) for arg in args)
        
        self._write_log(level, message)
    
    def logf(self, level: 'Level', template: str, *args: Any) -> None:
        """Log formatted message at specified level.
        
        Args:
            level: Log level
            template: Format template
            *args: Format arguments
        """
        if not self._should_log(level):
            return
            
        try:
            message = template % args if args else template
        except (TypeError, ValueError):
            # Fallback to string formatting if % formatting fails
            message = template.format(*args) if args else template
        
        self._write_log(level, message)
    
    def options(self) -> 'Options':
        """Get logger options.
        
        Returns:
            Copy of current options
        """
        with self._lock:
            if self._opts is None:
                from .options import get_options
                return get_options()
            
            # Return a copy
            from .options import Options
            new_opts = Options()
            new_opts.out = self._opts.out
            new_opts.context = self._opts.context
            new_opts.fields = self._opts.fields.copy()
            new_opts.caller_skip_count = self._opts.caller_skip_count
            new_opts.level = self._opts.level
            return new_opts
    
    def _should_log(self, level: 'Level') -> bool:
        """Check if message should be logged at given level.
        
        Args:
            level: Log level to check
            
        Returns:
            True if should log, False otherwise
        """
        if self._opts is None:
            return True
        return level.value >= self._opts.level.value
    
    def _write_log(self, level: 'Level', message: str) -> None:
        """Write log message to output.
        
        Args:
            level: Log level
            message: Log message
        """
        with self._lock:
            if self._opts is None:
                return
            
            # Get caller information
            caller_info = self._get_caller_info()
            
            # Build log record
            record = {
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'level': level.string(),
                'message': message,
                'caller': caller_info,
            }
            
            # Add fields
            if self._opts.fields:
                record.update(copy_fields(self._opts.fields))
            
            # Format and write
            formatted = self._format_record(record)
            
            output = self._opts.out or sys.stderr
            try:
                output.write(formatted + '\n')
                output.flush()
            except (OSError, ValueError):
                # Handle closed or invalid output streams
                pass
    
    def _get_caller_info(self) -> str:
        """Get caller file and line information.
        
        Returns:
            Caller information in format 'filename:line'
        """
        skip_count = 2  # Skip this method and _write_log
        if self._opts and self._opts.caller_skip_count > 0:
            skip_count += self._opts.caller_skip_count
        
        try:
            frame = inspect.currentframe()
            for _ in range(skip_count):
                if frame is None:
                    break
                frame = frame.f_back
            
            if frame is not None:
                filename = log_caller_file_path(frame.f_code.co_filename)
                line_no = frame.f_lineno
                return f"{filename}:{line_no}"
        except Exception:
            pass
        
        return "unknown:0"
    
    def _format_record(self, record: Dict[str, Any]) -> str:
        """Format log record for output.
        
        Args:
            record: Log record dictionary
            
        Returns:
            Formatted log string
        """
        # Basic format: timestamp level caller message
        parts = [
            record['timestamp'],
            f"[{record['level'].upper()}]",
            record['caller'],
            record['message']
        ]
        
        base_msg = ' '.join(parts)
        
        # Add fields if present
        fields = {k: v for k, v in record.items() 
                 if k not in ['timestamp', 'level', 'caller', 'message']}
        
        if fields:
            try:
                fields_str = json.dumps(fields, separators=(',', ':'))
                return f"{base_msg} {fields_str}"
            except (TypeError, ValueError):
                # Fallback if JSON serialization fails
                fields_str = str(fields)
                return f"{base_msg} {fields_str}"
        
        return base_msg


def new_logger(opts: Optional['Options'] = None) -> 'Logger':
    """Create new logger instance.
    
    Args:
        opts: Logger options, uses default if None
        
    Returns:
        New logger instance
    """
    return DefaultLogger(opts)


def copy_fields(fields: Dict[str, Any]) -> Dict[str, Any]:
    """Copy fields dictionary safely.
    
    Args:
        fields: Fields to copy
        
    Returns:
        Copied fields dictionary
    """
    if not fields:
        return {}
    
    try:
        # Deep copy for safety
        import copy
        return copy.deepcopy(fields)
    except Exception:
        # Fallback to shallow copy
        return fields.copy()


def log_caller_file_path(full_path: str) -> str:
    """Extract meaningful file path from full path.
    
    Args:
        full_path: Full file path
        
    Returns:
        Shortened file path for logging
    """
    if not full_path:
        return "unknown"
    
    # Get just the filename
    filename = os.path.basename(full_path)
    
    # If it's in a package, include one parent directory
    dir_path = os.path.dirname(full_path)
    if dir_path:
        parent_dir = os.path.basename(dir_path)
        if parent_dir and parent_dir != '.':
            return f"{parent_dir}/{filename}"
    
    return filename


# Initialize default logger instance
_default_instance: Optional[DefaultLogger] = None
_init_lock = threading.Lock()


def get_default_logger() -> DefaultLogger:
    """Get or create default logger instance.
    
    Returns:
        Default logger instance
    """
    global _default_instance
    
    if _default_instance is None:
        with _init_lock:
            if _default_instance is None:
                _default_instance = DefaultLogger()
    
    return _default_instance


def set_default_logger(logger: DefaultLogger) -> None:
    """Set default logger instance.
    
    Args:
        logger: Logger instance to set as default
    """
    global _default_instance
    with _init_lock:
        _default_instance = logger