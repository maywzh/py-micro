from typing import Optional, List, Any, Callable
from datetime import datetime, timedelta
import contextvars


class Options:
    """Options contains configuration for the Store"""
    
    def __init__(self):
        # Context should contain all implementation specific options, using context variables
        self.context: Optional[Any] = None
        # Client to use for RPC
        self.client: Optional[Any] = None
        # Logger is the underline logger
        self.logger: Optional[Any] = None
        # Database allows multiple isolated stores to be kept in one backend, if supported
        self.database: str = ""
        # Table is analogous to a table in database backends or a key prefix in KV backends
        self.table: str = ""
        # Nodes contains the addresses or other connection information of the backing storage
        # For example, an etcd implementation would contain the nodes of the cluster
        # A SQL implementation could contain one or more connection strings
        self.nodes: List[str] = []


# Option sets values in Options
Option = Callable[[Options], None]


def nodes(*a: str) -> Option:
    """Nodes contains the addresses or other connection information of the backing storage.
    For example, an etcd implementation would contain the nodes of the cluster.
    A SQL implementation could contain one or more connection strings.
    """
    def _option(o: Options) -> None:
        o.nodes = list(a)
    return _option


def database(db: str) -> Option:
    """Database allows multiple isolated stores to be kept in one backend, if supported."""
    def _option(o: Options) -> None:
        o.database = db
    return _option


def table(t: str) -> Option:
    """Table sets the table name"""
    def _option(o: Options) -> None:
        o.table = t
    return _option


def with_context(c: Any) -> Option:
    """WithContext sets the stores context, for any extra configuration."""
    def _option(o: Options) -> None:
        o.context = c
    return _option


def with_client(c: Any) -> Option:
    """WithClient sets the stores client to use for RPC."""
    def _option(o: Options) -> None:
        o.client = c
    return _option


def with_logger(l: Any) -> Option:
    """WithLogger sets the underline logger."""
    def _option(o: Options) -> None:
        o.logger = l
    return _option


class ReadOptions:
    """ReadOptions configures an individual Read operation"""
    
    def __init__(self):
        self.database: str = ""
        self.table: str = ""
        # Prefix returns all records that are prefixed with key
        self.prefix: bool = False
        # Suffix returns all records that have the suffix key
        self.suffix: bool = False
        # Limit limits the number of returned records
        self.limit: int = 0
        # Offset when combined with Limit supports pagination
        self.offset: int = 0


# ReadOption sets values in ReadOptions
ReadOption = Callable[[ReadOptions], None]


def read_from(database: str, table: str) -> ReadOption:
    """ReadFrom the database and table."""
    def _option(r: ReadOptions) -> None:
        r.database = database
        r.table = table
    return _option


def read_prefix() -> ReadOption:
    """ReadPrefix returns all records that are prefixed with key."""
    def _option(r: ReadOptions) -> None:
        r.prefix = True
    return _option


def read_suffix() -> ReadOption:
    """ReadSuffix returns all records that have the suffix key."""
    def _option(r: ReadOptions) -> None:
        r.suffix = True
    return _option


def read_limit(l: int) -> ReadOption:
    """ReadLimit limits the number of responses to l."""
    def _option(r: ReadOptions) -> None:
        r.limit = l
    return _option


def read_offset(o: int) -> ReadOption:
    """ReadOffset starts returning responses from o. Use in conjunction with Limit for pagination."""
    def _option(r: ReadOptions) -> None:
        r.offset = o
    return _option


class WriteOptions:
    """WriteOptions configures an individual Write operation
    If Expiry and TTL are set TTL takes precedence.
    """
    
    def __init__(self):
        # Expiry is the time the record expires
        self.expiry: Optional[datetime] = None
        self.database: str = ""
        self.table: str = ""
        # TTL is the time until the record expires
        self.ttl: Optional[timedelta] = None


# WriteOption sets values in WriteOptions
WriteOption = Callable[[WriteOptions], None]


def write_to(database: str, table: str) -> WriteOption:
    """WriteTo the database and table."""
    def _option(w: WriteOptions) -> None:
        w.database = database
        w.table = table
    return _option


def write_expiry(t: datetime) -> WriteOption:
    """WriteExpiry is the time the record expires."""
    def _option(w: WriteOptions) -> None:
        w.expiry = t
    return _option


def write_ttl(d: timedelta) -> WriteOption:
    """WriteTTL is the time the record expires."""
    def _option(w: WriteOptions) -> None:
        w.ttl = d
    return _option


class DeleteOptions:
    """DeleteOptions configures an individual Delete operation"""
    
    def __init__(self):
        self.database: str = ""
        self.table: str = ""


# DeleteOption sets values in DeleteOptions
DeleteOption = Callable[[DeleteOptions], None]


def delete_from(database: str, table: str) -> DeleteOption:
    """DeleteFrom the database and table."""
    def _option(d: DeleteOptions) -> None:
        d.database = database
        d.table = table
    return _option


class ListOptions:
    """ListOptions configures an individual List operation"""
    
    def __init__(self):
        # List from the following
        self.database: str = ""
        self.table: str = ""
        # Prefix returns all keys that are prefixed with key
        self.prefix: str = ""
        # Suffix returns all keys that end with key
        self.suffix: str = ""
        # Limit limits the number of returned keys
        self.limit: int = 0
        # Offset when combined with Limit supports pagination
        self.offset: int = 0


# ListOption sets values in ListOptions
ListOption = Callable[[ListOptions], None]


def list_from(database: str, table: str) -> ListOption:
    """ListFrom the database and table."""
    def _option(l: ListOptions) -> None:
        l.database = database
        l.table = table
    return _option


def list_prefix(p: str) -> ListOption:
    """ListPrefix returns all keys that are prefixed with key."""
    def _option(l: ListOptions) -> None:
        l.prefix = p
    return _option


def list_suffix(s: str) -> ListOption:
    """ListSuffix returns all keys that end with key."""
    def _option(l: ListOptions) -> None:
        l.suffix = s
    return _option


def list_limit(l: int) -> ListOption:
    """ListLimit limits the number of returned keys to l."""
    def _option(lo: ListOptions) -> None:
        lo.limit = l
    return _option


def list_offset(o: int) -> ListOption:
    """ListOffset starts returning responses from o. Use in conjunction with Limit for pagination."""
    def _option(l: ListOptions) -> None:
        l.offset = o
    return _option