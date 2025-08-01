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

"""SQL templates for PostgreSQL store operations."""

# Init queries
create_schema = "CREATE SCHEMA IF NOT EXISTS {}"
create_table = """CREATE TABLE IF NOT EXISTS {}.{}
(
	key text primary key,
	value bytea,
	metadata JSONB,
	expiry timestamp with time zone
)"""
create_md_index = "create index if not exists idx_md_{} ON {}.{} USING GIN (metadata)"
create_expiry_index = "create index if not exists idx_expiry_{} on {}.{} (expiry) where (expiry IS NOT NULL)"

# Base queries
list_query = "SELECT key FROM {}.{} WHERE key LIKE $1 and (expiry < now() or expiry is null)"
read_one = "SELECT key, value, metadata, expiry FROM {}.{} WHERE key = $1 and (expiry < now() or expiry is null)"
read_many = "SELECT key, value, metadata, expiry FROM {}.{} WHERE key LIKE $1 and (expiry < now() or expiry is null)"
write = """INSERT INTO {}.{}(key, value, metadata, expiry)
VALUES ($1, $2::bytea, $3, $4)
ON CONFLICT (key)
DO UPDATE
SET value = EXCLUDED.value, metadata = EXCLUDED.metadata, expiry = EXCLUDED.expiry"""
delete_record = "DELETE FROM {}.{} WHERE key = $1"
delete_expired = "DELETE FROM {}.{} WHERE expiry < now()"

# Suffixes
limit = " LIMIT $2 OFFSET $3"
asc = " ORDER BY key ASC"
desc = " ORDER BY key DESC"