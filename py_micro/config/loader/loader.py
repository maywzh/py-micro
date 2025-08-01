"""Core loader interfaces and base implementations for py-micro config."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union, AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
import asyncio
import logging
from ..source import ChangeSet


@dataclass
class LoadResult:
    """Result of a configuration load operation."""
    
    data: Dict[str, Any]
    source: str
    timestamp: datetime = field(default_factory=datetime.now)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def success(self) -> bool:
        """Check if load was successful."""
        return len(self.errors) == 0
    
    @property
    def has_warnings(self) -> bool:
        """Check if load has warnings."""
        return len(self.warnings) > 0
    
    def to_changeset(self, format: str = 'json') -> ChangeSet:
        """Convert load result to a ChangeSet."""
        return ChangeSet(
            data=self.data,
            checksum='',  # Will be calculated by ChangeSet
            format=format,
            source=self.source,
            timestamp=self.timestamp
        )


class Loader(ABC):
    """Abstract base class for configuration loaders."""
    
    def __init__(self, name: str):
        """Initialize loader.
        
        Args:
            name: Name of the loader
        """
        self.name = name
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    async def load(self, uri: str, **kwargs) -> LoadResult:
        """Load configuration from the given URI.
        
        Args:
            uri: URI to load configuration from
            **kwargs: Additional loader-specific options
            
        Returns:
            LoadResult containing the loaded configuration
        """
        pass
    
    @abstractmethod
    async def save(self, uri: str, data: Dict[str, Any], **kwargs) -> bool:
        """Save configuration to the given URI.
        
        Args:
            uri: URI to save configuration to
            data: Configuration data to save
            **kwargs: Additional loader-specific options
            
        Returns:
            True if save was successful, False otherwise
        """
        pass
    
    @abstractmethod
    def supports_uri(self, uri: str) -> bool:
        """Check if this loader supports the given URI.
        
        Args:
            uri: URI to check
            
        Returns:
            True if URI is supported, False otherwise
        """
        pass
    
    async def exists(self, uri: str, **kwargs) -> bool:
        """Check if configuration exists at the given URI.
        
        Args:
            uri: URI to check
            **kwargs: Additional loader-specific options
            
        Returns:
            True if configuration exists, False otherwise
        """
        try:
            await self.load(uri, **kwargs)
            return True
        except Exception:
            return False
    
    async def delete(self, uri: str, **kwargs) -> bool:
        """Delete configuration at the given URI.
        
        Args:
            uri: URI to delete
            **kwargs: Additional loader-specific options
            
        Returns:
            True if deletion was successful, False otherwise
        """
        # Default implementation - not all loaders support deletion
        return False
    
    async def list(self, uri: str, **kwargs) -> List[str]:
        """List available configurations under the given URI.
        
        Args:
            uri: Base URI to list from
            **kwargs: Additional loader-specific options
            
        Returns:
            List of available configuration URIs
        """
        # Default implementation - not all loaders support listing
        return []
    
    def string(self) -> str:
        """String representation of the loader."""
        return f"{self.__class__.__name__}(name={self.name})"
    
    def __str__(self) -> str:
        return self.string()
    
    def __repr__(self) -> str:
        return self.string()


class BaseLoader(Loader):
    """Base loader implementation with common functionality."""
    
    def __init__(
        self,
        name: str,
        timeout: float = 30.0,
        retry_count: int = 3,
        retry_delay: float = 1.0
    ):
        """Initialize base loader.
        
        Args:
            name: Name of the loader
            timeout: Timeout for operations in seconds
            retry_count: Number of retries for failed operations
            retry_delay: Delay between retries in seconds
        """
        super().__init__(name)
        self.timeout = timeout
        self.retry_count = retry_count
        self.retry_delay = retry_delay
    
    async def _with_timeout(self, coro, timeout: Optional[float] = None):
        """Execute coroutine with timeout."""
        timeout = timeout or self.timeout
        try:
            return await asyncio.wait_for(coro, timeout=timeout)
        except asyncio.TimeoutError:
            raise TimeoutError(f"Operation timed out after {timeout} seconds")
    
    async def _with_retry(self, coro, retry_count: Optional[int] = None, retry_delay: Optional[float] = None):
        """Execute coroutine with retry logic."""
        retry_count = retry_count or self.retry_count
        retry_delay = retry_delay or self.retry_delay
        
        last_exception = None
        
        for attempt in range(retry_count + 1):
            try:
                return await coro
            except Exception as e:
                last_exception = e
                
                if attempt < retry_count:
                    self.logger.warning(
                        f"Attempt {attempt + 1} failed: {e}. Retrying in {retry_delay} seconds..."
                    )
                    await asyncio.sleep(retry_delay)
                else:
                    self.logger.error(f"All {retry_count + 1} attempts failed. Last error: {e}")
        
        # Re-raise the last exception
        if last_exception:
            raise last_exception
    
    def _create_result(
        self,
        data: Dict[str, Any],
        source: str,
        errors: Optional[List[str]] = None,
        warnings: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> LoadResult:
        """Create a LoadResult with the given data."""
        return LoadResult(
            data=data,
            source=source,
            errors=errors or [],
            warnings=warnings or [],
            metadata=metadata or {}
        )
    
    def _handle_error(self, error: Exception, source: str) -> LoadResult:
        """Handle an error and return a LoadResult."""
        error_msg = str(error)
        self.logger.error(f"Error loading from {source}: {error_msg}")
        
        return LoadResult(
            data={},
            source=source,
            errors=[error_msg],
            metadata={'error_type': type(error).__name__}
        )


class MultiLoader(BaseLoader):
    """Loader that delegates to multiple other loaders."""
    
    def __init__(
        self,
        loaders: List[Loader],
        name: str = 'multi',
        strategy: str = 'first_success'  # 'first_success', 'merge_all', 'try_all'
    ):
        """Initialize multi-loader.
        
        Args:
            loaders: List of loaders to delegate to
            name: Name of the multi-loader
            strategy: Strategy for handling multiple loaders
        """
        super().__init__(name)
        self.loaders = loaders
        self.strategy = strategy.lower()
        
        if self.strategy not in {'first_success', 'merge_all', 'try_all'}:
            raise ValueError(f"Unknown strategy: {strategy}")
    
    def supports_uri(self, uri: str) -> bool:
        """Check if any loader supports the URI."""
        return any(loader.supports_uri(uri) for loader in self.loaders)
    
    async def load(self, uri: str, **kwargs) -> LoadResult:
        """Load using the configured strategy."""
        if self.strategy == 'first_success':
            return await self._load_first_success(uri, **kwargs)
        elif self.strategy == 'merge_all':
            return await self._load_merge_all(uri, **kwargs)
        elif self.strategy == 'try_all':
            return await self._load_try_all(uri, **kwargs)
        else:
            raise ValueError(f"Unknown strategy: {self.strategy}")
    
    async def _load_first_success(self, uri: str, **kwargs) -> LoadResult:
        """Load using first successful loader."""
        errors = []
        
        for loader in self.loaders:
            if not loader.supports_uri(uri):
                continue
            
            try:
                result = await loader.load(uri, **kwargs)
                if result.success:
                    return result
                else:
                    errors.extend(result.errors)
            except Exception as e:
                errors.append(f"{loader.name}: {str(e)}")
        
        return LoadResult(
            data={},
            source=uri,
            errors=errors or ["No loader could handle the URI"]
        )
    
    async def _load_merge_all(self, uri: str, **kwargs) -> LoadResult:
        """Load and merge results from all loaders."""
        results = []
        errors = []
        warnings = []
        
        for loader in self.loaders:
            if not loader.supports_uri(uri):
                continue
            
            try:
                result = await loader.load(uri, **kwargs)
                results.append(result)
                errors.extend(result.errors)
                warnings.extend(result.warnings)
            except Exception as e:
                errors.append(f"{loader.name}: {str(e)}")
        
        # Merge all successful results
        merged_data = {}
        for result in results:
            if result.success:
                merged_data.update(result.data)
        
        return LoadResult(
            data=merged_data,
            source=uri,
            errors=errors,
            warnings=warnings,
            metadata={'loader_count': len(results)}
        )
    
    async def _load_try_all(self, uri: str, **kwargs) -> LoadResult:
        """Try all loaders and return the best result."""
        results = []
        
        for loader in self.loaders:
            if not loader.supports_uri(uri):
                continue
            
            try:
                result = await loader.load(uri, **kwargs)
                results.append(result)
            except Exception as e:
                results.append(LoadResult(
                    data={},
                    source=uri,
                    errors=[f"{loader.name}: {str(e)}"]
                ))
        
        if not results:
            return LoadResult(
                data={},
                source=uri,
                errors=["No loader could handle the URI"]
            )
        
        # Return the result with the most data and fewest errors
        best_result = max(
            results,
            key=lambda r: (len(r.data), -len(r.errors))
        )
        
        return best_result
    
    async def save(self, uri: str, data: Dict[str, Any], **kwargs) -> bool:
        """Save using the first loader that supports the URI."""
        for loader in self.loaders:
            if loader.supports_uri(uri):
                try:
                    return await loader.save(uri, data, **kwargs)
                except Exception as e:
                    self.logger.warning(f"Save failed with {loader.name}: {e}")
                    continue
        
        return False
    
    def string(self) -> str:
        """String representation of multi-loader."""
        loader_names = [loader.name for loader in self.loaders]
        return f"MultiLoader(strategy={self.strategy}, loaders={loader_names})"


class ChainLoader(BaseLoader):
    """Loader that chains multiple loaders in sequence."""
    
    def __init__(self, loaders: List[Loader], name: str = 'chain'):
        """Initialize chain loader.
        
        Args:
            loaders: List of loaders to chain
            name: Name of the chain loader
        """
        super().__init__(name)
        self.loaders = loaders
    
    def supports_uri(self, uri: str) -> bool:
        """Check if any loader in the chain supports the URI."""
        return any(loader.supports_uri(uri) for loader in self.loaders)
    
    async def load(self, uri: str, **kwargs) -> LoadResult:
        """Load by trying loaders in sequence until one succeeds."""
        errors = []
        
        for loader in self.loaders:
            if not loader.supports_uri(uri):
                continue
            
            try:
                result = await loader.load(uri, **kwargs)
                if result.success:
                    return result
                else:
                    errors.extend(result.errors)
            except Exception as e:
                errors.append(f"{loader.name}: {str(e)}")
        
        return LoadResult(
            data={},
            source=uri,
            errors=errors or ["No loader in chain could handle the URI"]
        )
    
    async def save(self, uri: str, data: Dict[str, Any], **kwargs) -> bool:
        """Save using the first loader in the chain that supports the URI."""
        for loader in self.loaders:
            if loader.supports_uri(uri):
                return await loader.save(uri, data, **kwargs)
        
        return False
    
    def string(self) -> str:
        """String representation of chain loader."""
        loader_names = [loader.name for loader in self.loaders]
        return f"ChainLoader(loaders={loader_names})"