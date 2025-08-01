"""Configuration reader interfaces for py-micro config."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
from dataclasses import dataclass


@dataclass
class ReadResult:
    """Result of a read operation."""
    data: Dict[str, Any]
    format: str
    source: str
    timestamp: datetime
    metadata: Dict[str, Any]
    errors: List[str]
    warnings: List[str]


class Reader(ABC):
    """Abstract configuration reader interface."""
    
    @abstractmethod
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read configuration data from bytes.
        
        Args:
            data: Raw configuration data
            source: Source identifier
            
        Returns:
            ReadResult containing parsed data and metadata
        """
        pass
    
    @abstractmethod
    def supports_format(self, format: str) -> bool:
        """Check if reader supports the given format.
        
        Args:
            format: Configuration format
            
        Returns:
            True if format is supported
        """
        pass
    
    @abstractmethod
    def get_format(self) -> str:
        """Get the primary format supported by this reader.
        
        Returns:
            Format string
        """
        pass
    
    def validate(self, data: bytes) -> bool:
        """Validate configuration data format.
        
        Args:
            data: Raw configuration data
            
        Returns:
            True if data is valid for this reader
        """
        try:
            # Default implementation: try to read and check for errors
            import asyncio
            result = asyncio.run(self.read(data))
            return len(result.errors) == 0
        except Exception:
            return False
    
    def string(self) -> str:
        """String representation of reader."""
        return f"{self.__class__.__name__}(format={self.get_format()})"
    
    def __repr__(self) -> str:
        """Representation of reader."""
        return self.string()


class BaseReader(Reader):
    """Base reader implementation with common functionality."""
    
    def __init__(
        self,
        format: str,
        strict: bool = True,
        encoding: str = 'utf-8',
        validate_on_read: bool = True
    ):
        """Initialize base reader.
        
        Args:
            format: Primary format supported
            strict: Whether to use strict parsing
            encoding: Text encoding for data
            validate_on_read: Whether to validate data on read
        """
        self.format = format.lower()
        self.strict = strict
        self.encoding = encoding
        self.validate_on_read = validate_on_read
        self._supported_formats = {self.format}
    
    def supports_format(self, format: str) -> bool:
        """Check if reader supports the given format."""
        return format.lower() in self._supported_formats
    
    def get_format(self) -> str:
        """Get the primary format supported by this reader."""
        return self.format
    
    def add_format(self, format: str) -> None:
        """Add support for additional format."""
        self._supported_formats.add(format.lower())
    
    def _decode_data(self, data: bytes) -> str:
        """Decode bytes to string."""
        try:
            return data.decode(self.encoding)
        except UnicodeDecodeError as e:
            raise ValueError(f"Failed to decode data with encoding {self.encoding}: {e}")
    
    def _create_result(
        self,
        data: Dict[str, Any],
        source: str,
        errors: Optional[List[str]] = None,
        warnings: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> ReadResult:
        """Create a read result."""
        return ReadResult(
            data=data,
            format=self.format,
            source=source,
            timestamp=datetime.now(),
            metadata=metadata or {},
            errors=errors or [],
            warnings=warnings or []
        )
    
    def _handle_error(self, error: Exception, source: str) -> ReadResult:
        """Handle parsing error."""
        error_msg = f"Failed to parse {self.format} from {source}: {error}"
        
        if self.strict:
            raise ValueError(error_msg)
        else:
            return self._create_result(
                data={},
                source=source,
                errors=[error_msg]
            )


class MultiFormatReader(BaseReader):
    """Reader that supports multiple formats."""
    
    def __init__(
        self,
        readers: Dict[str, Reader],
        auto_detect: bool = True,
        fallback_format: Optional[str] = None
    ):
        """Initialize multi-format reader.
        
        Args:
            readers: Dictionary of format to reader mappings
            auto_detect: Whether to auto-detect format
            fallback_format: Fallback format if detection fails
        """
        self.readers = {fmt.lower(): reader for fmt, reader in readers.items()}
        self.auto_detect = auto_detect
        self.fallback_format = fallback_format
        
        # Set primary format
        primary_format = next(iter(self.readers.keys())) if self.readers else 'unknown'
        super().__init__(primary_format)
        
        # Add all supported formats
        for fmt in self.readers.keys():
            self.add_format(fmt)
    
    def _detect_format(self, data: bytes) -> Optional[str]:
        """Auto-detect format from data."""
        if not self.auto_detect:
            return None
        
        # Try each reader to see which one can parse the data
        for format, reader in self.readers.items():
            if reader.validate(data):
                return format
        
        return None
    
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read configuration data using appropriate reader."""
        # Try to detect format
        detected_format = self._detect_format(data)
        
        # Use detected format or fallback
        format_to_use = detected_format or self.fallback_format or self.format
        
        if format_to_use not in self.readers:
            raise ValueError(f"No reader available for format: {format_to_use}")
        
        # Use the appropriate reader
        reader = self.readers[format_to_use]
        result = await reader.read(data, source)
        
        # Add detection metadata
        result.metadata.update({
            'detected_format': detected_format,
            'used_format': format_to_use,
            'auto_detected': detected_format is not None
        })
        
        return result
    
    def get_reader(self, format: str) -> Optional[Reader]:
        """Get reader for specific format."""
        return self.readers.get(format.lower())
    
    def add_reader(self, format: str, reader: Reader) -> None:
        """Add reader for format."""
        self.readers[format.lower()] = reader
        self.add_format(format)
    
    def remove_reader(self, format: str) -> None:
        """Remove reader for format."""
        format = format.lower()
        if format in self.readers:
            del self.readers[format]
            self._supported_formats.discard(format)
    
    def string(self) -> str:
        """String representation of multi-format reader."""
        formats = ', '.join(self.readers.keys())
        return f"MultiFormatReader(formats=[{formats}], auto_detect={self.auto_detect})"


class ChainReader(BaseReader):
    """Reader that chains multiple readers in sequence."""
    
    def __init__(
        self,
        readers: List[Reader],
        stop_on_success: bool = True,
        merge_results: bool = False
    ):
        """Initialize chain reader.
        
        Args:
            readers: List of readers to chain
            stop_on_success: Whether to stop on first successful read
            merge_results: Whether to merge results from all readers
        """
        self.readers = readers
        self.stop_on_success = stop_on_success
        self.merge_results = merge_results
        
        # Set primary format from first reader
        primary_format = readers[0].get_format() if readers else 'unknown'
        super().__init__(primary_format)
        
        # Add all supported formats
        for reader in readers:
            self.add_format(reader.get_format())
    
    async def read(self, data: bytes, source: str = 'unknown') -> ReadResult:
        """Read configuration data using chained readers."""
        results = []
        errors = []
        warnings = []
        
        for i, reader in enumerate(self.readers):
            try:
                result = await reader.read(data, f"{source}[{i}]")
                results.append(result)
                
                # Collect errors and warnings
                errors.extend(result.errors)
                warnings.extend(result.warnings)
                
                # Stop on first success if configured
                if self.stop_on_success and len(result.errors) == 0:
                    break
            
            except Exception as e:
                error_msg = f"Reader {i} ({reader.get_format()}) failed: {e}"
                errors.append(error_msg)
                
                if self.strict:
                    raise ValueError(error_msg)
        
        if not results:
            return self._create_result(
                data={},
                source=source,
                errors=errors,
                warnings=warnings
            )
        
        # Merge results if configured
        if self.merge_results and len(results) > 1:
            merged_data = {}
            for result in results:
                merged_data.update(result.data)
            
            return self._create_result(
                data=merged_data,
                source=source,
                errors=errors,
                warnings=warnings,
                metadata={
                    'chain_length': len(results),
                    'merged': True
                }
            )
        else:
            # Return first successful result
            result = results[0]
            result.errors.extend(errors)
            result.warnings.extend(warnings)
            result.metadata['chain_length'] = len(results)
            return result
    
    def string(self) -> str:
        """String representation of chain reader."""
        reader_names = [reader.__class__.__name__ for reader in self.readers]
        return (
            f"ChainReader("
            f"readers=[{', '.join(reader_names)}], "
            f"stop_on_success={self.stop_on_success}, "
            f"merge_results={self.merge_results}"
            f")"
        )