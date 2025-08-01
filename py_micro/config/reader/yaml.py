"""YAML configuration reader for py-micro config."""

from typing import Any, Dict, List, Optional, Union
from datetime import datetime, date
from decimal import Decimal
from .reader import BaseReader, ReadResult

import yaml
from yaml import SafeLoader, FullLoader, UnsafeLoader


class YAMLReader(BaseReader):
    """YAML configuration reader."""
    
    def __init__(
        self,
        strict: bool = True,
        encoding: str = 'utf-8',
        loader: str = 'safe',  # 'safe', 'full', 'unsafe'
        allow_duplicate_keys: bool = False,
        preserve_quotes: bool = False,
        multi_document: bool = False,
        merge_documents: bool = True
    ):
        """Initialize YAML reader.
        
        Args:
            strict: Whether to use strict parsing
            encoding: Text encoding for data
            loader: YAML loader type ('safe', 'full', 'unsafe')
            allow_duplicate_keys: Whether to allow duplicate keys
            preserve_quotes: Whether to preserve string quotes
            multi_document: Whether to support multi-document YAML
            merge_documents: Whether to merge multiple documents
        """
        if yaml is None:
            raise ImportError("PyYAML is required for YAML support. Install with: pip install PyYAML")
        
        super().__init__('yaml', strict, encoding)
        self.loader_type = loader.lower()
        self.allow_duplicate_keys = allow_duplicate_keys
        self.preserve_quotes = preserve_quotes
        self.multi_document = multi_document
        self.merge_documents = merge_documents
        
        # Add support for yml extension
        self.add_format('yml')
        
        # Set up loader
        self._setup_loader()
    
    def _setup_loader(self) -> None:
        """Set up YAML loader with custom configurations."""
        # Choose base loader
        if self.loader_type == 'safe':
            self.loader_class = SafeLoader
        elif self.loader_type == 'full':
            self.loader_class = FullLoader
        elif self.loader_type == 'unsafe':
            self.loader_class = UnsafeLoader
        else:
            raise ValueError(f"Unknown loader type: {self.loader_type}")
        
        # Create custom loader class
        class CustomLoader(self.loader_class):
            pass
        
        self.custom_loader = CustomLoader
        
        # Configure duplicate key handling
        if not self.allow_duplicate_keys:
            def no_duplicates_constructor(loader, node, deep=False):
                mapping = {}
                for key_node, value_node in node.value:
                    key = loader.construct_object(key_node, deep=deep)
                    if key in mapping:
                        raise ValueError(f"Duplicate key found: {key}")
                    value = loader.construct_object(value_node, deep=deep)
                    mapping[key] = value
                return mapping
            
            self.custom_loader.add_constructor(
                yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
                no_duplicates_constructor
            )
        
        # Add custom constructors for better type handling
        self._add_custom_constructors()
    
    def _add_custom_constructors(self) -> None:
        """Add custom constructors for better type handling."""
        # Constructor for datetime objects
        def datetime_constructor(loader, node):
            value = loader.construct_scalar(node)
            try:
                # Try ISO format first
                return datetime.fromisoformat(value.replace('Z', '+00:00'))
            except ValueError:
                # Fallback to string
                return value
        
        # Constructor for date objects
        def date_constructor(loader, node):
            value = loader.construct_scalar(node)
            try:
                return datetime.strptime(value, '%Y-%m-%d').date()
            except ValueError:
                return value
        
        # Constructor for decimal objects
        def decimal_constructor(loader, node):
            value = loader.construct_scalar(node)
            try:
                return Decimal(value)
            except (ValueError, TypeError):
                return value
        
        # Add constructors
        self.custom_loader.add_constructor('tag:yaml.org,2002:timestamp', datetime_constructor)
        self.custom_loader.add_constructor('!datetime', datetime_constructor)
        self.custom_loader.add_constructor('!date', date_constructor)
        self.custom_loader.add_constructor('!decimal', decimal_constructor)
    
    def _parse_yaml(self, text: str) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        """Parse YAML text."""
        try:
            if self.multi_document:
                # Load all documents
                documents = list(yaml.load_all(text, Loader=self.custom_loader))
                
                if not documents:
                    return {}
                
                if self.merge_documents:
                    # Merge all documents
                    merged = {}
                    for doc in documents:
                        if isinstance(doc, dict):
                            merged.update(doc)
                        else:
                            # Handle non-dict documents
                            if 'documents' not in merged:
                                merged['documents'] = []
                            merged['documents'].append(doc)
                    return merged
                else:
                    # Return list of documents
                    return documents
            else:
                # Load single document
                return yaml.load(text, Loader=self.custom_loader)
        
        except yaml.YAMLError as e:
            # Provide more detailed error information
            if hasattr(e, 'problem_mark'):
                mark = e.problem_mark
                raise ValueError(
                    f"YAML parsing error at line {mark.line + 1}, column {mark.column + 1}: {e.problem}"
                )
            else:
                raise ValueError(f"YAML parsing error: {e}")
    
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read YAML configuration data."""
        errors = []
        warnings = []
        metadata = {
            'size': len(data),
            'loader_type': self.loader_type,
            'multi_document': self.multi_document,
            'merge_documents': self.merge_documents,
            'type': 'yaml'
        }
        
        try:
            # Decode bytes to string
            text = self._decode_data(data)
            metadata['text_length'] = len(text)
            
            # Parse YAML
            parsed_data = self._parse_yaml(text)
            
            # Handle None result (empty YAML)
            if parsed_data is None:
                parsed_data = {}
            
            # Validate that result is appropriate type
            if self.multi_document and not self.merge_documents:
                # List of documents is acceptable
                if not isinstance(parsed_data, list):
                    parsed_data = [parsed_data]
                
                # Wrap in documents container
                parsed_data = {'documents': parsed_data}
            
            elif not isinstance(parsed_data, dict):
                if self.strict:
                    raise ValueError(f"YAML root must be a mapping, got {type(parsed_data).__name__}")
                else:
                    warnings.append(f"YAML root is {type(parsed_data).__name__}, wrapping in mapping")
                    parsed_data = {'value': parsed_data}
            
            # Add parsing metadata
            if isinstance(parsed_data, dict):
                metadata.update({
                    'key_count': len(parsed_data),
                    'nested_levels': self._count_nested_levels(parsed_data),
                    'total_values': self._count_total_values(parsed_data)
                })
            
            return self._create_result(
                data=parsed_data,
                source=source,
                errors=errors,
                warnings=warnings,
                metadata=metadata
            )
        
        except Exception as e:
            return self._handle_error(e, source)
    
    def _count_nested_levels(self, data: Any, current_level: int = 0) -> int:
        """Count maximum nested levels in data structure."""
        if isinstance(data, dict):
            if not data:
                return current_level
            return max(
                self._count_nested_levels(value, current_level + 1)
                for value in data.values()
            )
        elif isinstance(data, list):
            if not data:
                return current_level
            return max(
                self._count_nested_levels(item, current_level + 1)
                for item in data
            )
        else:
            return current_level
    
    def _count_total_values(self, data: Any) -> int:
        """Count total number of values in data structure."""
        if isinstance(data, dict):
            return sum(self._count_total_values(value) for value in data.values())
        elif isinstance(data, list):
            return sum(self._count_total_values(item) for item in data)
        else:
            return 1
    
    def validate(self, data: bytes) -> bool:
        """Validate YAML data format."""
        try:
            text = self._decode_data(data)
            self._parse_yaml(text)
            return True
        except Exception:
            return False
    
    def supports_format(self, format: str) -> bool:
        """Check if reader supports the given format."""
        return format.lower() in {'yaml', 'yml'}
    
    def string(self) -> str:
        """String representation of YAML reader."""
        features = []
        if self.multi_document:
            features.append('multi_doc')
        if self.allow_duplicate_keys:
            features.append('dup_keys')
        if self.preserve_quotes:
            features.append('preserve_quotes')
        
        feature_str = f" ({', '.join(features)})" if features else ""
        return f"YAMLReader(loader={self.loader_type}{feature_str})"


class YAMLStreamReader(BaseReader):
    """YAML stream reader for processing large YAML files."""
    
    def __init__(
        self,
        strict: bool = True,
        encoding: str = 'utf-8',
        loader: str = 'safe',
        chunk_size: int = 8192
    ):
        """Initialize YAML stream reader.
        
        Args:
            strict: Whether to use strict parsing
            encoding: Text encoding for data
            loader: YAML loader type
            chunk_size: Size of chunks for streaming
        """
        if yaml is None:
            raise ImportError("PyYAML is required for YAML support")
        
        super().__init__('yaml', strict, encoding)
        self.loader_type = loader.lower()
        self.chunk_size = chunk_size
        
        # Set up loader
        if self.loader_type == 'safe':
            self.loader_class = SafeLoader
        elif self.loader_type == 'full':
            self.loader_class = FullLoader
        elif self.loader_type == 'unsafe':
            self.loader_class = UnsafeLoader
        else:
            raise ValueError(f"Unknown loader type: {self.loader_type}")
    
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read YAML configuration data using streaming."""
        errors = []
        warnings = []
        metadata = {
            'size': len(data),
            'loader_type': self.loader_type,
            'chunk_size': self.chunk_size,
            'type': 'yaml_stream'
        }
        
        try:
            # Decode bytes to string
            text = self._decode_data(data)
            metadata['text_length'] = len(text)
            
            # For now, use regular parsing (streaming would require more complex implementation)
            # This is a placeholder for future streaming implementation
            parsed_data = yaml.load(text, Loader=self.loader_class)
            
            if parsed_data is None:
                parsed_data = {}
            
            if not isinstance(parsed_data, dict):
                if self.strict:
                    raise ValueError(f"YAML root must be a mapping, got {type(parsed_data).__name__}")
                else:
                    warnings.append(f"YAML root is {type(parsed_data).__name__}, wrapping in mapping")
                    parsed_data = {'value': parsed_data}
            
            return self._create_result(
                data=parsed_data,
                source=source,
                errors=errors,
                warnings=warnings,
                metadata=metadata
            )
        
        except Exception as e:
            return self._handle_error(e, source)
    
    def string(self) -> str:
        """String representation of YAML stream reader."""
        return f"YAMLStreamReader(loader={self.loader_type}, chunk_size={self.chunk_size})"