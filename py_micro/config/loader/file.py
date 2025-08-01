"""File configuration loader for py-micro config."""

from typing import Any, Dict, List, Optional, Union
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import os
import json
import shutil
import tempfile
from datetime import datetime
from .loader import BaseLoader, LoadResult
from ..reader import get_reader, create_reader
from ..encoder import get_encoder, create_encoder


class FileLoader(BaseLoader):
    """File-based configuration loader.
    
    This loader supports loading and saving configuration files
    in various formats (JSON, YAML, TOML, etc.).
    
    URI format: file:///path/to/config[?format=json&encoding=utf-8]
    Examples:
        - file:///etc/app/config.json
        - file:///home/user/app.yaml?encoding=utf-8
        - file://./config.toml?format=toml
    """
    
    def __init__(
        self,
        name: str = 'file',
        default_format: str = 'json',
        default_encoding: str = 'utf-8',
        create_dirs: bool = True,
        backup_on_save: bool = False,
        backup_suffix: str = '.bak'
    ):
        """Initialize file loader.
        
        Args:
            name: Name of the loader
            default_format: Default file format if not specified
            default_encoding: Default text encoding
            create_dirs: Whether to create parent directories when saving
            backup_on_save: Whether to create backup before saving
            backup_suffix: Suffix for backup files
        """
        super().__init__(name)
        self.default_format = default_format
        self.default_encoding = default_encoding
        self.create_dirs = create_dirs
        self.backup_on_save = backup_on_save
        self.backup_suffix = backup_suffix
    
    def _parse_uri(self, uri: str) -> tuple[Path, str, str, Dict[str, Any]]:
        """Parse file URI into components.
        
        Args:
            uri: File URI to parse
            
        Returns:
            Tuple of (path, format, encoding, options)
        """
        parsed = urlparse(uri)
        
        if parsed.scheme not in {'file', ''}:
            raise ValueError(f"Invalid scheme for file loader: {parsed.scheme}")
        
        # Extract file path
        if parsed.scheme == 'file':
            # Handle file:// URIs
            path = Path(parsed.path)
        else:
            # Handle relative paths
            path = Path(uri)
        
        # Parse query parameters
        query_params = parse_qs(parsed.query) if parsed.query else {}
        
        # Extract format
        format_param = query_params.get('format', [None])[0]
        if format_param:
            format_name = format_param
        else:
            # Try to detect from file extension
            format_name = self._detect_format_from_path(path)
        
        # Extract encoding
        encoding = query_params.get('encoding', [self.default_encoding])[0]
        
        # Extract other options
        options = {}
        for key, values in query_params.items():
            if key not in {'format', 'encoding'}:
                options[key] = values[0] if len(values) == 1 else values
        
        return path, format_name, encoding, options
    
    def _detect_format_from_path(self, path: Path) -> str:
        """Detect file format from file extension."""
        suffix = path.suffix.lower()
        
        format_map = {
            '.json': 'json',
            '.yaml': 'yaml',
            '.yml': 'yaml',
            '.toml': 'toml',
            '.ini': 'ini',
            '.cfg': 'ini',
            '.conf': 'ini',
            '.xml': 'xml',
            '.properties': 'properties'
        }
        
        return format_map.get(suffix, self.default_format)
    
    def supports_uri(self, uri: str) -> bool:
        """Check if URI is a file URI."""
        try:
            parsed = urlparse(uri)
            return parsed.scheme in {'file', ''} or os.path.exists(uri)
        except Exception:
            return False
    
    async def load(self, uri: str, **kwargs) -> LoadResult:
        """Load configuration from file.
        
        Args:
            uri: File URI to load from
            **kwargs: Additional options
                - reader_options: Options to pass to the reader
                
        Returns:
            LoadResult with the configuration data
        """
        try:
            path, format_name, encoding, options = self._parse_uri(uri)
            
            # Check if file exists
            if not path.exists():
                return self._handle_error(
                    FileNotFoundError(f"File not found: {path}"),
                    uri
                )
            
            # Check if it's a file (not directory)
            if not path.is_file():
                return self._handle_error(
                    ValueError(f"Path is not a file: {path}"),
                    uri
                )
            
            # Read file content
            try:
                with open(path, 'rb') as f:
                    file_data = f.read()
            except Exception as e:
                return self._handle_error(
                    IOError(f"Failed to read file {path}: {e}"),
                    uri
                )
            
            # Get reader for the format
            reader = get_reader(format_name)
            if reader is None:
                return self._handle_error(
                    ValueError(f"No reader available for format: {format_name}"),
                    uri
                )
            
            # Create reader instance with options
            reader_options = kwargs.get('reader_options', {})
            reader_options.update(options)
            reader_options['encoding'] = encoding
            
            reader_instance = create_reader(format_name, **reader_options)
            
            # Parse file content
            read_result = await reader_instance.read(file_data, source=str(path))
            
            # Get file metadata
            stat = path.stat()
            metadata = {
                'path': str(path),
                'format': format_name,
                'encoding': encoding,
                'size': stat.st_size,
                'modified': datetime.fromtimestamp(stat.st_mtime),
                'loader': self.name,
                'type': 'file'
            }
            metadata.update(read_result.metadata)
            
            return LoadResult(
                data=read_result.data,
                source=uri,
                errors=read_result.errors,
                warnings=read_result.warnings,
                metadata=metadata
            )
        
        except Exception as e:
            return self._handle_error(e, uri)
    
    async def save(self, uri: str, data: Dict[str, Any], **kwargs) -> bool:
        """Save configuration to file.
        
        Args:
            uri: File URI to save to
            data: Configuration data to save
            **kwargs: Additional options
                - encoder_options: Options to pass to the encoder
                - atomic: Whether to use atomic write (default: True)
                - mode: File mode (default: 0o644)
                
        Returns:
            True if save was successful, False otherwise
        """
        try:
            path, format_name, encoding, options = self._parse_uri(uri)
            
            # Create parent directories if needed
            if self.create_dirs and not path.parent.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create backup if requested
            if self.backup_on_save and path.exists():
                backup_path = path.with_suffix(path.suffix + self.backup_suffix)
                shutil.copy2(path, backup_path)
                self.logger.debug(f"Created backup: {backup_path}")
            
            # Get encoder for the format
            encoder = get_encoder(format_name)
            if encoder is None:
                self.logger.error(f"No encoder available for format: {format_name}")
                return False
            
            # Create encoder instance with options
            encoder_options = kwargs.get('encoder_options', {})
            encoder_options.update(options)
            encoder_options['encoding'] = encoding
            
            encoder_instance = create_encoder(format_name, **encoder_options)
            
            # Encode data
            encoded_data = await encoder_instance.encode(data)
            
            # Write to file
            atomic = kwargs.get('atomic', True)
            mode = kwargs.get('mode', 0o644)
            
            if atomic:
                # Atomic write using temporary file
                temp_path = None
                try:
                    # Create temporary file in same directory
                    with tempfile.NamedTemporaryFile(
                        mode='wb',
                        dir=path.parent,
                        prefix=f".{path.name}.",
                        suffix='.tmp',
                        delete=False
                    ) as temp_file:
                        temp_path = Path(temp_file.name)
                        temp_file.write(encoded_data)
                    
                    # Set file mode
                    temp_path.chmod(mode)
                    
                    # Atomic move
                    temp_path.replace(path)
                    
                except Exception as e:
                    # Clean up temporary file on error
                    if temp_path and temp_path.exists():
                        temp_path.unlink()
                    raise e
            else:
                # Direct write
                with open(path, 'wb') as f:
                    f.write(encoded_data)
                path.chmod(mode)
            
            self.logger.debug(f"Saved configuration to {path}")
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to save to {uri}: {e}")
            return False
    
    async def exists(self, uri: str, **kwargs) -> bool:
        """Check if file exists."""
        try:
            path, _, _, _ = self._parse_uri(uri)
            return path.exists() and path.is_file()
        except Exception:
            return False
    
    async def delete(self, uri: str, **kwargs) -> bool:
        """Delete configuration file.
        
        Args:
            uri: File URI to delete
            **kwargs: Additional options
                - backup: Whether to create backup before deletion (default: False)
                
        Returns:
            True if deletion was successful, False otherwise
        """
        try:
            path, _, _, _ = self._parse_uri(uri)
            
            if not path.exists():
                return False
            
            # Create backup if requested
            backup = kwargs.get('backup', False)
            if backup:
                backup_path = path.with_suffix(path.suffix + self.backup_suffix)
                shutil.copy2(path, backup_path)
                self.logger.debug(f"Created backup before deletion: {backup_path}")
            
            # Delete file
            path.unlink()
            
            self.logger.debug(f"Deleted file: {path}")
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to delete {uri}: {e}")
            return False
    
    async def list(self, uri: str, **kwargs) -> List[str]:
        """List configuration files in directory.
        
        Args:
            uri: Directory URI to list from
            **kwargs: Additional options
                - pattern: Glob pattern to match files (default: '*')
                - recursive: Whether to search recursively (default: False)
                - formats: List of formats to include (default: all)
                
        Returns:
            List of file URIs
        """
        try:
            path, _, _, _ = self._parse_uri(uri)
            
            # If path is a file, return its parent directory
            if path.is_file():
                path = path.parent
            
            if not path.exists() or not path.is_dir():
                return []
            
            # Get options
            pattern = kwargs.get('pattern', '*')
            recursive = kwargs.get('recursive', False)
            formats = kwargs.get('formats', [])
            
            # Find files
            if recursive:
                files = path.rglob(pattern)
            else:
                files = path.glob(pattern)
            
            # Filter by format if specified
            if formats:
                format_extensions = set()
                for fmt in formats:
                    if fmt == 'json':
                        format_extensions.add('.json')
                    elif fmt in {'yaml', 'yml'}:
                        format_extensions.update({'.yaml', '.yml'})
                    elif fmt == 'toml':
                        format_extensions.add('.toml')
                    elif fmt == 'ini':
                        format_extensions.update({'.ini', '.cfg', '.conf'})
                    elif fmt == 'xml':
                        format_extensions.add('.xml')
                    elif fmt == 'properties':
                        format_extensions.add('.properties')
                
                files = [
                    f for f in files
                    if f.is_file() and f.suffix.lower() in format_extensions
                ]
            else:
                files = [f for f in files if f.is_file()]
            
            # Convert to URIs
            uris = [f"file://{f.absolute()}" for f in files]
            
            return sorted(uris)
        
        except Exception as e:
            self.logger.error(f"Failed to list {uri}: {e}")
            return []
    
    def get_file_info(self, uri: str) -> Optional[Dict[str, Any]]:
        """Get information about a file.
        
        Args:
            uri: File URI
            
        Returns:
            Dictionary with file information or None if not found
        """
        try:
            path, format_name, encoding, options = self._parse_uri(uri)
            
            if not path.exists() or not path.is_file():
                return None
            
            stat = path.stat()
            
            return {
                'path': str(path),
                'absolute_path': str(path.absolute()),
                'name': path.name,
                'stem': path.stem,
                'suffix': path.suffix,
                'format': format_name,
                'encoding': encoding,
                'size': stat.st_size,
                'created': datetime.fromtimestamp(stat.st_ctime),
                'modified': datetime.fromtimestamp(stat.st_mtime),
                'accessed': datetime.fromtimestamp(stat.st_atime),
                'mode': oct(stat.st_mode),
                'loader': self.name
            }
        
        except Exception as e:
            self.logger.error(f"Failed to get file info for {uri}: {e}")
            return None
    
    def string(self) -> str:
        """String representation of file loader."""
        features = []
        if self.create_dirs:
            features.append('create_dirs')
        if self.backup_on_save:
            features.append('backup')
        
        feature_str = f" ({', '.join(features)})" if features else ""
        return f"FileLoader(format={self.default_format}{feature_str})"