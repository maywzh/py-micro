"""存储系统 - 提供统一的键值存储接口和多种实现"""

from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import json
import os
import asyncio
from pathlib import Path
import aiofiles
# import asyncpg  # 注释掉，因为这里不需要直接使用 asyncpg

# 导入各种存储实现
from .mysql import MySQLStore, new_mysql_store
from .postgres import PostgreSQLStore, new_postgres_store
from .nats_js_kv import NATSJSKVStore, new_nats_js_kv_store


@dataclass
class Record:
    """存储记录"""
    key: str
    value: Any
    metadata: Optional[Dict[str, Any]] = None
    expiry: Optional[datetime] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    def is_expired(self) -> bool:
        """检查记录是否过期"""
        if self.expiry is None:
            return False
        return datetime.now(timezone.utc) > self.expiry
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        if self.expiry:
            data['expiry'] = self.expiry.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Record':
        """从字典创建记录"""
        if 'expiry' in data and data['expiry']:
            data['expiry'] = datetime.fromisoformat(data['expiry'])
        return cls(**data)


class Store(ABC):
    """存储抽象接口"""
    
    @abstractmethod
    async def read(self, key: str) -> Optional[Record]:
        """读取记录"""
        pass
    
    @abstractmethod
    async def write(self, record: Record) -> None:
        """写入记录"""
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        """删除记录"""
        pass
    
    @abstractmethod
    async def list(self, prefix: str = "", limit: int = 100, offset: int = 0) -> List[Record]:
        """列出记录"""
        pass
    
    @abstractmethod
    async def exists(self, key: str) -> bool:
        """检查键是否存在"""
        pass
    
    @abstractmethod
    async def keys(self, prefix: str = "") -> List[str]:
        """获取键列表"""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """返回存储类型字符串"""
        pass


class MemoryStore(Store):
    """内存存储实现"""
    
    def __init__(self):
        self._records: Dict[str, Record] = {}
        self._lock = asyncio.Lock()
    
    async def read(self, key: str) -> Optional[Record]:
        """读取记录"""
        async with self._lock:
            record = self._records.get(key)
            if record is None:
                return None
            
            if record.is_expired():
                del self._records[key]
                return None
            
            return record
    
    async def write(self, record: Record) -> None:
        """写入记录"""
        async with self._lock:
            self._records[record.key] = record
    
    async def delete(self, key: str) -> bool:
        """删除记录"""
        async with self._lock:
            if key in self._records:
                del self._records[key]
                return True
            return False
    
    async def list(self, prefix: str = "", limit: int = 100, offset: int = 0) -> List[Record]:
        """列出记录"""
        async with self._lock:
            # 过滤过期记录
            valid_records = []
            expired_keys = []
            
            for key, record in self._records.items():
                if record.is_expired():
                    expired_keys.append(key)
                elif key.startswith(prefix):
                    valid_records.append(record)
            
            # 清理过期记录
            for key in expired_keys:
                del self._records[key]
            
            # 分页
            return valid_records[offset:offset + limit]
    
    async def exists(self, key: str) -> bool:
        """检查键是否存在"""
        return await self.read(key) is not None
    
    async def keys(self, prefix: str = "") -> List[str]:
        """获取键列表"""
        async with self._lock:
            valid_keys = []
            expired_keys = []
            
            for key, record in self._records.items():
                if record.is_expired():
                    expired_keys.append(key)
                elif key.startswith(prefix):
                    valid_keys.append(key)
            
            # 清理过期记录
            for key in expired_keys:
                del self._records[key]
            
            return valid_keys
    
    def string(self) -> str:
        """返回存储类型字符串"""
        return "memory"
    
    def size(self) -> int:
        """获取存储大小"""
        return len(self._records)


class FileStore(Store):
    """文件存储实现"""
    
    def __init__(self, directory: str = "./data"):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()
    
    def _get_file_path(self, key: str) -> Path:
        """获取键对应的文件路径"""
        # 使用键的哈希值作为文件名，避免特殊字符问题
        import hashlib
        filename = hashlib.md5(key.encode()).hexdigest() + ".json"
        return self.directory / filename
    
    async def read(self, key: str) -> Optional[Record]:
        """读取记录"""
        file_path = self._get_file_path(key)
        
        if not file_path.exists():
            return None
        
        try:
            async with aiofiles.open(file_path, 'r') as f:
                data = json.loads(await f.read())
                record = Record.from_dict(data)
                
                if record.is_expired():
                    await self.delete(key)
                    return None
                
                return record
        except (json.JSONDecodeError, FileNotFoundError, KeyError):
            return None
    
    async def write(self, record: Record) -> None:
        """写入记录"""
        file_path = self._get_file_path(record.key)
        
        async with self._lock:
            try:
                async with aiofiles.open(file_path, 'w') as f:
                    await f.write(json.dumps(record.to_dict(), indent=2))
            except Exception as e:
                raise Exception(f"Failed to write record: {e}")
    
    async def delete(self, key: str) -> bool:
        """删除记录"""
        file_path = self._get_file_path(key)
        
        async with self._lock:
            try:
                if file_path.exists():
                    file_path.unlink()
                    return True
                return False
            except Exception:
                return False
    
    async def list(self, prefix: str = "", limit: int = 100, offset: int = 0) -> List[Record]:
        """列出记录"""
        records = []
        count = 0
        
        for file_path in self.directory.glob("*.json"):
            try:
                async with aiofiles.open(file_path, 'r') as f:
                    data = json.loads(await f.read())
                    record = Record.from_dict(data)
                    
                    if record.is_expired():
                        # 异步删除过期记录
                        asyncio.create_task(self.delete(record.key))
                        continue
                    
                    if record.key.startswith(prefix):
                        if count >= offset:
                            records.append(record)
                            if len(records) >= limit:
                                break
                        count += 1
            except (json.JSONDecodeError, KeyError):
                continue
        
        return records
    
    async def exists(self, key: str) -> bool:
        """检查键是否存在"""
        return await self.read(key) is not None
    
    async def keys(self, prefix: str = "") -> List[str]:
        """获取键列表"""
        keys = []
        
        for file_path in self.directory.glob("*.json"):
            try:
                async with aiofiles.open(file_path, 'r') as f:
                    data = json.loads(await f.read())
                    record = Record.from_dict(data)
                    
                    if record.is_expired():
                        # 异步删除过期记录
                        asyncio.create_task(self.delete(record.key))
                        continue
                    
                    if record.key.startswith(prefix):
                        keys.append(record.key)
            except (json.JSONDecodeError, KeyError):
                continue
        
        return keys
    
    def string(self) -> str:
        """返回存储类型字符串"""
        return "file"


# PostgreSQLStore 已在 postgres 子模块中实现


class StoreFactory:
    """存储工厂"""
    
    _stores = {
        "memory": MemoryStore,
        "file": FileStore,
        "postgresql": PostgreSQLStore
    }
    
    @classmethod
    def create(cls, store_type: str = "memory", **kwargs) -> Store:
        """创建存储实例"""
        if store_type not in cls._stores:
            raise ValueError(f"Unknown store type: {store_type}")
        
        return cls._stores[store_type](**kwargs)
    
    @classmethod
    def register(cls, store_type: str, store_class: type):
        """注册新的存储类型"""
        cls._stores[store_type] = store_class


# 默认存储实例
_default_store: Optional[Store] = None


def init_store(store_type: str = "memory", **kwargs) -> Store:
    """初始化默认存储"""
    global _default_store
    _default_store = StoreFactory.create(store_type, **kwargs)
    return _default_store


def get_store() -> Store:
    """获取默认存储实例"""
    global _default_store
    if _default_store is None:
        _default_store = MemoryStore()
    return _default_store


# 便捷函数
async def read(key: str) -> Optional[Record]:
    """读取记录"""
    return await get_store().read(key)


async def write(key: str, value: Any, metadata: Optional[Dict[str, Any]] = None, 
               expiry: Optional[datetime] = None) -> None:
    """写入记录"""
    record = Record(key=key, value=value, metadata=metadata, expiry=expiry)
    await get_store().write(record)


async def delete(key: str) -> bool:
    """删除记录"""
    return await get_store().delete(key)


async def exists(key: str) -> bool:
    """检查键是否存在"""
    return await get_store().exists(key)


async def list_records(prefix: str = "", limit: int = 100, offset: int = 0) -> List[Record]:
    """列出记录"""
    return await get_store().list(prefix, limit, offset)


def New(store_type: str = "memory", **kwargs) -> Store:
    """创建存储实例的统一工厂函数
    
    Args:
        store_type: 存储类型 (memory, file, postgresql)
        **kwargs: 存储特定的配置参数
        
    Returns:
        Store: 存储实例
    """
    return StoreFactory.create(store_type, **kwargs)


__all__ = [
    "Store",
    "Record",
    "MemoryStore",
    "FileStore",
    "PostgreSQLStore",
    "MySQLStore",
    "NATSJSKVStore",
    "StoreFactory",
    "New",
    "new_mysql_store",
    "new_postgres_store",
    "new_nats_js_kv_store",
    "init_store",
    "get_store",
    "read",
    "write",
    "delete",
    "exists",
    "list_records"
]