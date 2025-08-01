import base64
from typing import Tuple


class Key:
    """Key represents a key in the store.
    They are used to convert nats keys (base32 encoded) to micro keys (plain text - no table prefix) and vice versa.
    """
    
    def __init__(self, plain: str = "", full: str = "", encoded: str = ""):
        """Initialize a Key instance.
        
        Args:
            plain: The plain key as requested by the py-micro interface
            full: The full key including the table prefix
            encoded: The base32 encoded key as used by the nats kv store
        """
        self.plain = plain
        self.full = full
        self.encoded = encoded
    
    def nats_key(self) -> str:
        """Returns a key the nats kv store can work with."""
        return self.encoded
    
    def micro_key(self) -> str:
        """Returns a key the micro interface can work with."""
        return self.plain
    
    def check(self, table: str, prefix: str, suffix: str) -> bool:
        """Returns False if the key does not match the table, prefix or suffix."""
        if table and self.full != get_key(self.plain, table):
            return False
        
        if prefix and not self.plain.startswith(prefix):
            return False
        
        if suffix and not self.plain.endswith(suffix):
            return False
        
        return True


def encode(s: str, alg: str) -> str:
    """Encode string using specified algorithm."""
    if alg == "base32":
        return base64.b32encode(s.encode('utf-8')).decode('ascii')
    else:
        return s


def decode(s: str, alg: str) -> str:
    """Decode string using specified algorithm."""
    if alg == "base32":
        try:
            return base64.b32decode(s.encode('ascii')).decode('utf-8')
        except Exception:
            return s
    else:
        return s


def get_key(key: str, table: str) -> str:
    """Get full key with table prefix."""
    if table:
        return f"{table}_{key}"
    return key


def trim_key(key: str, table: str) -> str:
    """Trim table prefix from key."""
    if table:
        prefix = f"{table}_"
        if key.startswith(prefix):
            return key[len(prefix):]
    return key