import os
import time
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from threading import RLock
from .store import Store, Record, ErrNotFound
from .options import (
    Option, Options, ReadOption, ReadOptions, WriteOption, WriteOptions,
    DeleteOption, DeleteOptions, ListOption, ListOptions
)


def new_memory_store(*opts: Option) -> Store:
    """NewMemoryStore returns a memory store"""
    s = MemoryStore()
    s.init(*opts)
    return s


class _StoreRecord:
    """Internal store record with expiration tracking"""
    
    def __init__(self, key: str, value: bytes, metadata: Dict[str, Any], expires_at: Optional[datetime] = None):
        self.key = key
        self.value = value if value else b""
        self.metadata = metadata.copy() if metadata else {}
        self.expires_at = expires_at


class MemoryStore(Store):
    """In-memory store implementation"""
    
    def __init__(self):
        self._options = Options()
        self._options.database = "micro"
        self._options.table = "micro"
        self._store: Dict[str, _StoreRecord] = {}
        self._lock = RLock()
    
    def _key(self, prefix: str, key: str) -> str:
        """Generate full key with prefix"""
        return os.path.join(prefix, key).replace('\\', '/')
    
    def _prefix(self, database: str, table: str) -> str:
        """Generate prefix from database and table"""
        if not database:
            database = self._options.database
        if not table:
            table = self._options.table
        return os.path.join(database, table).replace('\\', '/')
    
    def _get(self, prefix: str, key: str) -> Record:
        """Get a record from the store"""
        full_key = self._key(prefix, key)
        
        with self._lock:
            stored_record = self._store.get(full_key)
            if stored_record is None:
                raise ErrNotFound
            
            # Check if record has expired
            if stored_record.expires_at and datetime.now() >= stored_record.expires_at:
                del self._store[full_key]
                raise ErrNotFound
            
            # Copy the record on the way out
            new_record = Record()
            new_record.key = stored_record.key
            new_record.value = stored_record.value
            new_record.metadata = stored_record.metadata.copy()
            
            # Check if we need to set the expiry
            if stored_record.expires_at:
                new_record.expiry = stored_record.expires_at - datetime.now()
                # If expiry is negative or zero, the record has expired
                if new_record.expiry.total_seconds() <= 0:
                    del self._store[full_key]
                    raise ErrNotFound
            
            return new_record
    
    def _set(self, prefix: str, r: Record) -> None:
        """Set a record in the store"""
        full_key = self._key(prefix, r.key)
        
        # Copy the incoming record and convert expiry to hard timestamp
        stored_record = _StoreRecord(
            key=r.key,
            value=r.value,
            metadata=r.metadata
        )
        
        # Set the expiry
        if r.expiry and r.expiry.total_seconds() > 0:
            stored_record.expires_at = datetime.now() + r.expiry
        
        with self._lock:
            self._store[full_key] = stored_record
    
    def _delete(self, prefix: str, key: str) -> None:
        """Delete a record from the store"""
        full_key = self._key(prefix, key)
        with self._lock:
            self._store.pop(full_key, None)
    
    def _list(self, prefix: str, limit: int, offset: int) -> List[str]:
        """List keys with prefix"""
        prefix_with_slash = prefix + "/"
        found_keys = []
        
        with self._lock:
            for k in self._store.keys():
                if k.startswith(prefix_with_slash):
                    # Remove prefix and add to found keys
                    key_without_prefix = k[len(prefix_with_slash):]
                    found_keys.append(key_without_prefix)
        
        # Sort keys for consistent ordering
        found_keys.sort()
        
        # Apply pagination
        if limit > 0 or offset > 0:
            end_idx = len(found_keys)
            if limit > 0:
                end_idx = min(offset + limit, len(found_keys))
            return found_keys[offset:end_idx]
        
        return found_keys
    
    def close(self) -> None:
        """Close the store"""
        with self._lock:
            self._store.clear()
    
    def init(self, *opts: Option) -> None:
        """Initialize the store with options"""
        for opt in opts:
            opt(self._options)
    
    def string(self) -> str:
        """Return store type string"""
        return "memory"
    
    def read(self, key: str, *opts: ReadOption) -> List[Record]:
        """Read records from the store"""
        read_opts = ReadOptions()
        for opt in opts:
            opt(read_opts)
        
        prefix = self._prefix(read_opts.database, read_opts.table)
        keys = []
        
        # Handle Prefix / suffix
        if read_opts.prefix or read_opts.suffix:
            all_keys = self._list(prefix, 0, 0)
            
            # Apply limit and offset to the key list first
            if read_opts.limit > 0 or read_opts.offset > 0:
                end_idx = len(all_keys)
                if read_opts.limit > 0:
                    end_idx = min(read_opts.offset + read_opts.limit, len(all_keys))
                all_keys = all_keys[read_opts.offset:end_idx]
            
            # Filter by prefix/suffix
            for k in all_keys:
                if read_opts.prefix and not k.startswith(key):
                    continue
                if read_opts.suffix and not k.endswith(key):
                    continue
                keys.append(k)
        else:
            keys = [key]
        
        results = []
        for k in keys:
            try:
                r = self._get(prefix, k)
                results.append(r)
            except Exception:
                # If we can't get the record, skip it
                continue
        
        return results
    
    def write(self, r: Record, *opts: WriteOption) -> None:
        """Write a record to the store"""
        write_opts = WriteOptions()
        for opt in opts:
            opt(write_opts)
        
        prefix = self._prefix(write_opts.database, write_opts.table)
        
        if opts:
            # Copy the record before applying options, or the incoming record will be mutated
            new_record = Record(
                key=r.key,
                value=r.value if r.value else b"",
                metadata=r.metadata.copy() if r.metadata else {},
                expiry=r.expiry
            )
            
            # Apply write options
            if write_opts.expiry:
                new_record.expiry = write_opts.expiry - datetime.now()
            if write_opts.ttl:
                new_record.expiry = write_opts.ttl
            
            self._set(prefix, new_record)
        else:
            # Set directly
            self._set(prefix, r)
    
    def delete(self, key: str, *opts: DeleteOption) -> None:
        """Delete a record from the store"""
        delete_opts = DeleteOptions()
        for opt in opts:
            opt(delete_opts)
        
        prefix = self._prefix(delete_opts.database, delete_opts.table)
        self._delete(prefix, key)
    
    def options(self) -> Options:
        """Get store options"""
        return self._options
    
    def list(self, *opts: ListOption) -> List[str]:
        """List keys from the store"""
        list_opts = ListOptions()
        for opt in opts:
            opt(list_opts)
        
        prefix = self._prefix(list_opts.database, list_opts.table)
        keys = self._list(prefix, list_opts.limit, list_opts.offset)
        
        # Apply prefix filter
        if list_opts.prefix:
            keys = [k for k in keys if k.startswith(list_opts.prefix)]
        
        # Apply suffix filter
        if list_opts.suffix:
            keys = [k for k in keys if k.endswith(list_opts.suffix)]
        
        return keys