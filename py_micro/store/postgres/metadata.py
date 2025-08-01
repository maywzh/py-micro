# Copyright 2020 Asim Aslam
#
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
#
# Original source: github.com/micro/go-plugins/v3/store/cockroach/metadata.go

"""PostgreSQL metadata handling for store operations."""

import json
from typing import Dict, Any, Union


class Metadata(dict):
    """Metadata type for PostgreSQL store operations.
    
    This class extends dict to provide JSON serialization/deserialization
    capabilities for database storage.
    """
    
    def scan(self, src: Union[bytes, str, None]) -> None:
        """Scan satisfies the database scanner interface.
        
        Args:
            src: Source data to scan from (bytes, str, or None)
            
        Raises:
            TypeError: If src is not bytes, str, or None
            ValueError: If JSON parsing fails
        """
        if src is None:
            self.clear()
            return
            
        if isinstance(src, str):
            source = src.encode('utf-8')
        elif isinstance(src, bytes):
            source = src
        else:
            raise TypeError("Type assertion failed: expected bytes, str, or None")
        
        try:
            data = json.loads(source.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise ValueError(f"JSON parsing failed: {e}")
        
        if not isinstance(data, dict):
            raise TypeError("Type assertion failed: expected dict")
        
        self.clear()
        self.update(data)
    
    def value(self) -> bytes:
        """Value satisfies the database driver valuer interface.
        
        Returns:
            JSON-encoded bytes representation of the metadata
            
        Raises:
            ValueError: If JSON encoding fails
        """
        try:
            return json.dumps(dict(self)).encode('utf-8')
        except (TypeError, ValueError) as e:
            raise ValueError(f"JSON encoding failed: {e}")


def to_metadata(m: Metadata) -> Dict[str, Any]:
    """Convert Metadata to a regular dictionary.
    
    Args:
        m: Metadata instance to convert
        
    Returns:
        Dictionary representation of the metadata
    """
    if m is None:
        return {}
    return dict(m)