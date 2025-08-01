from typing import List
from .store import Store, Record
from .options import (
    Option, Options, ReadOption, WriteOption, DeleteOption, ListOption
)


def new_noop_store(*opts: Option) -> Store:
    """NewNoopStore returns a noop store"""
    return NoopStore()


class NoopStore(Store):
    """Noop store implementation that does nothing"""
    
    def __init__(self):
        self._options = Options()
    
    def init(self, *opts: Option) -> None:
        """Initialize the store with options"""
        for opt in opts:
            opt(self._options)
    
    def options(self) -> Options:
        """Get store options"""
        return self._options
    
    def string(self) -> str:
        """Return store type string"""
        return "noop"
    
    def read(self, key: str, *opts: ReadOption) -> List[Record]:
        """Read records from the store - returns empty list"""
        return []
    
    def write(self, r: Record, *opts: WriteOption) -> None:
        """Write a record to the store - does nothing"""
        pass
    
    def delete(self, key: str, *opts: DeleteOption) -> None:
        """Delete a record from the store - does nothing"""
        pass
    
    def list(self, *opts: ListOption) -> List[str]:
        """List keys from the store - returns empty list"""
        return []
    
    def close(self) -> None:
        """Close the store - does nothing"""
        pass