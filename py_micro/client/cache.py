"""Client cache implementation for py-micro."""

import json
import hashlib
from typing import Any, Dict, Optional
from datetime import timedelta

from cacheout import Cache as CacheoutCache

from ..metadata import metadata
from ..transport.headers import headers


def new_cache() -> "Cache":
    """Return an initialized cache."""
    return Cache()


class Cache:
    """Cache for responses."""

    def __init__(self) -> None:
        """Initialize cache."""
        # No expiration, cleanup every 30 seconds
        self.cache = CacheoutCache(default_ttl=None, ttl=30)

    def get(self, ctx, req) -> tuple[Any, bool]:
        """Get a response from the cache.
        
        Args:
            ctx: Context
            req: Request
            
        Returns:
            tuple: (value, found)
        """
        value = self.cache.get(self._key(ctx, req))
        return value, value is not None

    def set(self, ctx, req, rsp: Any, expiry: timedelta) -> None:
        """Set a response in the cache.
        
        Args:
            ctx: Context
            req: Request
            rsp: Response to cache
            expiry: Expiration duration
        """
        ttl = expiry.total_seconds() if expiry else None
        self.cache.set(self._key(ctx, req), rsp, ttl=ttl)

    def list(self) -> Dict[str, str]:
        """List the key value pairs in the cache.
        
        Returns:
            Dict mapping keys to JSON-serialized values
        """
        items = dict(self.cache.items())
        rsp = {}
        
        for k, v in items.items():
            try:
                rsp[k] = json.dumps(v)
            except (TypeError, ValueError):
                rsp[k] = str(v)
                
        return rsp

    def _key(self, ctx, req) -> str:
        """Return a hash for the context and request.
        
        Args:
            ctx: Context
            req: Request
            
        Returns:
            str: Hash key
        """
        ns = metadata.get(ctx, headers.NAMESPACE) or ""
        
        data = {
            "namespace": ns,
            "request": {
                "service": req.service(),
                "endpoint": req.endpoint(),
                "method": req.method(),
                "body": req.body(),
            },
        }
        
        bytes_data = json.dumps(data, sort_keys=True).encode("utf-8")
        h = hashlib.sha256(bytes_data)
        return h.hexdigest()[:16]  # Use first 16 chars like fnv64