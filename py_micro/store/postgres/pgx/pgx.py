# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""PostgreSQL store implementation with asyncpg driver."""

import asyncio
import re
import time
from typing import List, Dict, Optional, Any
from urllib.parse import urlparse
# import asyncpg  # Note: asyncpg dependency needs to be installed

from ....logger import logger
from ...store import Store, Record
from ...options import Options, ReadOptions, WriteOptions, DeleteOptions, ListOptions
from .db import DB
from .queries import Queries, new_queries
from .metadata import Metadata, to_metadata
from .templates import (
    create_schema, create_table, create_md_index, create_expiry_index
)

DEFAULT_DATABASE = "micro"
DEFAULT_TABLE = "micro"


class SQLStore(Store):
    """PostgreSQL store implementation using asyncpg."""
    
    def __init__(self, options: Optional[Options] = None):
        self._options = options or Options()
        self.re = re.compile(r'[^a-zA-Z0-9_]')
        self._lock = asyncio.Lock()
        # Known databases
        self.databases: Dict[str, DB] = {}
        self._expiry_task: Optional[asyncio.Task] = None
    
    def _get_db(self, database: str, table: str) -> tuple[str, str]:
        """Get database and table names with defaults."""
        if not database:
            if self._options.database:
                database = self._options.database
            else:
                database = DEFAULT_DATABASE
        
        if not table:
            if self._options.table:
                table = self._options.table
            else:
                table = DEFAULT_TABLE
        
        # Clean names
        database = self.re.sub('_', database)
        table = self.re.sub('_', table)
        
        return database, table
    
    async def _db(self, database: str, table: str) -> tuple[Any, Queries]:
        """Get database connection and queries for the given database and table."""
        database, table = self._get_db(database, table)
        
        async with self._lock:
            if database not in self.databases:
                await self._init_db(database)
            
            db = self.databases[database]
            
            table_key = table
            if table_key not in db.tables:
                await self._init_table(database, table)
                db.tables[table_key] = new_queries(database, table)
            
            return db.conn, db.tables[table_key]
    
    async def _init_table(self, database: str, table: str) -> None:
        """Initialize table in the database."""
        database, table = self._get_db(database, table)
        
        if database not in self.databases:
            await self._init_db(database)
        
        db = self.databases[database]
        
        # Create table
        if db.conn is not None:
            await db.conn.execute(create_table.format(database, table))
            
            # Create indexes
            await db.conn.execute(create_md_index.format(table, database, table))
            await db.conn.execute(create_expiry_index.format(table, database, table))
    
    async def _init_db(self, database: str) -> None:
        """Initialize database connection."""
        database, _ = self._get_db(database, "")
        
        if database in self.databases:
            return
        
        # Parse connection string
        if self._options.nodes and len(self._options.nodes) > 0:
            dsn = self._options.nodes[0]
        else:
            # Default connection
            dsn = "postgresql://localhost:5432/postgres"
        
        # Parse DSN to get connection parameters
        parsed = urlparse(dsn)
        
        # Connect to PostgreSQL (asyncpg would be used here)
        # pool = await asyncpg.create_pool(
        #     host=parsed.hostname or 'localhost',
        #     port=parsed.port or 5432,
        #     user=parsed.username or 'postgres',
        #     password=parsed.password or '',
        #     database=parsed.path.lstrip('/') or 'postgres',
        #     min_size=1,
        #     max_size=10
        # )
        # For now, use a placeholder
        pool: Optional[Any] = None  # TODO: Implement asyncpg connection pool
        
        # Create schema if it doesn't exist
        if pool is not None:
            await pool.execute(create_schema.format(database))
        
        # Store database connection
        db = DB()
        db.conn = pool
        db.tables = {}
        self.databases[database] = db
    
    async def close(self) -> None:
        """Close all database connections."""
        if self._expiry_task:
            self._expiry_task.cancel()
            try:
                await self._expiry_task
            except asyncio.CancelledError:
                pass
        
        for db in self.databases.values():
            if db.conn:
                await db.conn.close()
        
        self.databases.clear()
    
    async def init(self, *options) -> None:
        """Initialize the store with options."""
        for option in options:
            option(self._options)
        
        # Start expiry loop
        if not self._expiry_task or self._expiry_task.done():
            self._expiry_task = asyncio.create_task(self._expiry_loop())
    
    async def list(self, *options) -> List[str]:
        """List keys from the store."""
        opts = ListOptions()
        for option in options:
            option(opts)
        
        database, table = self._get_db(opts.database, opts.table)
        pool, queries = await self._db(database, table)
        
        # Build key pattern
        pattern = opts.prefix + "%" if opts.prefix else "%"
        
        # Choose query based on options
        if opts.limit > 0:
            if opts.suffix:
                query = queries.list_desc_limit
            else:
                query = queries.list_asc_limit
            
            rows = await pool.fetch(query, pattern, opts.limit, opts.offset)
        else:
            if opts.suffix:
                query = queries.list_desc
            else:
                query = queries.list_asc
            
            rows = await pool.fetch(query, pattern)
        
        keys = []
        for row in rows:
            key = row['key']
            if opts.prefix and not key.startswith(opts.prefix):
                continue
            if opts.suffix and not key.endswith(opts.suffix):
                continue
            keys.append(key)
        
        return keys
    
    def _row_to_record(self, row) -> Record:
        """Convert database row to Record."""
        record = Record(
            key=row['key'],
            value=bytes(row['value']) if row['value'] else b'',
        )
        
        if row['metadata']:
            if isinstance(row['metadata'], dict):
                record.metadata = row['metadata']
            else:
                # Parse JSON metadata
                metadata = Metadata.scan(row['metadata'])
                record.metadata = to_metadata(metadata)
        
        if row['expiry']:
            # Convert timestamp to timedelta (seconds from now)
            import datetime
            expiry_time = row['expiry']
            if isinstance(expiry_time, datetime.datetime):
                now = datetime.datetime.now(expiry_time.tzinfo)
                record.expiry = expiry_time - now
        
        return record
    
    def _rows_to_records(self, rows) -> List[Record]:
        """Convert database rows to Records."""
        records = []
        for row in rows:
            try:
                record = self._row_to_record(row)
                records.append(record)
            except Exception as e:
                logger.error(f"Error converting row to record: {e}")
                continue
        
        return records
    
    async def read(self, key: str, *options) -> List[Record]:
        """Read records from the store."""
        opts = ReadOptions()
        for option in options:
            option(opts)
        
        database, table = self._get_db(opts.database, opts.table)
        pool, queries = await self._db(database, table)
        
        # Check if key contains wildcards
        if '*' in key or '%' in key:
            # Use pattern matching
            pattern = key.replace('*', '%')
            
            if opts.limit > 0:
                if opts.suffix:
                    query = queries.read_many_desc_limit
                else:
                    query = queries.read_many_asc_limit
                
                rows = await pool.fetch(query, pattern, opts.limit, opts.offset)
            else:
                if opts.suffix:
                    query = queries.read_many_desc
                else:
                    query = queries.read_many_asc
                
                rows = await pool.fetch(query, pattern)
        else:
            # Exact key match
            rows = await pool.fetch(queries.read_one, key)
        
        return self._rows_to_records(rows)
    
    async def write(self, record: Record, *options) -> None:
        """Write a record to the store."""
        opts = WriteOptions()
        for option in options:
            option(opts)
        
        database, table = self._get_db(opts.database, opts.table)
        pool, queries = await self._db(database, table)
        
        # Prepare metadata
        metadata_json = None
        if record.metadata:
            metadata = Metadata(record.metadata)
            metadata_json = metadata.value().decode('utf-8')
        
        # Prepare expiry
        expiry = None
        if record.expiry and record.expiry.total_seconds() > 0:
            import datetime
            expiry = datetime.datetime.now() + record.expiry
        elif hasattr(opts, 'expiry') and opts.expiry:
            expiry = opts.expiry
        elif hasattr(opts, 'ttl') and opts.ttl:
            import datetime
            expiry = datetime.datetime.now() + opts.ttl
        
        # Execute write
        await pool.execute(
            queries.write,
            record.key,
            record.value,
            metadata_json,
            expiry
        )
    
    async def delete(self, key: str, *options) -> None:
        """Delete records from the store."""
        opts = DeleteOptions()
        for option in options:
            option(opts)
        
        database, table = self._get_db(opts.database, opts.table)
        pool, queries = await self._db(database, table)
        
        await pool.execute(queries.delete, key)
    
    def options(self) -> Options:
        """Get store options."""
        return self._options
    
    def string(self) -> str:
        """Get store string representation."""
        return "postgres"
    
    async def _expiry_loop(self) -> None:
        """Background task to clean up expired records."""
        while True:
            try:
                await asyncio.sleep(60)  # Run every minute
                await self._expire_rows()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in expiry loop: {e}")
    
    async def _expire_rows(self) -> None:
        """Delete expired rows from all tables."""
        for database_name, db in self.databases.items():
            for table_name, queries in db.tables.items():
                if db.conn is not None:
                    try:
                        await db.conn.execute(queries.delete_expired)
                    except Exception as e:
                        logger.error(f"Error expiring rows in {database_name}.{table_name}: {e}")


def new_store(*options) -> Store:
    """Create a new PostgreSQL store."""
    opts = Options()
    for option in options:
        option(opts)
    
    store = SQLStore(opts)
    
    # Initialize store in background
    async def _init():
        await store.init()
    
    # Note: In a real application, you would need to handle this initialization
    # properly within an async context
    
    return store