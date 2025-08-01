"""HTTP configuration loader for py-micro config."""

from typing import Any, Dict, List, Optional, Union
from urllib.parse import urlparse, parse_qs, urlencode
from datetime import datetime, timedelta
import json
import hashlib
from .loader import BaseLoader, LoadResult
from ..reader import get_reader, create_reader
from ..encoder import get_encoder, create_encoder

import aiohttp
import httpx


class HTTPLoader(BaseLoader):
    """HTTP/HTTPS configuration loader.
    
    This loader supports loading configuration from HTTP/HTTPS endpoints
    and optionally saving back to them.
    
    URI format: http(s)://host:port/path[?format=json&encoding=utf-8]
    Examples:
        - https://config.example.com/app/config.json
        - http://localhost:8080/config?format=yaml
        - https://api.example.com/v1/config?token=abc123
    """
    
    def __init__(
        self,
        name: str = 'http',
        client: str = 'auto',  # 'auto', 'aiohttp', 'httpx'
        default_format: str = 'json',
        default_encoding: str = 'utf-8',
        timeout: float = 30.0,
        retry_count: int = 3,
        retry_delay: float = 1.0,
        cache_ttl: Optional[float] = None,
        verify_ssl: bool = True,
        follow_redirects: bool = True,
        max_redirects: int = 10
    ):
        """Initialize HTTP loader.
        
        Args:
            name: Name of the loader
            client: HTTP client to use ('auto', 'aiohttp', 'httpx')
            default_format: Default response format if not specified
            default_encoding: Default text encoding
            timeout: Request timeout in seconds
            retry_count: Number of retries for failed requests
            retry_delay: Delay between retries in seconds
            cache_ttl: Cache TTL in seconds (None to disable caching)
            verify_ssl: Whether to verify SSL certificates
            follow_redirects: Whether to follow redirects
            max_redirects: Maximum number of redirects to follow
        """
        super().__init__(name, timeout, retry_count, retry_delay)
        self.client_type = client.lower()
        self.default_format = default_format
        self.default_encoding = default_encoding
        self.cache_ttl = cache_ttl
        self.verify_ssl = verify_ssl
        self.follow_redirects = follow_redirects
        self.max_redirects = max_redirects
        
        # Response cache
        self._cache: Dict[str, Dict[str, Any]] = {}
        
        # Set up HTTP client
        self._setup_client()
    
    def _setup_client(self) -> None:
        """Set up HTTP client based on configuration."""
        if self.client_type == 'auto':
            # Prefer aiohttp, then httpx
            if aiohttp is not None:
                self.client_type = 'aiohttp'
                self.client_lib = aiohttp
            elif httpx is not None:
                self.client_type = 'httpx'
                self.client_lib = httpx
            else:
                raise ImportError(
                    "No HTTP client available. Install with: pip install aiohttp or pip install httpx"
                )
        elif self.client_type == 'aiohttp':
            if aiohttp is None:
                raise ImportError("aiohttp not available. Install with: pip install aiohttp")
            self.client_lib = aiohttp
        elif self.client_type == 'httpx':
            if httpx is None:
                raise ImportError("httpx not available. Install with: pip install httpx")
            self.client_lib = httpx
        else:
            raise ValueError(f"Unknown HTTP client: {self.client_type}")
    
    def _parse_uri(self, uri: str) -> tuple[str, str, str, Dict[str, Any]]:
        """Parse HTTP URI into components.
        
        Args:
            uri: HTTP URI to parse
            
        Returns:
            Tuple of (url, format, encoding, options)
        """
        parsed = urlparse(uri)
        
        if parsed.scheme not in {'http', 'https'}:
            raise ValueError(f"Invalid scheme for HTTP loader: {parsed.scheme}")
        
        # Parse query parameters
        query_params = parse_qs(parsed.query) if parsed.query else {}
        
        # Extract format
        format_param = query_params.get('format', [None])[0]
        if format_param:
            format_name = format_param
            # Remove format from query params for the actual request
            query_params.pop('format', None)
        else:
            # Try to detect from URL path
            format_name = self._detect_format_from_url(uri)
        
        # Extract encoding
        encoding = query_params.get('encoding', [self.default_encoding])[0]
        query_params.pop('encoding', None)
        
        # Reconstruct URL without format/encoding params
        if query_params:
            # Flatten query params back to string
            query_string = urlencode(
                {k: v[0] if len(v) == 1 else v for k, v in query_params.items()},
                doseq=True
            )
            url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}?{query_string}"
        else:
            url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        
        # Extract other options from original query params
        options = {}
        for key, values in parse_qs(parsed.query).items():
            if key not in {'format', 'encoding'}:
                options[key] = values[0] if len(values) == 1 else values
        
        return url, format_name, encoding, options
    
    def _detect_format_from_url(self, url: str) -> str:
        """Detect format from URL path."""
        parsed = urlparse(url)
        path = parsed.path.lower()
        
        if path.endswith('.json'):
            return 'json'
        elif path.endswith(('.yaml', '.yml')):
            return 'yaml'
        elif path.endswith('.toml'):
            return 'toml'
        elif path.endswith(('.xml', '.rss', '.atom')):
            return 'xml'
        elif 'json' in path:
            return 'json'
        elif 'yaml' in path:
            return 'yaml'
        else:
            return self.default_format
    
    def _get_cache_key(self, url: str, headers: Optional[Dict[str, str]] = None) -> str:
        """Generate cache key for request."""
        key_data = f"{url}:{json.dumps(headers or {}, sort_keys=True)}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def _is_cache_valid(self, cache_entry: Dict[str, Any]) -> bool:
        """Check if cache entry is still valid."""
        if self.cache_ttl is None:
            return False
        
        cached_time = cache_entry.get('timestamp')
        if not cached_time:
            return False
        
        return (datetime.now() - cached_time).total_seconds() < self.cache_ttl
    
    async def _make_request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        data: Optional[bytes] = None
    ) -> tuple[bytes, int, Dict[str, str]]:
        """Make HTTP request using configured client."""
        headers = headers or {}
        
        if self.client_type == 'aiohttp':
            return await self._make_aiohttp_request(method, url, headers, data)
        elif self.client_type == 'httpx':
            return await self._make_httpx_request(method, url, headers, data)
        else:
            raise ValueError(f"Unsupported client type: {self.client_type}")
    
    async def _make_aiohttp_request(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        data: Optional[bytes]
    ) -> tuple[bytes, int, Dict[str, str]]:
        """Make request using aiohttp."""
        connector = aiohttp.TCPConnector(
            verify_ssl=self.verify_ssl,
            limit=100,
            limit_per_host=30
        )
        
        timeout = aiohttp.ClientTimeout(total=self.timeout)
        
        async with aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers=headers
        ) as session:
            async with session.request(
                method,
                url,
                data=data,
                allow_redirects=self.follow_redirects,
                max_redirects=self.max_redirects
            ) as response:
                response_data = await response.read()
                response_headers = dict(response.headers)
                return response_data, response.status, response_headers
    
    async def _make_httpx_request(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        data: Optional[bytes]
    ) -> tuple[bytes, int, Dict[str, str]]:
        """Make request using httpx."""
        async with httpx.AsyncClient(
            timeout=self.timeout,
            verify=self.verify_ssl,
            follow_redirects=self.follow_redirects,
            max_redirects=self.max_redirects
        ) as client:
            response = await client.request(
                method,
                url,
                headers=headers,
                content=data
            )
            return response.content, response.status_code, dict(response.headers)
    
    def supports_uri(self, uri: str) -> bool:
        """Check if URI is an HTTP/HTTPS URI."""
        try:
            parsed = urlparse(uri)
            return parsed.scheme in {'http', 'https'}
        except Exception:
            return False
    
    async def load(self, uri: str, **kwargs) -> LoadResult:
        """Load configuration from HTTP endpoint.
        
        Args:
            uri: HTTP URI to load from
            **kwargs: Additional options
                - headers: Additional HTTP headers
                - auth: Authentication tuple (username, password)
                - reader_options: Options to pass to the reader
                - use_cache: Whether to use cache (default: True)
                
        Returns:
            LoadResult with the configuration data
        """
        try:
            url, format_name, encoding, options = self._parse_uri(uri)
            
            # Prepare headers
            headers = kwargs.get('headers', {})
            if 'User-Agent' not in headers:
                headers['User-Agent'] = f'py-micro-config/{self.name}'
            
            # Handle authentication
            auth = kwargs.get('auth')
            if auth:
                import base64
                credentials = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
                headers['Authorization'] = f'Basic {credentials}'
            
            # Check cache
            use_cache = kwargs.get('use_cache', True)
            cache_key = self._get_cache_key(url, headers)
            
            if use_cache and cache_key in self._cache:
                cache_entry = self._cache[cache_key]
                if self._is_cache_valid(cache_entry):
                    self.logger.debug(f"Using cached response for {url}")
                    return cache_entry['result']
            
            # Make HTTP request with retry
            async def make_request():
                return await self._make_request('GET', url, headers)
            
            response_data, status_code, response_headers = await self._with_retry(
                make_request()
            )
            
            # Check status code
            if status_code >= 400:
                return self._handle_error(
                    Exception(f"HTTP {status_code}: {response_data.decode('utf-8', errors='ignore')[:200]}"),
                    uri
                )
            
            # Detect format from response headers if not specified
            if format_name == self.default_format:
                content_type = response_headers.get('content-type', '').lower()
                if 'json' in content_type:
                    format_name = 'json'
                elif 'yaml' in content_type:
                    format_name = 'yaml'
                elif 'toml' in content_type:
                    format_name = 'toml'
                elif 'xml' in content_type:
                    format_name = 'xml'
            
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
            
            # Parse response content
            read_result = await reader_instance.read(response_data, source=url)
            
            # Prepare metadata
            metadata = {
                'url': url,
                'format': format_name,
                'encoding': encoding,
                'status_code': status_code,
                'response_headers': response_headers,
                'content_length': len(response_data),
                'loader': self.name,
                'client': self.client_type,
                'type': 'http'
            }
            metadata.update(read_result.metadata)
            
            # Create result
            result = LoadResult(
                data=read_result.data,
                source=uri,
                errors=read_result.errors,
                warnings=read_result.warnings,
                metadata=metadata
            )
            
            # Cache result if successful
            if use_cache and result.success and self.cache_ttl is not None:
                self._cache[cache_key] = {
                    'result': result,
                    'timestamp': datetime.now()
                }
            
            return result
        
        except Exception as e:
            return self._handle_error(e, uri)
    
    async def save(self, uri: str, data: Dict[str, Any], **kwargs) -> bool:
        """Save configuration to HTTP endpoint.
        
        Args:
            uri: HTTP URI to save to
            data: Configuration data to save
            **kwargs: Additional options
                - method: HTTP method to use (default: 'PUT')
                - headers: Additional HTTP headers
                - auth: Authentication tuple (username, password)
                - encoder_options: Options to pass to the encoder
                
        Returns:
            True if save was successful, False otherwise
        """
        try:
            url, format_name, encoding, options = self._parse_uri(uri)
            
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
            
            # Prepare headers
            headers = kwargs.get('headers', {})
            if 'User-Agent' not in headers:
                headers['User-Agent'] = f'py-micro-config/{self.name}'
            if 'Content-Type' not in headers:
                content_type_map = {
                    'json': 'application/json',
                    'yaml': 'application/x-yaml',
                    'toml': 'application/toml',
                    'xml': 'application/xml'
                }
                headers['Content-Type'] = content_type_map.get(format_name, 'application/octet-stream')
            
            # Handle authentication
            auth = kwargs.get('auth')
            if auth:
                import base64
                credentials = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
                headers['Authorization'] = f'Basic {credentials}'
            
            # Make HTTP request
            method = kwargs.get('method', 'PUT')
            
            async def make_request():
                return await self._make_request(method, url, headers, encoded_data)
            
            response_data, status_code, response_headers = await self._with_retry(
                make_request()
            )
            
            # Check if save was successful
            success = 200 <= status_code < 300
            
            if success:
                self.logger.debug(f"Saved configuration to {url}")
                # Invalidate cache
                cache_key = self._get_cache_key(url)
                self._cache.pop(cache_key, None)
            else:
                self.logger.error(f"Failed to save to {url}: HTTP {status_code}")
            
            return success
        
        except Exception as e:
            self.logger.error(f"Failed to save to {uri}: {e}")
            return False
    
    async def exists(self, uri: str, **kwargs) -> bool:
        """Check if configuration exists at HTTP endpoint."""
        try:
            url, _, _, _ = self._parse_uri(uri)
            
            # Prepare headers
            headers = kwargs.get('headers', {})
            if 'User-Agent' not in headers:
                headers['User-Agent'] = f'py-micro-config/{self.name}'
            
            # Handle authentication
            auth = kwargs.get('auth')
            if auth:
                import base64
                credentials = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
                headers['Authorization'] = f'Basic {credentials}'
            
            # Make HEAD request
            response_data, status_code, response_headers = await self._make_request(
                'HEAD', url, headers
            )
            
            return 200 <= status_code < 300
        
        except Exception:
            return False
    
    def clear_cache(self) -> None:
        """Clear response cache."""
        self._cache.clear()
        self.logger.debug("Cleared HTTP response cache")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        total_entries = len(self._cache)
        valid_entries = sum(
            1 for entry in self._cache.values()
            if self._is_cache_valid(entry)
        )
        
        return {
            'total_entries': total_entries,
            'valid_entries': valid_entries,
            'expired_entries': total_entries - valid_entries,
            'cache_ttl': self.cache_ttl
        }
    
    def string(self) -> str:
        """String representation of HTTP loader."""
        features = []
        if self.cache_ttl is not None:
            features.append(f'cache={self.cache_ttl}s')
        if not self.verify_ssl:
            features.append('no_ssl_verify')
        if self.follow_redirects:
            features.append('redirects')
        
        feature_str = f" ({', '.join(features)})" if features else ""
        return f"HTTPLoader(client={self.client_type}, format={self.default_format}{feature_str})"