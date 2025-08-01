"""
元数据模块 - 提供请求头和元数据的处理功能

对应go-micro的metadata模块，该模块是定义消息头的方式。
它们在RPC级别使用，并在传输头之间来回转换。
"""

import contextvars
from typing import Dict, Any, Optional, Union, Tuple
from contextlib import asynccontextmanager
from copy import deepcopy


class MetadataKey:
    """元数据键类型"""
    
    def __init__(self, name: str):
        self.name = name
    
    def __str__(self) -> str:
        return self.name
    
    def __repr__(self) -> str:
        return f"MetadataKey('{self.name}')"
    
    def __eq__(self, other) -> bool:
        if isinstance(other, MetadataKey):
            return self.name == other.name
        return self.name == str(other)
    
    def __hash__(self) -> int:
        return hash(self.name)


class Metadata:
    """
    元数据是我们在内部表示请求头的方式。
    它们在RPC级别使用，并在传输头之间来回转换。
    
    对应go-micro的Metadata类型
    """
    
    def __init__(self, data: Optional[Dict[str, str]] = None):
        self._data: Dict[str, str] = data or {}
    
    def get(self, key: Union[str, MetadataKey], default: Optional[str] = None) -> Optional[str]:
        """获取元数据值，对应go-micro的Metadata.Get方法"""
        key_str = str(key)
        
        # 尝试直接获取
        if key_str in self._data:
            return self._data[key_str]
        
        # 尝试获取标题格式的键
        title_key = key_str.title()
        if title_key in self._data:
            return self._data[title_key]
        
        # 返回默认值
        return default
    
    def set(self, key: Union[str, MetadataKey], value: str) -> None:
        """设置元数据值，对应go-micro的Metadata.Set方法"""
        key_str = str(key)
        self._data[key_str] = value
    
    def delete(self, key: Union[str, MetadataKey]) -> None:
        """删除元数据键，对应go-micro的Metadata.Delete方法"""
        key_str = str(key)
        
        # 删除原始键
        if key_str in self._data:
            del self._data[key_str]
        
        # 删除标题格式的键
        title_key = key_str.title()
        if title_key in self._data:
            del self._data[title_key]
    
    def copy(self) -> 'Metadata':
        """创建元数据副本"""
        return Metadata(deepcopy(self._data))
    
    def update(self, other: Union['Metadata', Dict[str, str]], overwrite: bool = True) -> None:
        """更新元数据"""
        if isinstance(other, Metadata):
            other_data = other._data
        else:
            other_data = other
        
        for key, value in other_data.items():
            if not overwrite and key in self._data:
                continue
            if value == "":
                self.delete(key)
            else:
                self._data[key] = value
    
    def to_dict(self) -> Dict[str, str]:
        """转换为字典"""
        return self._data.copy()
    
    def items(self):
        """迭代键值对"""
        return self._data.items()
    
    def keys(self):
        """获取所有键"""
        return self._data.keys()
    
    def values(self):
        """获取所有值"""
        return self._data.values()
    
    def __contains__(self, key: Union[str, MetadataKey]) -> bool:
        """检查是否包含键"""
        key_str = str(key)
        return key_str in self._data or key_str.title() in self._data
    
    def __getitem__(self, key: Union[str, MetadataKey]) -> str:
        """获取元数据值（字典风格）"""
        value = self.get(key)
        if value is None:
            raise KeyError(str(key))
        return value
    
    def __setitem__(self, key: Union[str, MetadataKey], value: str) -> None:
        """设置元数据值（字典风格）"""
        self.set(key, value)
    
    def __delitem__(self, key: Union[str, MetadataKey]) -> None:
        """删除元数据（字典风格）"""
        self.delete(key)
    
    def __len__(self) -> int:
        """获取元数据数量"""
        return len(self._data)
    
    def __bool__(self) -> bool:
        """检查是否为空"""
        return bool(self._data)
    
    def __str__(self) -> str:
        return str(self._data)
    
    def __repr__(self) -> str:
        return f"Metadata({self._data})"
    
    def __eq__(self, other) -> bool:
        if isinstance(other, Metadata):
            return self._data == other._data
        elif isinstance(other, dict):
            return self._data == other
        return False
    
    def __iter__(self):
        """迭代元数据键"""
        return iter(self._data)


# 上下文变量，对应go-micro的metadataKey
_metadata_context: contextvars.ContextVar[Optional[Metadata]] = contextvars.ContextVar(
    'metadata_context',
    default=None
)


def get_metadata() -> Optional[Metadata]:
    """获取当前上下文的元数据"""
    return _metadata_context.get()


def set_metadata(metadata: Metadata) -> None:
    """设置当前上下文的元数据"""
    _metadata_context.set(metadata)


def delete_metadata() -> None:
    """删除当前上下文的元数据"""
    _metadata_context.set(None)


def to_context(metadata: Metadata) -> None:
    """将元数据设置到上下文"""
    set_metadata(metadata)


def copy_metadata(md: Metadata) -> Metadata:
    """
    复制元数据
    
    对应go-micro的Copy函数
    """
    return md.copy()


def from_context() -> Tuple[Optional[Metadata], bool]:
    """
    从上下文获取元数据
    
    对应go-micro的FromContext函数
    """
    md = _metadata_context.get()
    if md is None:
        return None, False
    
    # 创建标题格式的新元数据
    new_md = Metadata()
    for k, v in md.items():
        new_md.set(k.title(), v)
    
    return new_md, True


def new_context(md: Metadata) -> None:
    """
    创建新的元数据上下文
    
    对应go-micro的NewContext函数
    """
    _metadata_context.set(md)


def merge_context(patch_md: Metadata, overwrite: bool = False) -> None:
    """
    合并元数据到现有上下文
    
    对应go-micro的MergeContext函数
    """
    md = _metadata_context.get()
    if md is None:
        md = Metadata()
        
    cmd = md.copy()
    for k, v in patch_md.items():
        if k in cmd and not overwrite:
            # 跳过
            continue
        elif v != "":
            cmd.set(k, v)
        else:
            cmd.delete(k)
    
    _metadata_context.set(cmd)


def delete(key: Union[str, MetadataKey]) -> None:
    """
    从元数据上下文删除键
    
    对应go-micro的Delete函数
    """
    set(key, "")


def set(key: Union[str, MetadataKey], value: str) -> None:
    """
    设置元数据上下文中的值
    
    对应go-micro的Set函数
    """
    md, ok = from_context()
    if not ok:
        md = Metadata()
    
    if value == "":
        md.delete(key)
    else:
        md.set(key, value)
    
    _metadata_context.set(md)


def get(key: Union[str, MetadataKey], default: Optional[str] = None) -> Optional[str]:
    """
    从元数据上下文获取值
    
    对应go-micro的Get函数
    """
    md, ok = from_context()
    if not ok:
        return default
    
    return md.get(key, default)


# 以下是Python特有的扩展功能

@asynccontextmanager
async def with_metadata(metadata: Metadata):
    """在指定元数据上下文中执行异步代码"""
    old_metadata = _metadata_context.get()
    _metadata_context.set(metadata)
    try:
        yield metadata
    finally:
        if old_metadata is not None:
            _metadata_context.set(old_metadata)
        else:
            _metadata_context.set(None)


class CommonKeys:
    """常用的元数据键"""
    
    # 请求相关
    REQUEST_ID = MetadataKey("X-Request-Id")
    CORRELATION_ID = MetadataKey("X-Correlation-Id")
    
    # 追踪相关
    TRACE_ID = MetadataKey("X-Trace-Id")
    SPAN_ID = MetadataKey("X-Span-Id")
    PARENT_SPAN_ID = MetadataKey("X-Parent-Span-Id")
    
    # 认证相关
    AUTHORIZATION = MetadataKey("Authorization")
    USER_ID = MetadataKey("X-User-Id")
    USER_AGENT = MetadataKey("User-Agent")
    
    # 服务相关
    SERVICE_NAME = MetadataKey("X-Service-Name")
    SERVICE_VERSION = MetadataKey("X-Service-Version")
    NAMESPACE = MetadataKey("X-Namespace")
    
    # 时间相关
    TIMEOUT = MetadataKey("X-Timeout")
    DEADLINE = MetadataKey("X-Deadline")
    
    # 内容相关
    CONTENT_TYPE = MetadataKey("Content-Type")
    CONTENT_LENGTH = MetadataKey("Content-Length")
    CONTENT_ENCODING = MetadataKey("Content-Encoding")
    
    # 客户端相关
    CLIENT_IP = MetadataKey("X-Client-IP")
    FORWARDED_FOR = MetadataKey("X-Forwarded-For")
    REAL_IP = MetadataKey("X-Real-IP")


# 便捷辅助函数

def set_request_id(request_id: str) -> None:
    """设置请求ID"""
    set(CommonKeys.REQUEST_ID, request_id)


def get_request_id() -> Optional[str]:
    """获取请求ID"""
    return get(CommonKeys.REQUEST_ID)


def set_trace_id(trace_id: str) -> None:
    """设置追踪ID"""
    set(CommonKeys.TRACE_ID, trace_id)


def get_trace_id() -> Optional[str]:
    """获取追踪ID"""
    return get(CommonKeys.TRACE_ID)


def set_user_id(user_id: str) -> None:
    """设置用户ID"""
    set(CommonKeys.USER_ID, user_id)


def get_user_id() -> Optional[str]:
    """获取用户ID"""
    return get(CommonKeys.USER_ID)


def set_authorization(token: str) -> None:
    """设置认证令牌"""
    set(CommonKeys.AUTHORIZATION, token)


def get_authorization() -> Optional[str]:
    """获取认证令牌"""
    return get(CommonKeys.AUTHORIZATION)