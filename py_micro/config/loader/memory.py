"""Memory configuration loader for py-micro config."""

from typing import Any, Dict, List, Optional, Union
from urllib.parse import urlparse, parse_qs
import json
import copy
from .loader import BaseLoader, LoadResult


class MemoryLoader(BaseLoader):
    """In-memory configuration loader.
    
    This loader stores configuration data in memory and supports
    operations like load, save, delete, and list.
    
    URI format: memory://[namespace]/[key]
    Examples:
        - memory://default/app
        - memory://test/database
        - memory:///global
    """
    
    def __init__(
        self,
        name: str = 'memory',
        default_namespace: str = 'default',
        case_sensitive: bool = True,
        allow_overwrite: bool = True
    ):
        """Initialize memory loader.
        
        Args:
            name: Name of the loader
            default_namespace: Default namespace for configurations
            case_sensitive: Whether keys are case sensitive
            allow_overwrite: Whether to allow overwriting existing configurations
        """
        super().__init__(name)
        self.default_namespace = default_namespace
        self.case_sensitive = case_sensitive
        self.allow_overwrite = allow_overwrite
        
        # Storage: namespace -> key -> data
        self._storage: Dict[str, Dict[str, Dict[str, Any]]] = {}
        
        # Metadata storage
        self._metadata: Dict[str, Dict[str, Dict[str, Any]]] = {}
    
    def _normalize_key(self, key: str) -> str:
        """Normalize key based on case sensitivity setting."""
        return key if self.case_sensitive else key.lower()
    
    def _parse_uri(self, uri: str) -> tuple[str, str]:
        """Parse memory URI into namespace and key.
        
        Args:
            uri: Memory URI to parse
            
        Returns:
            Tuple of (namespace, key)
        """
        parsed = urlparse(uri)
        
        if parsed.scheme != 'memory':
            raise ValueError(f"Invalid scheme for memory loader: {parsed.scheme}")
        
        # Extract namespace from netloc (hostname)
        namespace = parsed.netloc or self.default_namespace
        
        # Extract key from path (remove leading slash)
        key = parsed.path.lstrip('/') if parsed.path else ''
        
        # Normalize key
        key = self._normalize_key(key)
        
        return namespace, key
    
    def _ensure_namespace(self, namespace: str) -> None:
        """Ensure namespace exists in storage."""
        if namespace not in self._storage:
            self._storage[namespace] = {}
            self._metadata[namespace] = {}
    
    def supports_uri(self, uri: str) -> bool:
        """Check if URI is a memory URI."""
        try:
            parsed = urlparse(uri)
            return parsed.scheme == 'memory'
        except Exception:
            return False
    
    async def load(self, uri: str, **kwargs) -> LoadResult:
        """Load configuration from memory.
        
        Args:
            uri: Memory URI to load from
            **kwargs: Additional options (ignored)
            
        Returns:
            LoadResult with the configuration data
        """
        try:
            namespace, key = self._parse_uri(uri)
            
            # Check if namespace exists
            if namespace not in self._storage:
                return self._handle_error(
                    KeyError(f"Namespace '{namespace}' not found"),
                    uri
                )
            
            # Check if key exists
            if key not in self._storage[namespace]:
                return self._handle_error(
                    KeyError(f"Key '{key}' not found in namespace '{namespace}'"),
                    uri
                )
            
            # Get data and metadata
            data = copy.deepcopy(self._storage[namespace][key])
            metadata = copy.deepcopy(self._metadata[namespace].get(key, {}))
            
            # Add loader metadata
            metadata.update({
                'namespace': namespace,
                'key': key,
                'loader': self.name,
                'type': 'memory'
            })
            
            return self._create_result(
                data=data,
                source=uri,
                metadata=metadata
            )
        
        except Exception as e:
            return self._handle_error(e, uri)
    
    async def save(self, uri: str, data: Dict[str, Any], **kwargs) -> bool:
        """Save configuration to memory.
        
        Args:
            uri: Memory URI to save to
            data: Configuration data to save
            **kwargs: Additional options
                - metadata: Additional metadata to store
                - merge: Whether to merge with existing data (default: False)
                
        Returns:
            True if save was successful, False otherwise
        """
        try:
            namespace, key = self._parse_uri(uri)
            
            # Ensure namespace exists
            self._ensure_namespace(namespace)
            
            # Check if key already exists and overwrite is not allowed
            if (not self.allow_overwrite and 
                key in self._storage[namespace]):
                self.logger.warning(f"Key '{key}' already exists and overwrite is disabled")
                return False
            
            # Handle merge option
            merge = kwargs.get('merge', False)
            if merge and key in self._storage[namespace]:
                existing_data = self._storage[namespace][key]
                if isinstance(existing_data, dict) and isinstance(data, dict):
                    # Deep merge dictionaries
                    merged_data = copy.deepcopy(existing_data)
                    self._deep_merge(merged_data, data)
                    data = merged_data
            
            # Store data
            self._storage[namespace][key] = copy.deepcopy(data)
            
            # Store metadata
            metadata = kwargs.get('metadata', {})
            metadata.update({
                'namespace': namespace,
                'key': key,
                'loader': self.name,
                'size': len(json.dumps(data, default=str)),
                'type': 'memory'
            })
            self._metadata[namespace][key] = metadata
            
            self.logger.debug(f"Saved configuration to {uri}")
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to save to {uri}: {e}")
            return False
    
    def _deep_merge(self, target: Dict[str, Any], source: Dict[str, Any]) -> None:
        """Deep merge source dictionary into target dictionary."""
        for key, value in source.items():
            if (key in target and 
                isinstance(target[key], dict) and 
                isinstance(value, dict)):
                self._deep_merge(target[key], value)
            else:
                target[key] = copy.deepcopy(value)
    
    async def exists(self, uri: str, **kwargs) -> bool:
        """Check if configuration exists in memory."""
        try:
            namespace, key = self._parse_uri(uri)
            return (namespace in self._storage and 
                   key in self._storage[namespace])
        except Exception:
            return False
    
    async def delete(self, uri: str, **kwargs) -> bool:
        """Delete configuration from memory.
        
        Args:
            uri: Memory URI to delete
            **kwargs: Additional options
                - recursive: Whether to delete namespace if empty (default: False)
                
        Returns:
            True if deletion was successful, False otherwise
        """
        try:
            namespace, key = self._parse_uri(uri)
            
            # Check if namespace exists
            if namespace not in self._storage:
                return False
            
            # Check if key exists
            if key not in self._storage[namespace]:
                return False
            
            # Delete key
            del self._storage[namespace][key]
            if key in self._metadata[namespace]:
                del self._metadata[namespace][key]
            
            # Optionally delete empty namespace
            recursive = kwargs.get('recursive', False)
            if recursive and not self._storage[namespace]:
                del self._storage[namespace]
                del self._metadata[namespace]
            
            self.logger.debug(f"Deleted configuration at {uri}")
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to delete {uri}: {e}")
            return False
    
    async def list(self, uri: str, **kwargs) -> List[str]:
        """List configurations in memory.
        
        Args:
            uri: Base memory URI to list from
            **kwargs: Additional options
                - pattern: Pattern to match keys (simple glob-style)
                - include_metadata: Whether to include metadata in results
                
        Returns:
            List of configuration URIs
        """
        try:
            namespace, base_key = self._parse_uri(uri)
            
            # If namespace doesn't exist, return empty list
            if namespace not in self._storage:
                return []
            
            # Get all keys in namespace
            keys = list(self._storage[namespace].keys())
            
            # Filter by base key if provided
            if base_key:
                keys = [key for key in keys if key.startswith(base_key)]
            
            # Apply pattern filter if provided
            pattern = kwargs.get('pattern')
            if pattern:
                import fnmatch
                keys = [key for key in keys if fnmatch.fnmatch(key, pattern)]
            
            # Convert keys back to URIs
            uris = [f"memory://{namespace}/{key}" for key in keys]
            
            return uris
        
        except Exception as e:
            self.logger.error(f"Failed to list {uri}: {e}")
            return []
    
    def clear_namespace(self, namespace: str) -> bool:
        """Clear all configurations in a namespace.
        
        Args:
            namespace: Namespace to clear
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if namespace in self._storage:
                self._storage[namespace].clear()
                self._metadata[namespace].clear()
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to clear namespace {namespace}: {e}")
            return False
    
    def clear_all(self) -> bool:
        """Clear all configurations from memory.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            self._storage.clear()
            self._metadata.clear()
            return True
        except Exception as e:
            self.logger.error(f"Failed to clear all configurations: {e}")
            return False
    
    def get_namespaces(self) -> List[str]:
        """Get list of all namespaces.
        
        Returns:
            List of namespace names
        """
        return list(self._storage.keys())
    
    def get_namespace_info(self, namespace: str) -> Optional[Dict[str, Any]]:
        """Get information about a namespace.
        
        Args:
            namespace: Namespace name
            
        Returns:
            Dictionary with namespace information or None if not found
        """
        if namespace not in self._storage:
            return None
        
        keys = list(self._storage[namespace].keys())
        total_size = sum(
            len(json.dumps(data, default=str))
            for data in self._storage[namespace].values()
        )
        
        return {
            'namespace': namespace,
            'key_count': len(keys),
            'keys': keys,
            'total_size': total_size,
            'loader': self.name
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """Get loader statistics.
        
        Returns:
            Dictionary with loader statistics
        """
        total_keys = sum(len(ns) for ns in self._storage.values())
        total_size = sum(
            sum(
                len(json.dumps(data, default=str))
                for data in ns.values()
            )
            for ns in self._storage.values()
        )
        
        return {
            'loader': self.name,
            'namespace_count': len(self._storage),
            'total_keys': total_keys,
            'total_size': total_size,
            'namespaces': list(self._storage.keys()),
            'case_sensitive': self.case_sensitive,
            'allow_overwrite': self.allow_overwrite
        }
    
    def string(self) -> str:
        """String representation of memory loader."""
        stats = self.get_stats()
        return (f"MemoryLoader(namespaces={stats['namespace_count']}, "
                f"keys={stats['total_keys']}, size={stats['total_size']} bytes)")