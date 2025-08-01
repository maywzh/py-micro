"""Configuration value handling for py-micro."""

from typing import Any, Dict, List, Optional, Union, Type, get_type_hints
from datetime import datetime, date
from decimal import Decimal
import json
import re
from .config import ConfigValue


class Value:
    """Configuration value with type conversion and validation."""
    
    def __init__(self, data: Any, path: str = ""):
        self._data = data
        self._path = path
    
    def bool(self, default: bool = False) -> bool:
        """Get value as boolean."""
        if self._data is None:
            return default
        
        if isinstance(self._data, bool):
            return self._data
        
        if isinstance(self._data, str):
            return self._data.lower() in ('true', '1', 'yes', 'on', 'enabled')
        
        if isinstance(self._data, (int, float)):
            return bool(self._data)
        
        return default
    
    def int(self, default: int = 0) -> int:
        """Get value as integer."""
        if self._data is None:
            return default
        
        try:
            if isinstance(self._data, str):
                # Handle hex, octal, binary
                if self._data.startswith('0x'):
                    return int(self._data, 16)
                elif self._data.startswith('0o'):
                    return int(self._data, 8)
                elif self._data.startswith('0b'):
                    return int(self._data, 2)
            
            return int(float(self._data))
        except (ValueError, TypeError):
            return default
    
    def float(self, default: float = 0.0) -> float:
        """Get value as float."""
        if self._data is None:
            return default
        
        try:
            return float(self._data)
        except (ValueError, TypeError):
            return default
    
    def string(self, default: str = "") -> str:
        """Get value as string."""
        if self._data is None:
            return default
        
        if isinstance(self._data, str):
            return self._data
        
        try:
            return str(self._data)
        except Exception:
            return default
    
    def bytes(self, default: bytes = b"") -> bytes:
        """Get value as bytes."""
        if self._data is None:
            return default
        
        if isinstance(self._data, bytes):
            return self._data
        
        if isinstance(self._data, str):
            return self._data.encode('utf-8')
        
        try:
            return str(self._data).encode('utf-8')
        except Exception:
            return default
    
    def duration(self, default: float = 0.0) -> float:
        """Get value as duration in seconds."""
        if self._data is None:
            return default
        
        if isinstance(self._data, (int, float)):
            return float(self._data)
        
        if isinstance(self._data, str):
            # Parse duration strings like "1h30m", "5s", "100ms"
            duration_pattern = re.compile(
                r'(?:(\d+(?:\.\d+)?)h)?'
                r'(?:(\d+(?:\.\d+)?)m)?'
                r'(?:(\d+(?:\.\d+)?)s)?'
                r'(?:(\d+(?:\.\d+)?)ms)?'
            )
            
            match = duration_pattern.match(self._data)
            if match:
                hours, minutes, seconds, milliseconds = match.groups()
                total = 0.0
                
                if hours:
                    total += float(hours) * 3600
                if minutes:
                    total += float(minutes) * 60
                if seconds:
                    total += float(seconds)
                if milliseconds:
                    total += float(milliseconds) / 1000
                
                return total
        
        return default
    
    def time(self, default: Optional[datetime] = None) -> Optional[datetime]:
        """Get value as datetime."""
        if self._data is None:
            return default
        
        if isinstance(self._data, datetime):
            return self._data
        
        if isinstance(self._data, str):
            # Try common datetime formats
            formats = [
                '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%dT%H:%M:%S',
                '%Y-%m-%dT%H:%M:%SZ',
                '%Y-%m-%d %H:%M:%S.%f',
                '%Y-%m-%dT%H:%M:%S.%f',
                '%Y-%m-%dT%H:%M:%S.%fZ',
                '%Y-%m-%d',
                '%H:%M:%S',
            ]
            
            for fmt in formats:
                try:
                    return datetime.strptime(self._data, fmt)
                except ValueError:
                    continue
        
        return default
    
    def list(self, default: Optional[List[Any]] = None) -> List[Any]:
        """Get value as list."""
        if default is None:
            default = []
        
        if self._data is None:
            return default
        
        if isinstance(self._data, list):
            return self._data
        
        if isinstance(self._data, tuple):
            return list(self._data)
        
        if isinstance(self._data, str):
            # Try to parse as JSON array
            try:
                parsed = json.loads(self._data)
                if isinstance(parsed, list):
                    return parsed
            except json.JSONDecodeError:
                pass
            
            # Split by comma
            return [item.strip() for item in self._data.split(',') if item.strip()]
        
        return default
    
    def dict(self, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Get value as dictionary."""
        if default is None:
            default = {}
        
        if self._data is None:
            return default
        
        if isinstance(self._data, dict):
            return self._data
        
        if isinstance(self._data, str):
            # Try to parse as JSON object
            try:
                parsed = json.loads(self._data)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
        
        return default
    
    def scan(self, target: Any) -> bool:
        """Scan value into target object."""
        try:
            if hasattr(target, '__annotations__'):
                # Handle dataclass or typed object
                annotations = get_type_hints(target.__class__)
                
                if isinstance(self._data, dict):
                    for key, value in self._data.items():
                        if hasattr(target, key):
                            setattr(target, key, value)
                    return True
            
            elif isinstance(target, dict) and isinstance(self._data, dict):
                target.update(self._data)
                return True
            
            elif isinstance(target, list) and isinstance(self._data, list):
                target.extend(self._data)
                return True
            
            return False
        except Exception:
            return False
    
    def exists(self) -> bool:
        """Check if value exists."""
        return self._data is not None
    
    def raw(self) -> Any:
        """Get raw value."""
        return self._data
    
    def path(self) -> str:
        """Get value path."""
        return self._path
    
    def __str__(self) -> str:
        """String representation."""
        return self.string()
    
    def __bool__(self) -> bool:
        """Boolean representation."""
        return self.exists()
    
    def __int__(self) -> int:
        """Integer representation."""
        return self.int()
    
    def __float__(self) -> float:
        """Float representation."""
        return self.float()


class Values:
    """Collection of configuration values."""
    
    def __init__(self, data: Dict[str, Any]):
        self._data = data
    
    def get(self, path: str, default: Any = None) -> Value:
        """Get value by path."""
        keys = path.split('.')
        current = self._data
        
        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return Value(default, path)
        
        return Value(current, path)
    
    def set(self, path: str, value: Any) -> None:
        """Set value by path."""
        keys = path.split('.')
        current = self._data
        
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        
        current[keys[-1]] = value
    
    def delete(self, path: str) -> None:
        """Delete value by path."""
        keys = path.split('.')
        current = self._data
        
        for key in keys[:-1]:
            if key not in current or not isinstance(current[key], dict):
                return
            current = current[key]
        
        last_key = keys[-1]
        if last_key in current:
            del current[last_key]
    
    def exists(self, path: str) -> bool:
        """Check if path exists."""
        return self.get(path).exists()
    
    def keys(self) -> List[str]:
        """Get all keys."""
        def _get_keys(data: Dict[str, Any], prefix: str = "") -> List[str]:
            keys = []
            for key, value in data.items():
                full_key = f"{prefix}.{key}" if prefix else key
                keys.append(full_key)
                
                if isinstance(value, dict):
                    keys.extend(_get_keys(value, full_key))
            
            return keys
        
        return _get_keys(self._data)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return self._data.copy()
    
    def __contains__(self, path: str) -> bool:
        """Check if path exists."""
        return self.exists(path)
    
    def __getitem__(self, path: str) -> Value:
        """Get value by path."""
        return self.get(path)
    
    def __setitem__(self, path: str, value: Any) -> None:
        """Set value by path."""
        self.set(path, value)
    
    def __delitem__(self, path: str) -> None:
        """Delete value by path."""
        self.delete(path)