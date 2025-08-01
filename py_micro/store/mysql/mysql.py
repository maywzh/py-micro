import re
import time
from typing import List, Optional, Any
from datetime import datetime, timedelta
from threading import RLock

import pymysql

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


def new_mysql_store(*opts: Option) -> Store:
    """NewMysqlStore returns a new micro Store backed by MySQL"""
    s = MySQLStore()
    s.init(*opts)
    return s


class MySQLStore(Store):
    """MySQL-based store implementation"""
    
    def __init__(self):
        
        self._options = Options()
        self._db = None  # Database connection
        self._database = ""
        self._table = ""
        self._lock = RLock()
        self._logger = get_logger()
        
        # Prepared statements (we'll use string formatting for simplicity)
        self._read_query = ""
        self._write_query = ""
        self._delete_query = ""
    
    def init(self, *opts: Option) -> None:
        """Initialize the store with options"""
        for opt in opts:
            opt(self._options)
        # Reconfigure
        self._configure()
    
    def options(self) -> Options:
        """Get store options"""
        return self._options
    
    def close(self) -> None:
        """Close the store"""
        if self._db:
            self._db.close()
            self._db = None
    
    def list(self, *opts: ListOption) -> List[str]:
        """List all the known records"""
        list_opts = ListOptions()
        for opt in opts:
            opt(list_opts)
        
        if not self._db:
            return []
        
        query = f"SELECT `key`, value, expiry FROM {self._database}.{self._table}"
        
        with self._lock:
            try:
                with self._db.cursor() as cursor:
                    cursor.execute(query)
                    rows = cursor.fetchall()
                    
                    records = []
                    current_time = datetime.now()
                    
                    for row in rows:
                        key, value, expiry = row
                        
                        if expiry and expiry < current_time:
                            # Record has expired, delete it asynchronously
                            self._async_delete(key)
                        else:
                            records.append(key)
                    
                    return records
            except Exception as e:
                self._logger.log(Level.ERROR, f"Error listing records: {e}")
                return []
    
    def read(self, key: str, *opts: ReadOption) -> List[Record]:
        """Read all records with keys"""
        read_opts = ReadOptions()
        for opt in opts:
            opt(read_opts)
        
        if not self._db:
            raise ErrNotFound
        
        # TODO: make use of options.Prefix using WHERE key LIKE = ?
        
        records = []
        
        with self._lock:
            try:
                with self._db.cursor() as cursor:
                    cursor.execute(self._read_query, (key,))
                    row = cursor.fetchone()
                    
                    if row is None:
                        raise ErrNotFound
                    
                    record_key, value, expiry = row
                    current_time = datetime.now()
                    
                    if expiry and expiry < current_time:
                        # Record has expired, delete it asynchronously
                        self._async_delete(key)
                        raise ErrNotFound
                    
                    record = Record()
                    record.key = record_key
                    record.value = value if isinstance(value, bytes) else value.encode('utf-8')
                    
                    if expiry:
                        record.expiry = expiry - current_time
                    
                    records.append(record)
                    
                    return records
            except Exception as e:
                if "not found" in str(e).lower():
                    raise ErrNotFound
                self._logger.log(Level.ERROR, f"Error reading record {key}: {e}")
                raise
    
    def write(self, r: Record, *opts: WriteOption) -> None:
        """Write records"""
        write_opts = WriteOptions()
        for opt in opts:
            opt(write_opts)
        
        if not self._db:
            raise RuntimeError("Database not connected")
        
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
        
        with self._lock:
            try:
                with self._db.cursor() as cursor:
                    cursor.execute(self._write_query, (r.key, value, expiry_time, value, expiry_time))
                    self._db.commit()
            except Exception as e:
                self._logger.log(Level.ERROR, f"Error writing record {r.key}: {e}")
                raise RuntimeError(f"Couldn't insert record {r.key}: {e}")
    
    def delete(self, key: str, *opts: DeleteOption) -> None:
        """Delete records with keys"""
        delete_opts = DeleteOptions()
        for opt in opts:
            opt(delete_opts)
        
        if not self._db:
            return
        
        with self._lock:
            try:
                with self._db.cursor() as cursor:
                    cursor.execute(self._delete_query, (key,))
                    self._db.commit()
            except Exception as e:
                self._logger.log(Level.ERROR, f"Error deleting record {key}: {e}")
                raise
    
    def _async_delete(self, key: str) -> None:
        """Asynchronously delete a record (for expired records)"""
        try:
            self.delete(key)
        except Exception as e:
            self._logger.log(Level.ERROR, f"Error in async delete for key {key}: {e}")
    
    def _init_db(self) -> None:
        """Initialize the database and table"""
        if not self._db:
            return
        
        # Create the namespace's database
        with self._db.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {self._database}")
            cursor.execute(f"USE {self._database}")
            
            # Create a table for the namespace's prefix
            create_sql = f"""
                CREATE TABLE IF NOT EXISTS {self._table} (
                    `key` varchar(255) PRIMARY KEY,
                    value BLOB NULL,
                    expiry TIMESTAMP NOT NULL
                )
            """
            cursor.execute(create_sql)
            self._db.commit()
        
        # Prepare query strings
        self._read_query = f"SELECT `key`, value, expiry FROM {self._database}.{self._table} WHERE `key` = %s"
        self._write_query = f"""
            INSERT INTO {self._database}.{self._table} (`key`, value, expiry) 
            VALUES(%s, %s, %s) 
            ON DUPLICATE KEY UPDATE `value`= %s, `expiry` = %s
        """
        self._delete_query = f"DELETE FROM {self._database}.{self._table} WHERE `key` = %s"
    
    def _configure(self) -> None:
        """Configure the store"""
        
        nodes = self._options.nodes or ["localhost:3306"]
        
        database = self._options.database or DEFAULT_DATABASE
        table = self._options.table or DEFAULT_TABLE
        
        # Validate database name (only letters)
        if not re.match(r'^[a-zA-Z]+$', database):
            raise ValueError("store.database must only contain letters")
        
        # Parse connection string from first node
        source = nodes[0]
        
        # Parse host and port
        if ':' in source:
            host, port = source.split(':', 1)
            port = int(port)
        else:
            host = source
            port = 3306
        
        # Get connection parameters from context if available
        user = "root"
        password = ""
        
        if self._options.context:
            user = self._options.context.get('mysql_user', user)
            password = self._options.context.get('mysql_password', password)
        
        try:
            # Create database connection
            if pymysql is None:
                raise RuntimeError("pymysql not available")
            
            db = pymysql.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                charset='utf8mb4',
                autocommit=False
            )
            
            # Test connection
            db.ping()
            
            # Close existing connection if any
            if self._db:
                self._db.close()
            
            # Save the values
            self._db = db
            self._database = database
            self._table = table
            
            # Initialize the database
            self._init_db()
            
        except Exception as e:
            self._logger.log(Level.ERROR, f"Error configuring MySQL store: {e}")
            raise
    
    def string(self) -> str:
        """Return store type string"""
        return "mysql"


# Context options for MySQL store
def mysql_user_option(user: str) -> Option:
    """Set MySQL user"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['mysql_user'] = user
    return _option


def mysql_password_option(password: str) -> Option:
    """Set MySQL password"""
    def _option(o: Options):
        if o.context is None:
            o.context = {}
        o.context['mysql_password'] = password
    return _option