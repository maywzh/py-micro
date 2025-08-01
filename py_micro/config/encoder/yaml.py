"""YAML encoder implementation for py-micro config."""

from typing import Any, Dict, Optional, Union, IO
import io
from datetime import datetime, date
from decimal import Decimal
from .encoder import Encoder

import yaml
from yaml import SafeLoader, SafeDumper


class YAMLEncoder(Encoder):
    """Enhanced YAML configuration encoder with custom serialization support."""
    
    def __init__(
        self,
        default_flow_style: Optional[bool] = False,
        default_style: Optional[str] = None,
        canonical: bool = False,
        indent: Optional[int] = 2,
        width: Optional[int] = None,
        allow_unicode: bool = True,
        line_break: Optional[str] = None,
        encoding: str = 'utf-8',
        explicit_start: bool = False,
        explicit_end: bool = False,
        version: Optional[tuple] = None,
        tags: Optional[dict] = None,
        sort_keys: bool = False,
        custom_representers: Optional[Dict[type, callable]] = None,
        custom_constructors: Optional[Dict[str, callable]] = None
    ):
        """Initialize YAML encoder with advanced options."""
        if yaml is None:
            raise ImportError("PyYAML is required for YAML encoding. Install with: pip install PyYAML")
        
        self.default_flow_style = default_flow_style
        self.default_style = default_style
        self.canonical = canonical
        self.indent = indent
        self.width = width
        self.allow_unicode = allow_unicode
        self.line_break = line_break
        self.encoding = encoding
        self.explicit_start = explicit_start
        self.explicit_end = explicit_end
        self.version = version
        self.tags = tags or {}
        self.sort_keys = sort_keys
        
        # Create custom dumper and loader
        self._dumper = self._create_dumper()
        self._loader = self._create_loader()
        
        # Setup custom representers
        self.custom_representers = {
            datetime: self._represent_datetime,
            date: self._represent_date,
            Decimal: self._represent_decimal,
            bytes: self._represent_bytes,
            set: self._represent_set,
            frozenset: self._represent_frozenset,
        }
        
        if custom_representers:
            self.custom_representers.update(custom_representers)
        
        # Setup custom constructors
        self.custom_constructors = custom_constructors or {}
        
        # Register representers and constructors
        self._register_representers()
        self._register_constructors()
    
    def _create_dumper(self):
        """Create a custom YAML dumper."""
        class CustomDumper(SafeDumper):
            pass
        return CustomDumper
    
    def _create_loader(self):
        """Create a custom YAML loader."""
        class CustomLoader(SafeLoader):
            pass
        return CustomLoader
    
    def _register_representers(self):
        """Register custom representers with the dumper."""
        for obj_type, representer in self.custom_representers.items():
            self._dumper.add_representer(obj_type, representer)
    
    def _register_constructors(self):
        """Register custom constructors with the loader."""
        for tag, constructor in self.custom_constructors.items():
            self._loader.add_constructor(tag, constructor)
    
    def _represent_datetime(self, dumper, data):
        """Represent datetime objects."""
        return dumper.represent_scalar('tag:yaml.org,2002:timestamp', data.isoformat())
    
    def _represent_date(self, dumper, data):
        """Represent date objects."""
        return dumper.represent_scalar('tag:yaml.org,2002:timestamp', data.isoformat())
    
    def _represent_decimal(self, dumper, data):
        """Represent Decimal objects."""
        return dumper.represent_scalar('tag:yaml.org,2002:float', str(data))
    
    def _represent_bytes(self, dumper, data):
        """Represent bytes objects."""
        try:
            # Try to decode as UTF-8
            text = data.decode('utf-8')
            return dumper.represent_scalar('tag:yaml.org,2002:str', text)
        except UnicodeDecodeError:
            # Use base64 encoding for binary data
            import base64
            encoded = base64.b64encode(data).decode('ascii')
            return dumper.represent_scalar('tag:yaml.org,2002:binary', encoded)
    
    def _represent_set(self, dumper, data):
        """Represent set objects."""
        return dumper.represent_list(list(data))
    
    def _represent_frozenset(self, dumper, data):
        """Represent frozenset objects."""
        return dumper.represent_list(list(data))
    
    def encode(self, data: Dict[str, Any]) -> bytes:
        """Encode data to YAML bytes."""
        try:
            yaml_str = yaml.dump(
                data,
                Dumper=self._dumper,
                default_flow_style=self.default_flow_style,
                default_style=self.default_style,
                canonical=self.canonical,
                indent=self.indent,
                width=self.width,
                allow_unicode=self.allow_unicode,
                line_break=self.line_break,
                encoding=None,  # We'll encode manually
                explicit_start=self.explicit_start,
                explicit_end=self.explicit_end,
                version=self.version,
                tags=self.tags,
                sort_keys=self.sort_keys
            )
            return yaml_str.encode(self.encoding)
        except (yaml.YAMLError, TypeError, ValueError) as e:
            raise ValueError(f"Failed to encode YAML: {e}")
    
    def decode(self, data: bytes) -> Dict[str, Any]:
        """Decode YAML bytes to data."""
        try:
            yaml_str = data.decode(self.encoding)
            result = yaml.load(yaml_str, Loader=self._loader)
            
            # Handle None result (empty YAML)
            if result is None:
                return {}
            
            # Ensure we return a dictionary
            if not isinstance(result, dict):
                if isinstance(result, list):
                    # Convert list to dict with numeric keys
                    return {str(i): item for i, item in enumerate(result)}
                else:
                    # Wrap scalar values
                    return {'value': result}
            
            return result
        except UnicodeDecodeError as e:
            raise ValueError(f"Failed to decode bytes as {self.encoding}: {e}")
        except yaml.YAMLError as e:
            raise ValueError(f"Failed to decode YAML: {e}")
    
    def encode_pretty(self, data: Dict[str, Any]) -> bytes:
        """Encode data to pretty-formatted YAML bytes."""
        original_flow_style = self.default_flow_style
        original_indent = self.indent
        
        try:
            self.default_flow_style = False
            self.indent = 2
            return self.encode(data)
        finally:
            self.default_flow_style = original_flow_style
            self.indent = original_indent
    
    def encode_compact(self, data: Dict[str, Any]) -> bytes:
        """Encode data to compact YAML bytes."""
        original_flow_style = self.default_flow_style
        original_width = self.width
        
        try:
            self.default_flow_style = True
            self.width = 1000  # Very wide to minimize line breaks
            return self.encode(data)
        finally:
            self.default_flow_style = original_flow_style
            self.width = original_width
    
    def validate(self, data: bytes) -> bool:
        """Validate if data is valid YAML."""
        try:
            self.decode(data)
            return True
        except ValueError:
            return False
    
    def merge(self, *data_list: bytes) -> bytes:
        """Merge multiple YAML objects."""
        try:
            merged = {}
            for data in data_list:
                decoded = self.decode(data)
                merged.update(decoded)
            return self.encode(merged)
        except ValueError as e:
            raise ValueError(f"Failed to merge YAML: {e}")
    
    def extract_keys(self, data: bytes, keys: list[str]) -> bytes:
        """Extract specific keys from YAML object."""
        try:
            decoded = self.decode(data)
            extracted = {key: decoded[key] for key in keys if key in decoded}
            return self.encode(extracted)
        except ValueError as e:
            raise ValueError(f"Failed to extract keys from YAML: {e}")
    
    def filter_keys(self, data: bytes, exclude_keys: list[str]) -> bytes:
        """Filter out specific keys from YAML object."""
        try:
            decoded = self.decode(data)
            filtered = {key: value for key, value in decoded.items() if key not in exclude_keys}
            return self.encode(filtered)
        except ValueError as e:
            raise ValueError(f"Failed to filter keys from YAML: {e}")
    
    def add_custom_representer(self, obj_type: type, representer: callable) -> None:
        """Add a custom representer for a specific type."""
        self.custom_representers[obj_type] = representer
        self._dumper.add_representer(obj_type, representer)
    
    def add_custom_constructor(self, tag: str, constructor: callable) -> None:
        """Add a custom constructor for a specific YAML tag."""
        self.custom_constructors[tag] = constructor
        self._loader.add_constructor(tag, constructor)
    
    def remove_custom_representer(self, obj_type: type) -> None:
        """Remove a custom representer for a specific type."""
        self.custom_representers.pop(obj_type, None)
        # Note: yaml doesn't provide a way to remove representers
    
    def remove_custom_constructor(self, tag: str) -> None:
        """Remove a custom constructor for a specific YAML tag."""
        self.custom_constructors.pop(tag, None)
        # Note: yaml doesn't provide a way to remove constructors
    
    def load_multiple(self, data: bytes) -> list[Dict[str, Any]]:
        """Load multiple YAML documents from bytes."""
        try:
            yaml_str = data.decode(self.encoding)
            documents = list(yaml.load_all(yaml_str, Loader=self._loader))
            
            # Ensure all documents are dictionaries
            result = []
            for i, doc in enumerate(documents):
                if doc is None:
                    result.append({})
                elif not isinstance(doc, dict):
                    if isinstance(doc, list):
                        result.append({str(j): item for j, item in enumerate(doc)})
                    else:
                        result.append({'value': doc})
                else:
                    result.append(doc)
            
            return result
        except UnicodeDecodeError as e:
            raise ValueError(f"Failed to decode bytes as {self.encoding}: {e}")
        except yaml.YAMLError as e:
            raise ValueError(f"Failed to decode YAML documents: {e}")
    
    def dump_multiple(self, documents: list[Dict[str, Any]]) -> bytes:
        """Dump multiple YAML documents to bytes."""
        try:
            yaml_str = yaml.dump_all(
                documents,
                Dumper=self._dumper,
                default_flow_style=self.default_flow_style,
                default_style=self.default_style,
                canonical=self.canonical,
                indent=self.indent,
                width=self.width,
                allow_unicode=self.allow_unicode,
                line_break=self.line_break,
                encoding=None,
                explicit_start=self.explicit_start,
                explicit_end=self.explicit_end,
                version=self.version,
                tags=self.tags,
                sort_keys=self.sort_keys
            )
            return yaml_str.encode(self.encoding)
        except (yaml.YAMLError, TypeError, ValueError) as e:
            raise ValueError(f"Failed to encode YAML documents: {e}")
    
    def string(self) -> str:
        """String representation of encoder."""
        return (
            f"YAMLEncoder("
            f"flow_style={self.default_flow_style}, "
            f"indent={self.indent}, "
            f"encoding={self.encoding}, "
            f"sort_keys={self.sort_keys}, "
            f"custom_representers={len(self.custom_representers)}, "
            f"custom_constructors={len(self.custom_constructors)}"
            f")"
        )
    
    def __repr__(self) -> str:
        """Representation of encoder."""
        return self.string()