import os
import json
import sqlite3
import time
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from threading import RLock
from pathlib import Path
from .store import Store, Record, ErrNotFound
from .options import (
    Option, Options, ReadOption, ReadOptions, WriteOption, WriteOptions,
    DeleteOption, DeleteOptions, ListOption, ListOptions
)


# Default constants
HOME_DIR = os.path.expanduser("~")
DEFAULT_DATABASE = "micro"
DEFAULT_TABLE = "micro"
DEFAULT_DIR = os.path.join(HOME_DIR, "micro", "store")
DATA_TABLE = "data"


def new_file_store(*opts: Option) -> Store:
    """NewFileStore returns a file store"""
    s = FileStore()
    s.init(*opts)
    return s


class _FileRecord:
    """Internal file record structure"""
    
    def __init__(self, key: str, value: bytes, metadata: Dict[str, Any], expires_at: Optional[datetime] = None):
        self.key = key
        self.value = value
        self.metadata = metadata
        self.expires_at = expires_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "key": self.key,
            "value": self.value.hex() if self.value else "",
            "metadata": self.metadata,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> '_FileRecord':
        """Create from dictionary"""
        expires_at = None
        if data.get("expires_at"):
            expires_at = datetime.fromisoformat(data["expires_at"])
        
        value = bytes.fromhex(data["value"]) if data.get("value") else b""
        
        return cls(
            key=data["key"],
            value=value,
            metadata=data.get("metadata", {}),
            expires_at=expires_at
        )


class _FileHandle:
    """File handle for database connection"""
    
    def __init__(self, key: str, db_path: str):
        self.key = key
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None
        self._lock = RLock()
    
    def get_connection(self) -> sqlite3.Connection:
        """Get database connection"""
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.execute(f'''
                CREATE TABLE IF NOT EXISTS {DATA_TABLE} (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            ''')
            self._conn.commit()
        return self._conn
    
    def close(self):
        """Close database connection"""
        if self._conn:
            self._conn.close()
            self._conn = None


class FileStore(Store):
    """File-based store implementation using SQLite"""
    
    def __init__(self):
        self._options = Options()
        self._dir = ""
        self._handles: Dict[str, _FileHandle] = {}
        self._lock = RLock()
    
    def _key(self, database: str, table: str) -> str:
        """Generate key from database and table"""
        return f"{database}:{table}"
    
    def _delete(self, fd: _FileHandle, key: str) -> None:
        """Delete a record from the database"""
        with fd._lock:
            conn = fd.get_connection()
            conn.execute(f"DELETE FROM {DATA_TABLE} WHERE key = ?", (key,))
            conn.commit()
    
    def _init(self, *opts: Option) -> None:
        """Initialize store with options"""
        for opt in opts:
            opt(self._options)
        
        if not self._options.database:
            self._options.database = DEFAULT_DATABASE
        
        if not self._options.table:
            self._options.table = DEFAULT_TABLE
        
        # Check for directory option in context
        if self._options.context and hasattr(self._options.context, 'get'):
            dir_val = self._options.context.get('dir')
            if dir_val:
                self._dir = dir_val
        
        # Create default directory
        if not self._dir:
            self._dir = DEFAULT_DIR
        
        # Create the directory
        os.makedirs(self._dir, mode=0o700, exist_ok=True)
    
    def _get_db(self, database: str, table: str) -> _FileHandle:
        """Get database handle"""
        if not database:
            database = self._options.database
        if not table:
            table = self._options.table
        
        k = self._key(database, table)
        
        with self._lock:
            if k in self._handles:
                return self._handles[k]
            
            # Create directory
            db_dir = os.path.join(self._dir, database)
            os.makedirs(db_dir, mode=0o700, exist_ok=True)
            
            # Database path
            db_path = os.path.join(db_dir, f"{table}.db")
            
            # Create new database handle
            fd = _FileHandle(k, db_path)
            self._handles[k] = fd
            
            return fd
    
    def _list(self, fd: _FileHandle, limit: int, offset: int) -> List[str]:
        """List keys from database"""
        all_items = []
        
        with fd._lock:
            conn = fd.get_connection()
            cursor = conn.execute(f"SELECT key, value FROM {DATA_TABLE}")
            
            for row in cursor:
                key, value_json = row
                try:
                    stored_record_dict = json.loads(value_json)
                    stored_record = _FileRecord.from_dict(stored_record_dict)
                    
                    # Check expiration
                    if stored_record.expires_at and stored_record.expires_at < datetime.now():
                        continue
                    
                    all_items.append(key)
                except (json.JSONDecodeError, KeyError):
                    continue
        
        # Sort for consistent ordering
        all_items.sort()
        
        # Apply pagination
        if limit > 0 or offset > 0:
            end_idx = len(all_items)
            if limit > 0:
                end_idx = min(offset + limit, len(all_items))
            return all_items[offset:end_idx]
        
        return all_items
    
    def _get(self, fd: _FileHandle, key: str) -> Record:
        """Get a record from the database"""
        with fd._lock:
            conn = fd.get_connection()
            cursor = conn.execute(f"SELECT value FROM {DATA_TABLE} WHERE key = ?", (key,))
            row = cursor.fetchone()
            
            if row is None:
                raise ErrNotFound
            
            value_json = row[0]
            try:
                stored_record_dict = json.loads(value_json)
                stored_record = _FileRecord.from_dict(stored_record_dict)
            except (json.JSONDecodeError, KeyError):
                raise ErrNotFound
            
            # Check expiration
            if stored_record.expires_at and stored_record.expires_at < datetime.now():
                raise ErrNotFound
            
            # Create new record
            new_record = Record()
            new_record.key = stored_record.key
            new_record.value = stored_record.value[:] if stored_record.value else b""
            new_record.metadata = stored_record.metadata.copy() if stored_record.metadata else {}
            
            if stored_record.expires_at:
                new_record.expiry = stored_record.expires_at - datetime.now()
                # If expiry is negative or zero, the record has expired
                if new_record.expiry.total_seconds() <= 0:
                    raise ErrNotFound
            
            return new_record
    
    def _set(self, fd: _FileHandle, r: Record) -> None:
        """Set a record in the database"""
        # Copy the incoming record and convert expiry to hard timestamp
        item = _FileRecord(
            key=r.key,
            value=r.value[:] if r.value else b"",
            metadata=r.metadata.copy() if r.metadata else {}
        )
        
        if r.expiry and r.expiry.total_seconds() > 0:
            item.expires_at = datetime.now() + r.expiry
        
        # Marshal the data
        data = json.dumps(item.to_dict())
        
        with fd._lock:
            conn = fd.get_connection()
            conn.execute(
                f"INSERT OR REPLACE INTO {DATA_TABLE} (key, value) VALUES (?, ?)",
                (r.key, data)
            )
            conn.commit()
    
    def close(self) -> None:
        """Close the store"""
        with self._lock:
            for fd in self._handles.values():
                fd.close()
            self._handles.clear()
    
    def init(self, *opts: Option) -> None:
        """Initialize the store with options"""
        self._init(*opts)
    
    def delete(self, key: str, *opts: DeleteOption) -> None:
        """Delete a record from the store"""
        delete_opts = DeleteOptions()
        for opt in opts:
            opt(delete_opts)
        
        fd = self._get_db(delete_opts.database, delete_opts.table)
        self._delete(fd, key)
    
    def read(self, key: str, *opts: ReadOption) -> List[Record]:
        """Read records from the store"""
        read_opts = ReadOptions()
        for opt in opts:
            opt(read_opts)
        
        fd = self._get_db(read_opts.database, read_opts.table)
        keys = []
        
        # Handle Prefix / suffix
        if read_opts.prefix or read_opts.suffix:
            # List the keys
            k = self._list(fd, read_opts.limit, read_opts.offset)
            
            # Check for prefix and suffix
            for v in k:
                if read_opts.prefix and not v.startswith(key):
                    continue
                if read_opts.suffix and not v.endswith(key):
                    continue
                keys.append(v)
        else:
            keys = [key]
        
        results = []
        for k in keys:
            try:
                r = self._get(fd, k)
                results.append(r)
            except Exception:
                # If we can't get the record, return what we have so far
                break
        
        return results
    
    def write(self, r: Record, *opts: WriteOption) -> None:
        """Write a record to the store"""
        write_opts = WriteOptions()
        for opt in opts:
            opt(write_opts)
        
        fd = self._get_db(write_opts.database, write_opts.table)
        
        if opts:
            # Copy the record before applying options, or the incoming record will be mutated
            new_record = Record(
                key=r.key,
                value=r.value[:] if r.value else b"",
                metadata=r.metadata.copy() if r.metadata else {},
                expiry=r.expiry
            )
            
            if write_opts.expiry:
                new_record.expiry = write_opts.expiry - datetime.now()
            if write_opts.ttl:
                new_record.expiry = write_opts.ttl
            
            self._set(fd, new_record)
        else:
            self._set(fd, r)
    
    def options(self) -> Options:
        """Get store options"""
        return self._options
    
    def list(self, *opts: ListOption) -> List[str]:
        """List keys from the store"""
        list_opts = ListOptions()
        for opt in opts:
            opt(list_opts)
        
        fd = self._get_db(list_opts.database, list_opts.table)
        
        # Get all keys
        all_keys = self._list(fd, list_opts.limit, list_opts.offset)
        
        # Apply prefix filter
        if list_opts.prefix:
            all_keys = [k for k in all_keys if k.startswith(list_opts.prefix)]
        
        # Apply suffix filter
        if list_opts.suffix:
            all_keys = [k for k in all_keys if k.endswith(list_opts.suffix)]
        
        return all_keys
    
    def string(self) -> str:
        """Return store type string"""
        return "file"


# Directory option for file store
def dir_option(dir_path: str) -> Option:
    """DirOption is a file store Option to set the directory for the file"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['dir'] = dir_path
    return _option