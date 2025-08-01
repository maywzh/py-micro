"""JSON configuration reader for py-micro config."""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime
from .reader import BaseReader, ReadResult


class JSONReader(BaseReader):
    """JSON configuration reader."""
    
    def __init__(
        self,
        strict: bool = True,
        encoding: str = 'utf-8',
        allow_comments: bool = False,
        allow_trailing_commas: bool = False,
        object_pairs_hook: Optional[callable] = None,
        parse_float: Optional[callable] = None,
        parse_int: Optional[callable] = None,
        parse_constant: Optional[callable] = None
    ):
        """Initialize JSON reader.
        
        Args:
            strict: Whether to use strict JSON parsing
            encoding: Text encoding for data
            allow_comments: Whether to allow JavaScript-style comments
            allow_trailing_commas: Whether to allow trailing commas
            object_pairs_hook: Hook for object pairs
            parse_float: Custom float parser
            parse_int: Custom int parser
            parse_constant: Custom constant parser
        """
        super().__init__('json', strict, encoding)
        self.allow_comments = allow_comments
        self.allow_trailing_commas = allow_trailing_commas
        self.object_pairs_hook = object_pairs_hook
        self.parse_float = parse_float
        self.parse_int = parse_int
        self.parse_constant = parse_constant
        
        # Add support for jsonc if comments are allowed
        if allow_comments:
            self.add_format('jsonc')
    
    def _preprocess_json(self, text: str) -> str:
        """Preprocess JSON text to handle comments and trailing commas."""
        if not (self.allow_comments or self.allow_trailing_commas):
            return text
        
        lines = text.split('\n')
        processed_lines = []
        
        for line in lines:
            # Remove comments if allowed
            if self.allow_comments:
                # Remove single-line comments
                if '//' in line:
                    comment_pos = line.find('//')
                    # Make sure it's not inside a string
                    in_string = False
                    escape_next = False
                    for i, char in enumerate(line[:comment_pos]):
                        if escape_next:
                            escape_next = False
                            continue
                        if char == '\\':
                            escape_next = True
                        elif char == '"':
                            in_string = not in_string
                    
                    if not in_string:
                        line = line[:comment_pos]
                
                # Remove block comments (simple implementation)
                while '/*' in line and '*/' in line:
                    start = line.find('/*')
                    end = line.find('*/', start) + 2
                    line = line[:start] + line[end:]
            
            # Remove trailing commas if allowed
            if self.allow_trailing_commas:
                stripped = line.strip()
                if stripped.endswith(',}') or stripped.endswith(',]'):
                    line = line.replace(stripped, stripped[:-2] + stripped[-1])
            
            processed_lines.append(line)
        
        return '\n'.join(processed_lines)
    
    def _parse_json(self, text: str) -> Dict[str, Any]:
        """Parse JSON text with custom options."""
        # Preprocess if needed
        if self.allow_comments or self.allow_trailing_commas:
            text = self._preprocess_json(text)
        
        # Prepare JSON load arguments
        kwargs = {}
        if self.object_pairs_hook:
            kwargs['object_pairs_hook'] = self.object_pairs_hook
        if self.parse_float:
            kwargs['parse_float'] = self.parse_float
        if self.parse_int:
            kwargs['parse_int'] = self.parse_int
        if self.parse_constant:
            kwargs['parse_constant'] = self.parse_constant
        
        # Parse JSON
        try:
            return json.loads(text, **kwargs)
        except json.JSONDecodeError as e:
            # Provide more detailed error information
            raise ValueError(
                f"JSON parsing error at line {e.lineno}, column {e.colno}: {e.msg}"
            )
    
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read JSON configuration data."""
        errors = []
        warnings = []
        metadata = {
            'size': len(data),
            'allow_comments': self.allow_comments,
            'allow_trailing_commas': self.allow_trailing_commas,
            'type': 'json'
        }
        
        try:
            # Decode bytes to string
            text = self._decode_data(data)
            metadata['text_length'] = len(text)
            
            # Parse JSON
            parsed_data = self._parse_json(text)
            
            # Validate that result is a dictionary
            if not isinstance(parsed_data, dict):
                if self.strict:
                    raise ValueError(f"JSON root must be an object, got {type(parsed_data).__name__}")
                else:
                    warnings.append(f"JSON root is {type(parsed_data).__name__}, wrapping in object")
                    parsed_data = {'value': parsed_data}
            
            # Add parsing metadata
            metadata.update({
                'key_count': len(parsed_data) if isinstance(parsed_data, dict) else 0,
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
        """Validate JSON data format."""
        try:
            text = self._decode_data(data)
            self._parse_json(text)
            return True
        except Exception:
            return False
    
    def supports_format(self, format: str) -> bool:
        """Check if reader supports the given format."""
        format = format.lower()
        supported = {'json'}
        if self.allow_comments:
            supported.add('jsonc')
        return format in supported
    
    def string(self) -> str:
        """String representation of JSON reader."""
        features = []
        if self.allow_comments:
            features.append('comments')
        if self.allow_trailing_commas:
            features.append('trailing_commas')
        
        feature_str = f" ({', '.join(features)})" if features else ""
        return f"JSONReader(strict={self.strict}{feature_str})"


class JSONLinesReader(BaseReader):
    """JSON Lines (JSONL) configuration reader."""
    
    def __init__(
        self,
        strict: bool = True,
        encoding: str = 'utf-8',
        merge_strategy: str = 'update',  # 'update', 'append', 'first', 'last'
        key_field: Optional[str] = None  # Field to use as key for merging
    ):
        """Initialize JSON Lines reader.
        
        Args:
            strict: Whether to use strict parsing
            encoding: Text encoding for data
            merge_strategy: How to merge multiple JSON objects
            key_field: Field to use as key when merging objects
        """
        super().__init__('jsonl', strict, encoding)
        self.merge_strategy = merge_strategy
        self.key_field = key_field
        
        # Add support for related formats
        self.add_format('ndjson')
        self.add_format('ldjson')
    
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read JSON Lines configuration data."""
        errors = []
        warnings = []
        metadata = {
            'size': len(data),
            'merge_strategy': self.merge_strategy,
            'key_field': self.key_field,
            'type': 'jsonl'
        }
        
        try:
            # Decode bytes to string
            text = self._decode_data(data)
            lines = text.strip().split('\n')
            metadata['line_count'] = len(lines)
            
            # Parse each line as JSON
            objects = []
            for i, line in enumerate(lines):
                line = line.strip()
                if not line:  # Skip empty lines
                    continue
                
                try:
                    obj = json.loads(line)
                    objects.append(obj)
                except json.JSONDecodeError as e:
                    error_msg = f"JSON parsing error on line {i + 1}: {e.msg}"
                    if self.strict:
                        raise ValueError(error_msg)
                    else:
                        errors.append(error_msg)
            
            metadata['object_count'] = len(objects)
            
            # Merge objects according to strategy
            merged_data = self._merge_objects(objects)
            
            return self._create_result(
                data=merged_data,
                source=source,
                errors=errors,
                warnings=warnings,
                metadata=metadata
            )
        
        except Exception as e:
            return self._handle_error(e, source)
    
    def _merge_objects(self, objects: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Merge list of JSON objects according to strategy."""
        if not objects:
            return {}
        
        if self.merge_strategy == 'first':
            return objects[0] if objects else {}
        
        elif self.merge_strategy == 'last':
            return objects[-1] if objects else {}
        
        elif self.merge_strategy == 'append':
            # Create array of all objects
            return {'items': objects}
        
        elif self.merge_strategy == 'update':
            # Merge all objects, later ones override earlier ones
            result = {}
            for obj in objects:
                if isinstance(obj, dict):
                    result.update(obj)
            return result
        
        elif self.merge_strategy == 'key_merge' and self.key_field:
            # Merge using specified key field
            result = {}
            for obj in objects:
                if isinstance(obj, dict) and self.key_field in obj:
                    key = obj[self.key_field]
                    result[key] = obj
            return result
        
        else:
            # Default to update strategy
            result = {}
            for obj in objects:
                if isinstance(obj, dict):
                    result.update(obj)
            return result
    
    def validate(self, data: bytes) -> bool:
        """Validate JSON Lines data format."""
        try:
            text = self._decode_data(data)
            lines = text.strip().split('\n')
            
            for line in lines:
                line = line.strip()
                if line:  # Skip empty lines
                    json.loads(line)
            
            return True
        except Exception:
            return False
    
    def string(self) -> str:
        """String representation of JSON Lines reader."""
        return (
            f"JSONLinesReader("
            f"merge_strategy={self.merge_strategy}, "
            f"key_field={self.key_field}"
            f")"
        )