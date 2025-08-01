"""Base encoder interface and implementations for py-micro config."""

from typing import Any, Dict
from abc import ABC, abstractmethod
import json
import yaml
import tomli
import tomli_w


class Encoder(ABC):
    """Abstract configuration encoder interface."""
    
    @abstractmethod
    def encode(self, data: Dict[str, Any]) -> bytes:
        """Encode data to bytes."""
        pass
    
    @abstractmethod
    def decode(self, data: bytes) -> Dict[str, Any]:
        """Decode bytes to data."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """String representation of encoder."""
        pass


class JSONEncoder(Encoder):
    """JSON configuration encoder."""
    
    def __init__(self, indent: int = None, ensure_ascii: bool = False, sort_keys: bool = False):
        """Initialize JSON encoder."""
        self.indent = indent
        self.ensure_ascii = ensure_ascii
        self.sort_keys = sort_keys
    
    def encode(self, data: Dict[str, Any]) -> bytes:
        """Encode data to JSON bytes."""
        try:
            json_str = json.dumps(
                data,
                indent=self.indent,
                ensure_ascii=self.ensure_ascii,
                sort_keys=self.sort_keys,
                separators=(',', ':') if self.indent is None else None
            )
            return json_str.encode('utf-8')
        except (TypeError, ValueError) as e:
            raise ValueError(f"Failed to encode JSON: {e}")
    
    def decode(self, data: bytes) -> Dict[str, Any]:
        """Decode JSON bytes to data."""
        try:
            json_str = data.decode('utf-8')
            result = json.loads(json_str)
            
            # Ensure we return a dictionary
            if not isinstance(result, dict):
                raise ValueError("JSON data must be an object")
            
            return result
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as e:
            raise ValueError(f"Failed to decode JSON: {e}")
    
    def string(self) -> str:
        """String representation of encoder."""
        return f"JSONEncoder(indent={self.indent}, ensure_ascii={self.ensure_ascii}, sort_keys={self.sort_keys})"


class YAMLEncoder(Encoder):
    """YAML configuration encoder (requires PyYAML)."""
    
    def __init__(self, default_flow_style: bool = False, allow_unicode: bool = True):
        """Initialize YAML encoder."""
        self._yaml = yaml
        
        self.default_flow_style = default_flow_style
        self.allow_unicode = allow_unicode
    
    def encode(self, data: Dict[str, Any]) -> bytes:
        """Encode data to YAML bytes."""
        try:
            yaml_str = self._yaml.dump(
                data,
                default_flow_style=self.default_flow_style,
                allow_unicode=self.allow_unicode,
                encoding=None  # Return string, not bytes
            )
            return yaml_str.encode('utf-8')
        except Exception as e:
            raise ValueError(f"Failed to encode YAML: {e}")
    
    def decode(self, data: bytes) -> Dict[str, Any]:
        """Decode YAML bytes to data."""
        try:
            yaml_str = data.decode('utf-8')
            result = self._yaml.safe_load(yaml_str)
            
            # Handle empty YAML
            if result is None:
                return {}
            
            # Ensure we return a dictionary
            if not isinstance(result, dict):
                raise ValueError("YAML data must be a mapping")
            
            return result
        except (UnicodeDecodeError, Exception) as e:
            raise ValueError(f"Failed to decode YAML: {e}")
    
    def string(self) -> str:
        """String representation of encoder."""
        return f"YAMLEncoder(default_flow_style={self.default_flow_style}, allow_unicode={self.allow_unicode})"


class TOMLEncoder(Encoder):
    """TOML configuration encoder (requires toml or tomli/tomli-w)."""
    
    def __init__(self, preserve_inline_tables: bool = True):
        """Initialize TOML encoder."""
        self._toml_lib = tomli
        self._toml_write = tomli_w
        self.preserve_inline_tables = preserve_inline_tables
    
    def encode(self, data: Dict[str, Any]) -> bytes:
        """Encode data to TOML bytes."""
        try:
            if hasattr(self._toml_write, 'dumps'):
                # tomli-w or toml library
                toml_str = self._toml_write.dumps(data)
            else:
                raise ValueError("TOML write library not available")
            
            return toml_str.encode('utf-8')
        except Exception as e:
            raise ValueError(f"Failed to encode TOML: {e}")
    
    def decode(self, data: bytes) -> Dict[str, Any]:
        """Decode TOML bytes to data."""
        try:
            toml_str = data.decode('utf-8')
            
            if hasattr(self._toml_lib, 'loads'):
                # tomli or toml library
                result = self._toml_lib.loads(toml_str)
            else:
                raise ValueError("TOML read library not available")
            
            # Ensure we return a dictionary
            if not isinstance(result, dict):
                raise ValueError("TOML data must be a table")
            
            return result
        except (UnicodeDecodeError, Exception) as e:
            raise ValueError(f"Failed to decode TOML: {e}")
    
    def string(self) -> str:
        """String representation of encoder."""
        return f"TOMLEncoder(preserve_inline_tables={self.preserve_inline_tables})"


class BytesEncoder(Encoder):
    """Raw bytes encoder (no encoding/decoding)."""
    
    def encode(self, data: Dict[str, Any]) -> bytes:
        """Encode data to bytes using JSON as fallback."""
        # Use JSON as fallback for dict serialization
        json_encoder = JSONEncoder()
        return json_encoder.encode(data)
    
    def decode(self, data: bytes) -> Dict[str, Any]:
        """Decode bytes to data using JSON as fallback."""
        # Try JSON first
        try:
            json_encoder = JSONEncoder()
            return json_encoder.decode(data)
        except ValueError:
            # If JSON fails, return empty dict
            return {}
    
    def string(self) -> str:
        """String representation of encoder."""
        return "BytesEncoder()"