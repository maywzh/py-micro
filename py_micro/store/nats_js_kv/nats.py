import json
import time
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from threading import RLock

import nats
from nats.js import JetStreamContext
from nats.js.kv import KeyValue

from ..store import Store, Record, ErrNotFound
from ..options import (
    Option, Options, ReadOption, ReadOptions, WriteOption, WriteOptions,
    DeleteOption, DeleteOptions, ListOption, ListOptions
)
from ...logger import get_logger
from .keys import Key, encode, decode, get_key, trim_key


# Error constants
class ErrBucketNotFound(Exception):
    """Bucket (database) not found"""
    pass


class KeyValueEnvelope:
    """Data structure stored in the key value store"""
    
    def __init__(self, key: str = "", data: bytes = b"", metadata: Optional[Dict[str, Any]] = None):
        self.key = key
        self.data = data
        self.metadata = metadata or {}
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "data": self.data.decode('utf-8') if isinstance(self.data, bytes) else self.data,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'KeyValueEnvelope':
        envelope = cls()
        envelope.key = data.get("key", "")
        envelope.data = data.get("data", "").encode('utf-8') if isinstance(data.get("data"), str) else data.get("data", b"")
        envelope.metadata = data.get("metadata", {})
        return envelope


def new_nats_js_kv_store(*opts: Option) -> Store:
    """NewStore will create a new NATS JetStream Key-Value Store"""
    s = NATSJSKVStore()
    # Note: init is async, should be called separately
    return s


class NATSJSKVStore(Store):
    """NATS JetStream Key-Value store implementation"""
    
    def __init__(self):
        
        self._options = Options()
        # Set default context for NATS-specific options
        self._options.context = {
            'nodes': ["nats://localhost:4222"],
            'database': "default",
            'table': ""
        }
        
        self._encoding = "json"
        self._ttl = timedelta(0)
        self._storage_type = "file"  # file or memory
        self._description = "KeyValue storage administered by py-micro store plugin"
        
        self._conn = None
        self._js = None
        self._buckets: Dict[str, Any] = {}  # KeyValue buckets cache
        self._lock = RLock()
        self._logger = get_logger()
        self._initialized = False
    
    async def init(self, *opts: Option) -> None:
        """Initialize the store with options"""
        self._set_options(*opts)
        await self._init_conn()
    
    def _set_options(self, *opts: Option) -> None:
        """Set store options"""
        for opt in opts:
            opt(self._options)
        
        # Extract NATS-specific options from context
        if self._options.context:
            self._encoding = self._options.context.get('nats_encoding', self._encoding)
            ttl_seconds = self._options.context.get('nats_ttl_seconds', 0)
            if ttl_seconds > 0:
                self._ttl = timedelta(seconds=ttl_seconds)
            self._storage_type = self._options.context.get('nats_storage_type', self._storage_type)
            self._description = self._options.context.get('nats_description', self._description)
    
    def options(self) -> Options:
        """Get store options"""
        return self._options
    
    async def _init_conn(self) -> None:
        """Initialize NATS connection"""
        if self._initialized:
            return
        
        try:
            # Connect to NATS servers
            context = self._options.context or {}
            servers = context.get('nodes', ["nats://localhost:4222"])
            if not servers:
                servers = ["nats://localhost:4222"]
            
            # Use the nats module's connect function
            self._conn = await nats.connect(servers=servers)
            self._js = self._conn.jetstream()
            
            self._initialized = True
            # Log connection success (logger methods may not be available)
            print(f"Connected to NATS servers: {servers}")
            
        except Exception as e:
            # Log connection error (logger methods may not be available)
            print(f"Failed to connect to NATS Server: {e}")
            raise RuntimeError(f"Failed to connect to NATS Server: {e}")
    
    def _has_conn(self) -> bool:
        """Check if connection is established"""
        return self._conn is not None and not self._conn.is_closed
    
    async def _must_get_bucket_by_name(self, name: str) -> Any:
        """Get bucket by name, create if not exists"""
        if not self._has_conn():
            raise RuntimeError("NATS connection not established")
        
        with self._lock:
            if name in self._buckets:
                return self._buckets[name]
        
        try:
            # Try to get existing bucket
            if self._js is None:
                raise RuntimeError("JetStream not initialized")
            kv = await self._js.key_value(name)
        except Exception:
            # Create new bucket if it doesn't exist
            try:
                if self._js is None:
                    raise RuntimeError("JetStream not initialized")
                kv = await self._js.create_key_value(
                    bucket=name,
                    description=self._description,
                    storage=self._storage_type,
                    ttl=self._ttl.total_seconds() if self._ttl.total_seconds() > 0 else None
                )
            except Exception as e:
                raise ErrBucketNotFound(f"Failed to create bucket {name}: {e}")
        
        with self._lock:
            self._buckets[name] = kv
        
        return kv
    
    async def _get_record(self, bucket: Any, key: str) -> tuple[Optional[Record], bool]:
        """Get record from bucket"""
        try:
            entry = await bucket.get(key)
            if entry is None:
                return None, False
            
            # Decode the envelope
            try:
                envelope_data = json.loads(entry.value.decode('utf-8'))
                envelope = KeyValueEnvelope.from_dict(envelope_data)
            except (json.JSONDecodeError, UnicodeDecodeError):
                # Fallback: treat as raw data
                envelope = KeyValueEnvelope(key=key, data=entry.value)
            
            record = Record()
            record.key = envelope.key or key
            record.value = envelope.data
            record.metadata = envelope.metadata
            
            # Set expiry if available
            if hasattr(entry, 'created') and self._ttl.total_seconds() > 0:
                created_time = datetime.fromtimestamp(entry.created / 1_000_000_000)  # Convert from nanoseconds
                expiry_time = created_time + self._ttl
                if expiry_time > datetime.now():
                    record.expiry = expiry_time - datetime.now()
                else:
                    # Record has expired
                    return None, False
            
            return record, True
            
        except Exception as e:
            if "not found" in str(e).lower():
                return None, False
            raise e
    
    def nats_key(self, table: str, microkey: str) -> str:
        """NatsKey is a convenience function to create a key for the nats kv store."""
        return self.new_key(table, microkey, "").nats_key()
    
    def micro_key(self, table: str, natskey: str) -> str:
        """MicroKey is a convenience function to create a key for the micro interface."""
        return self.new_key(table, "", natskey).micro_key()
    
    def micro_key_filter(self, table: str, natskey: str, prefix: str, suffix: str) -> tuple[str, bool]:
        """MicroKeyFilter is a convenience function to create a key for the micro interface.
        It returns False if the key does not match the table, prefix or suffix.
        """
        k = self.new_key(table, "", natskey)
        return k.micro_key(), k.check(table, prefix, suffix)
    
    def new_key(self, table: str, plain: str, encoded: str) -> Key:
        """NewKey creates a new key. Either plain or encoded must be set."""
        k = Key(plain=plain, encoded=encoded)
        
        if k.plain:
            k.full = get_key(k.plain, table)
            k.encoded = encode(k.full, self._encoding)
        elif k.encoded:
            k.full = decode(k.encoded, self._encoding)
            k.plain = trim_key(k.full, table)
        
        return k
    
    async def read(self, key: str, *opts: ReadOption) -> List[Record]:
        """Read records with keys"""
        read_opts = ReadOptions()
        for opt in opts:
            opt(read_opts)
        
        if not self._has_conn():
            await self._init_conn()
        
        database = read_opts.database or self._options.database or "default"
        table = read_opts.table or self._options.table
        
        bucket = await self._must_get_bucket_by_name(database)
        
        # Handle prefix/suffix matching
        if read_opts.prefix or read_opts.suffix:
            # Convert boolean flags to string prefixes/suffixes
            prefix_val = "" if not read_opts.prefix else (key if isinstance(read_opts.prefix, bool) else str(read_opts.prefix))
            suffix_val = "" if not read_opts.suffix else (key if isinstance(read_opts.suffix, bool) else str(read_opts.suffix))
            keys = await self._get_keys(bucket, table or "", prefix_val, suffix_val)
            
            records = []
            for k in keys:
                full_key = f"{table}:{k}" if table else k
                record, found = await self._get_record(bucket, full_key)
                if found and record:
                    records.append(record)
            
            # Apply limit and offset
            if read_opts.limit > 0 or read_opts.offset > 0:
                start = read_opts.offset
                end = start + read_opts.limit if read_opts.limit > 0 else len(records)
                records = records[start:end]
            
            return records
        else:
            # Exact key match
            full_key = f"{table}:{key}" if table else key
            record, found = await self._get_record(bucket, full_key)
            if not found:
                raise ErrNotFound
            return [record] if record else []
    
    async def write(self, r: Record, *opts: WriteOption) -> None:
        """Write records"""
        write_opts = WriteOptions()
        for opt in opts:
            opt(write_opts)
        
        if not self._has_conn():
            await self._init_conn()
        
        database = write_opts.database or self._options.database or "default"
        table = write_opts.table or self._options.table
        
        bucket = await self._must_get_bucket_by_name(database)
        
        # Create envelope
        envelope = KeyValueEnvelope(
            key=r.key,
            data=r.value if isinstance(r.value, bytes) else r.value.encode('utf-8') if r.value else b'',
            metadata=r.metadata or {}
        )
        
        # Serialize envelope
        envelope_json = json.dumps(envelope.to_dict()).encode('utf-8')
        
        # Store in bucket
        full_key = f"{table}:{r.key}" if table else r.key
        
        try:
            await bucket.put(full_key, envelope_json)
        except Exception as e:
            # Log write error (logger methods may not be available)
            print(f"Error writing record {r.key}: {e}")
            raise RuntimeError(f"Couldn't write record {r.key}: {e}")
    
    async def delete(self, key: str, *opts: DeleteOption) -> None:
        """Delete records with keys"""
        delete_opts = DeleteOptions()
        for opt in opts:
            opt(delete_opts)
        
        if not self._has_conn():
            await self._init_conn()
        
        database = delete_opts.database or self._options.database or "default"
        table = delete_opts.table or self._options.table
        
        bucket = await self._must_get_bucket_by_name(database)
        
        full_key = f"{table}:{key}" if table else key
        
        try:
            await bucket.delete(full_key)
        except Exception as e:
            if "not found" not in str(e).lower():
                # Log delete error (logger methods may not be available)
                print(f"Error deleting record {key}: {e}")
                raise
    
    async def list(self, *opts: ListOption) -> List[str]:
        """List all the known records"""
        list_opts = ListOptions()
        for opt in opts:
            opt(list_opts)
        
        if not self._has_conn():
            await self._init_conn()
        
        database = list_opts.database or self._options.database or "default"
        table = list_opts.table or self._options.table
        
        bucket = await self._must_get_bucket_by_name(database)
        
        keys = await self._get_keys(bucket, table, 
                                  list_opts.prefix or "", 
                                  list_opts.suffix or "")
        
        # Apply limit and offset
        if list_opts.limit > 0 or list_opts.offset > 0:
            start = list_opts.offset
            end = start + list_opts.limit if list_opts.limit > 0 else len(keys)
            keys = keys[start:end]
        
        return keys
    
    async def _get_keys(self, bucket: Any, table: str, prefix: str, suffix: str) -> List[str]:
        """Get keys from bucket with filtering"""
        try:
            # Get all keys from bucket
            keys = await bucket.keys()
            
            # Filter by table prefix if specified
            if table:
                table_prefix = f"{table}:"
                keys = [k for k in keys if k.startswith(table_prefix)]
                # Remove table prefix from keys
                keys = [k[len(table_prefix):] for k in keys]
            
            # Apply prefix filter
            if prefix:
                keys = [k for k in keys if k.startswith(prefix)]
            
            # Apply suffix filter
            if suffix:
                keys = [k for k in keys if k.endswith(suffix)]
            
            return sorted(keys)
            
        except Exception as e:
            # Log list error (logger methods may not be available)
            print(f"Error getting keys: {e}")
            return []
    
    async def close(self) -> None:
        """Close the store"""
        if self._conn and not self._conn.is_closed:
            await self._conn.close()
        self._conn = None
        self._js = None
        self._buckets.clear()
        self._initialized = False
    
    def string(self) -> str:
        """Return store type string"""
        return "nats-js-kv"


# Context options for NATS JetStream KV store
def nats_encoding_option(encoding: str) -> Option:
    """Set NATS encoding"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['nats_encoding'] = encoding
    return _option


def nats_ttl_option(ttl_seconds: int) -> Option:
    """Set NATS TTL in seconds"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['nats_ttl_seconds'] = ttl_seconds
    return _option


def nats_storage_type_option(storage_type: str) -> Option:
    """Set NATS storage type (file or memory)"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['nats_storage_type'] = storage_type
    return _option


def nats_description_option(description: str) -> Option:
    """Set NATS bucket description"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['nats_description'] = description
    return _option