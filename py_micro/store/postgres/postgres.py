import re
import time
import threading
from typing import List, Optional, Any, Dict
from datetime import datetime, timedelta
from threading import RLock

import psycopg2
import psycopg2.extras

from ..store import Store, Record, ErrNotFound
from ..options import (
    Option, Options, ReadOption, ReadOptions, WriteOption, WriteOptions,
    DeleteOption, DeleteOptions, ListOption, ListOptions
)
from ...logger import get_logger, error
from ...logger.level import Level


# Default constants
DEFAULT_DATABASE = "micro"
DEFAULT_TABLE = "micro"

# Error constants
class ErrNoConnection(Exception):
    """Database connection not initialised"""
    pass


# SQL statements
STATEMENTS = {
    "list": "SELECT key, value, metadata, expiry FROM {}.{} WHERE key LIKE %s ORDER BY key ASC LIMIT %s OFFSET %s;",
    "read": "SELECT key, value, metadata, expiry FROM {}.{} WHERE key = %s;",
    "readMany": "SELECT key, value, metadata, expiry FROM {}.{} WHERE key LIKE %s ORDER BY key ASC;",
    "readOffset": "SELECT key, value, metadata, expiry FROM {}.{} WHERE key LIKE %s ORDER BY key ASC LIMIT %s OFFSET %s;",
    "write": "INSERT INTO {}.{}(key, value, metadata, expiry) VALUES (%s, %s, %s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, metadata = EXCLUDED.metadata, expiry = EXCLUDED.expiry;",
    "delete": "DELETE FROM {}.{} WHERE key = %s;",
    "deleteExpired": "DELETE FROM {}.{} WHERE expiry < now();",
    "showTables": "SELECT schemaname, tablename FROM pg_catalog.pg_tables WHERE schemaname != 'pg_catalog' AND schemaname != 'information_schema';",
}


def new_postgres_store(*opts: Option) -> Store:
    """NewStore returns a new micro Store backed by PostgreSQL"""
    s = PostgreSQLStore()
    s.init(*opts)
    return s


class PostgreSQLStore(Store):
    """PostgreSQL-based store implementation"""
    
    def __init__(self):
        
        self._options = Options()
        self._db_conn = None  # Database connection
        self._lock = RLock()
        self._databases: Dict[str, bool] = {}  # Known databases
        self._logger = get_logger()
        self._expiry_thread = None
        self._stop_expiry = False
    
    def init(self, *opts: Option) -> None:
        """Initialize the store with options"""
        for opt in opts:
            opt(self._options)
        # Configure
        self._configure()
        # Start expiry loop
        self._start_expiry_loop()
    
    def options(self) -> Options:
        """Get store options"""
        return self._options
    
    def close(self) -> None:
        """Close the store"""
        self._stop_expiry = True
        if self._expiry_thread:
            self._expiry_thread.join()
        
        if self._db_conn:
            self._db_conn.close()
            self._db_conn = None
    
    def _get_db(self, database: str = "", table: str = "") -> tuple[str, str]:
        """Get database and table names with defaults"""
        if not database:
            database = self._options.database or DEFAULT_DATABASE
        
        if not table:
            table = self._options.table or DEFAULT_TABLE
        
        # store.namespace must only contain letters, numbers and underscores
        database = re.sub(r'[^a-zA-Z0-9]+', '_', database)
        table = re.sub(r'[^a-zA-Z0-9]+', '_', table)
        
        return database, table
    
    def _create_db(self, database: str, table: str) -> None:
        """Ensure that the DB and table have been created"""
        database, table = self._get_db(database, table)
        
        with self._lock:
            key = f"{database}:{table}"
            if key in self._databases:
                return
            
            self._init_db(database, table)
            self._databases[key] = True
    
    def _db(self):
        """Get a valid connection to the DB"""
        if self._db_conn is None:
            raise ErrNoConnection("Database connection not initialised")
        
        # Test connection
        try:
            with self._db_conn.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception as e:
            if self._is_bad_conn_error(e):
                self._logger.log(Level.ERROR, f"Error with DB connection, will reconfigure: {e}")
                try:
                    self._configure()
                except Exception as config_err:
                    self._logger.log(Level.ERROR, f"Error while reconfiguring client: {config_err}")
                    raise config_err
            else:
                raise e
        
        return self._db_conn
    
    def _is_bad_conn_error(self, err: Exception) -> bool:
        """Check if error is related to bad connection"""
        error_str = str(err).lower()
        bad_conn_indicators = [
            "connection refused", "connection reset", "broken pipe",
            "no such host", "network is unreachable", "connection timed out",
            "server closed the connection", "connection lost"
        ]
        return any(indicator in error_str for indicator in bad_conn_indicators)
    
    def _init_db(self, database: str, table: str) -> None:
        """Initialize the database and table"""
        conn = self._db()
        
        # Create schema if it doesn't exist
        with conn.cursor() as cursor:
            cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {database}")
            
            # Create table
            create_sql = f"""
                CREATE TABLE IF NOT EXISTS {database}.{table} (
                    key VARCHAR(255) PRIMARY KEY,
                    value BYTEA,
                    metadata JSONB,
                    expiry TIMESTAMP
                )
            """
            cursor.execute(create_sql)
            conn.commit()
    
    def _configure(self) -> None:
        """Configure the store"""
        
        nodes = self._options.nodes or ["localhost:5432"]
        source = nodes[0]
        
        # Parse connection string
        if '://' in source:
            # Full connection string
            conn_str = source
        else:
            # Parse host:port format
            if ':' in source:
                host, port = source.split(':', 1)
                port = int(port)
            else:
                host = source
                port = 5432
            
            # Get connection parameters from context if available
            user = "postgres"
            password = ""
            database = "postgres"  # Default database for connection
            
            if self._options.context:
                user = self._options.context.get('postgres_user', user)
                password = self._options.context.get('postgres_password', password)
                database = self._options.context.get('postgres_database', database)
            
            conn_str = f"host={host} port={port} user={user} password={password} dbname={database}"
        
        try:
            # Create database connection
            if psycopg2 is None:
                raise RuntimeError("psycopg2 not available")
            
            db = psycopg2.connect(conn_str)
            db.autocommit = False
            
            # Test connection
            with db.cursor() as cursor:
                cursor.execute("SELECT 1")
            
            # Close existing connection if any
            if self._db_conn:
                self._db_conn.close()
            
            self._db_conn = db
            
        except Exception as e:
            self._logger.log(Level.ERROR, f"Error configuring PostgreSQL store: {e}")
            raise
    
    def list(self, *opts: ListOption) -> List[str]:
        """List all the known records"""
        list_opts = ListOptions()
        for opt in opts:
            opt(list_opts)
        
        database, table = self._get_db(list_opts.database, list_opts.table)
        self._create_db(database, table)
        
        conn = self._db()
        
        # Build query
        pattern = list_opts.prefix + "%" if list_opts.prefix else "%"
        limit = list_opts.limit if list_opts.limit > 0 else 1000000  # Large default
        offset = list_opts.offset if list_opts.offset > 0 else 0
        
        query = STATEMENTS["list"].format(database, table)
        
        try:
            with conn.cursor() as cursor:
                cursor.execute(query, (pattern, limit, offset))
                rows = cursor.fetchall()
                
                keys = []
                current_time = datetime.now()
                
                for row in rows:
                    key, value, metadata, expiry = row
                    
                    if expiry and expiry < current_time:
                        # Record has expired, skip it
                        continue
                    
                    keys.append(key)
                
                return keys
        except Exception as e:
            self._logger.log(Level.ERROR, f"Error listing records: {e}")
            return []
    
    def _row_to_record(self, row) -> Record:
        """Convert database row to Record"""
        key, value, metadata, expiry = row
        
        record = Record()
        record.key = key
        record.value = value if isinstance(value, bytes) else value.encode('utf-8') if value else b''
        record.metadata = metadata or {}
        
        if expiry:
            current_time = datetime.now()
            if expiry > current_time:
                record.expiry = expiry - current_time
        
        return record
    
    def _rows_to_records(self, rows) -> List[Record]:
        """Convert database rows to Records"""
        records = []
        current_time = datetime.now()
        
        for row in rows:
            key, value, metadata, expiry = row
            
            if expiry and expiry < current_time:
                # Record has expired, skip it
                continue
            
            record = self._row_to_record(row)
            records.append(record)
        
        return records
    
    def read(self, key: str, *opts: ReadOption) -> List[Record]:
        """Read records with keys"""
        read_opts = ReadOptions()
        for opt in opts:
            opt(read_opts)
        
        return self._read(key, read_opts)
    
    def _read(self, key: str, options: ReadOptions) -> List[Record]:
        """Internal read implementation"""
        database, table = self._get_db(options.database, options.table)
        self._create_db(database, table)
        
        conn = self._db()
        
        # Determine query type
        if options.prefix or options.suffix:
            # Use pattern matching
            pattern = key
            if options.prefix:
                pattern = key + "%"
            elif options.suffix:
                pattern = "%" + key
            
            if options.limit > 0 or options.offset > 0:
                query = STATEMENTS["readOffset"].format(database, table)
                limit = options.limit if options.limit > 0 else 1000000
                offset = options.offset if options.offset > 0 else 0
                params = (pattern, limit, offset)
            else:
                query = STATEMENTS["readMany"].format(database, table)
                params = (pattern,)
        else:
            # Exact key match
            query = STATEMENTS["read"].format(database, table)
            params = (key,)
        
        try:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                
                if options.prefix or options.suffix or (options.limit > 0 or options.offset > 0):
                    rows = cursor.fetchall()
                    return self._rows_to_records(rows)
                else:
                    row = cursor.fetchone()
                    if row is None:
                        raise ErrNotFound
                    
                    # Check expiry
                    key, value, metadata, expiry = row
                    if expiry and expiry < datetime.now():
                        raise ErrNotFound
                    
                    return [self._row_to_record(row)]
        except Exception as e:
            if "not found" in str(e).lower() or isinstance(e, type(ErrNotFound)):
                raise ErrNotFound
            self._logger.log(Level.ERROR, f"Error reading record {key}: {e}")
            raise
    
    def write(self, r: Record, *opts: WriteOption) -> None:
        """Write records"""
        write_opts = WriteOptions()
        for opt in opts:
            opt(write_opts)
        
        database, table = self._get_db(write_opts.database, write_opts.table)
        self._create_db(database, table)
        
        conn = self._db()
        
        # Calculate expiry time
        expiry_time = None
        if r.expiry and r.expiry.total_seconds() > 0:
            expiry_time = datetime.now() + r.expiry
        elif write_opts.ttl and write_opts.ttl.total_seconds() > 0:
            expiry_time = datetime.now() + write_opts.ttl
        elif write_opts.expiry:
            expiry_time = write_opts.expiry
        
        # Default expiry if none specified
        if expiry_time is None:
            expiry_time = datetime.now() + timedelta(hours=24)  # Default 24 hours
        
        value = r.value if isinstance(r.value, bytes) else r.value.encode('utf-8') if r.value else b''
        metadata = r.metadata if r.metadata else {}
        
        query = STATEMENTS["write"].format(database, table)
        
        try:
            with conn.cursor() as cursor:
                if psycopg2 is None:
                    raise RuntimeError("psycopg2 not available")
                cursor.execute(query, (r.key, value, psycopg2.extras.Json(metadata), expiry_time))
                conn.commit()
        except Exception as e:
            conn.rollback()
            self._logger.log(Level.ERROR, f"Error writing record {r.key}: {e}")
            raise RuntimeError(f"Couldn't insert record {r.key}: {e}")
    
    def delete(self, key: str, *opts: DeleteOption) -> None:
        """Delete records with keys"""
        delete_opts = DeleteOptions()
        for opt in opts:
            opt(delete_opts)
        
        database, table = self._get_db(delete_opts.database, delete_opts.table)
        self._create_db(database, table)
        
        conn = self._db()
        
        query = STATEMENTS["delete"].format(database, table)
        
        try:
            with conn.cursor() as cursor:
                cursor.execute(query, (key,))
                conn.commit()
        except Exception as e:
            conn.rollback()
            self._logger.log(Level.ERROR, f"Error deleting record {key}: {e}")
            raise
    
    def _start_expiry_loop(self) -> None:
        """Start the expiry cleanup loop"""
        def expiry_loop():
            while not self._stop_expiry:
                try:
                    self._expire_rows()
                except Exception as e:
                    self._logger.log(Level.ERROR, f"Error in expiry loop: {e}")
                
                # Sleep for 60 seconds
                for _ in range(60):
                    if self._stop_expiry:
                        break
                    time.sleep(1)
        
        self._expiry_thread = threading.Thread(target=expiry_loop, daemon=True)
        self._expiry_thread.start()
    
    def _expire_rows(self) -> None:
        """Delete expired rows"""
        if not self._db_conn:
            return
        
        # Get all known database:table combinations
        with self._lock:
            db_tables = list(self._databases.keys())
        
        for db_table in db_tables:
            database, table = db_table.split(':', 1)
            
            try:
                query = STATEMENTS["deleteExpired"].format(database, table)
                with self._db_conn.cursor() as cursor:
                    cursor.execute(query)
                    self._db_conn.commit()
            except Exception as e:
                self._logger.log(Level.ERROR, f"Error expiring rows in {database}.{table}: {e}")
                self._db_conn.rollback()
    
    def string(self) -> str:
        """Return store type string"""
        return "postgres"


# Context options for PostgreSQL store
def postgres_user_option(user: str) -> Option:
    """Set PostgreSQL user"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['postgres_user'] = user
    return _option


def postgres_password_option(password: str) -> Option:
    """Set PostgreSQL password"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['postgres_password'] = password
    return _option


def postgres_database_option(database: str) -> Option:
    """Set PostgreSQL database"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['postgres_database'] = database
    return _option