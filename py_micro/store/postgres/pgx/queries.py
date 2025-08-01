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

"""SQL queries for PostgreSQL store operations."""

from .templates import (
    list_query, read_one, read_many, write, delete_record, delete_expired,
    asc, desc, limit
)


class Queries:
    """SQL queries for store operations."""
    
    def __init__(self):
        # read queries
        self.list_asc: str = ""
        self.list_asc_limit: str = ""
        self.list_desc: str = ""
        self.list_desc_limit: str = ""
        self.read_one: str = ""
        self.read_many_asc: str = ""
        self.read_many_asc_limit: str = ""
        self.read_many_desc: str = ""
        self.read_many_desc_limit: str = ""
        
        # change queries
        self.write: str = ""
        self.delete: str = ""
        self.delete_expired: str = ""


def new_queries(database: str, table: str) -> Queries:
    """Create new queries for the given database and table."""
    queries = Queries()
    
    # Format base queries with database and table
    list_base = list_query.format(database, table)
    read_many_base = read_many.format(database, table)
    
    # Read queries
    queries.list_asc = list_base + asc
    queries.list_asc_limit = list_base + asc + limit
    queries.list_desc = list_base + desc
    queries.list_desc_limit = list_base + desc + limit
    queries.read_one = read_one.format(database, table)
    queries.read_many_asc = read_many_base + asc
    queries.read_many_asc_limit = read_many_base + asc + limit
    queries.read_many_desc = read_many_base + desc
    queries.read_many_desc_limit = read_many_base + desc + limit
    
    # Change queries
    queries.write = write.format(database, table)
    queries.delete = delete_record.format(database, table)
    queries.delete_expired = delete_expired.format(database, table)
    
    return queries