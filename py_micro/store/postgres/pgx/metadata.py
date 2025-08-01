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

"""Metadata handling for PostgreSQL store."""

import json
from typing import Dict, Any, Union


class Metadata(dict):
    """Metadata type that can be serialized to/from JSON for PostgreSQL JSONB."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
    
    @classmethod
    def scan(cls, src: Union[bytes, str, None]) -> 'Metadata':
        """Scan satisfies the database scanner interface."""
        if src is None:
            return cls()
        
        if isinstance(src, bytes):
            source = src
        elif isinstance(src, str):
            source = src.encode('utf-8')
        else:
            raise TypeError("type assertion to bytes/str failed")
        
        try:
            data = json.loads(source)
        except json.JSONDecodeError as e:
            raise ValueError(f"failed to unmarshal JSON: {e}")
        
        if not isinstance(data, dict):
            raise TypeError("type assertion to dict failed")
        
        return cls(data)
    
    def value(self) -> bytes:
        """Value satisfies the database driver valuer interface."""
        return json.dumps(self).encode('utf-8')


def to_metadata(m: Metadata) -> Dict[str, Any]:
    """Convert Metadata to a regular dictionary."""
    md = {}
    for k, v in m.items():
        md[k] = v
    return md