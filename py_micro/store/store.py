# Package store is an interface for distributed data storage.
# The design document is located at https://github.com/micro/development/blob/master/design/store.md

import json
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, timedelta
from .options import Option, ReadOption, WriteOption, DeleteOption, ListOption, Options


class StoreError(Exception):
    """Store related errors"""
    pass


class NotFoundError(StoreError):
    """Error returned when a key doesn't exist"""
    pass


# ErrNotFound is returned when a key doesn't exist.
ErrNotFound = NotFoundError("not found")


class Record:
    """Record is an item stored or retrieved from a Store"""
    
    def __init__(self, key: str = "", value: bytes = b"", 
                 metadata: Optional[Dict[str, Any]] = None, 
                 expiry: Optional[timedelta] = None):
        # Any associated metadata for indexing
        self.metadata = metadata or {}
        # The key to store the record
        self.key = key
        # The value within the record
        self.value = value
        # Time to expire a record: TODO: change to timestamp
        self.expiry = expiry
    
    def encode(self, v: Any) -> None:
        """Encode will marshal any type into the byte Value field"""
        try:
            self.value = json.dumps(v).encode('utf-8')
        except (TypeError, ValueError) as e:
            raise StoreError(f"Failed to encode value: {e}")
    
    def decode(self, v_type: type = dict) -> Any:
        """Decode is a convenience helper for decoding records"""
        try:
            decoded = json.loads(self.value.decode('utf-8'))
            if v_type != dict:
                # For specific types, try to convert
                return v_type(decoded)
            return decoded
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError, ValueError) as e:
            raise StoreError(f"Failed to decode value: {e}")


class Store(ABC):
    """Store is a data storage interface"""
    
    @abstractmethod
    def init(self, *opts: Option) -> None:
        """Init initializes the store. It must perform any required setup on the backing storage implementation and check that it is ready for use, raising any errors."""
        pass
    
    @abstractmethod
    def options(self) -> 'Options':
        """Options allows you to view the current options"""
        pass
    
    @abstractmethod
    def read(self, key: str, *opts: ReadOption) -> List[Record]:
        """Read takes a single key name and optional ReadOptions. It returns matching []*Record or raises an error."""
        pass
    
    @abstractmethod
    def write(self, r: Record, *opts: WriteOption) -> None:
        """Write() writes a record to the store, and raises an error if the record was not written."""
        pass
    
    @abstractmethod
    def delete(self, key: str, *opts: DeleteOption) -> None:
        """Delete removes the record with the corresponding key from the store."""
        pass
    
    @abstractmethod
    def list(self, *opts: ListOption) -> List[str]:
        """List returns any keys that match, or an empty list with no error if none matched."""
        pass
    
    @abstractmethod
    def close(self) -> None:
        """Close the store"""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """String returns the name of the implementation"""
        pass


def new_record(key: str, val: Any) -> Record:
    """Create a new record with the given key and value"""
    r = Record(key=key)
    r.encode(val)
    return r


# Default store will be set by NewStore
_default_store: Optional[Store] = None


def new_store(*opts: Option) -> Store:
    """Create a new store with the given options"""
    from .file import new_file_store
    return new_file_store(*opts)


def read(key: str, *opts: ReadOption) -> List[Record]:
    """Read records using the default store"""
    global _default_store
    if _default_store is None:
        _default_store = new_store()
    return _default_store.read(key, *opts)


def write(r: Record) -> None:
    """Write a record to the default store"""
    global _default_store
    if _default_store is None:
        _default_store = new_store()
    _default_store.write(r)


def delete(key: str) -> None:
    """Delete removes the record with the corresponding key from the default store"""
    global _default_store
    if _default_store is None:
        _default_store = new_store()
    _default_store.delete(key)


def list_keys(*opts: ListOption) -> List[str]:
    """List returns any keys that match, or an empty list with no error if none matched"""
    global _default_store
    if _default_store is None:
        _default_store = new_store()
    return _default_store.list(*opts)