"""元数据管理 - 提供请求头和元数据的处理功能

本模块从py_micro.metadata导入所有功能，实现与go-micro保持一致的1:1映射关系。
"""

from typing import Optional, Tuple
from contextlib import asynccontextmanager

# 从metadata模块导入所有功能
from py_micro.metadata import (
    # 核心类
    Metadata, MetadataKey,
    
    # 核心功能 - 直接对应Go-Micro
    copy_metadata,  # 对应 Copy
    from_context,   # 对应 FromContext
    new_context,    # 对应 NewContext
    merge_context,  # 对应 MergeContext
    get,            # 对应 Get
    set,            # 对应 Set
    delete,         # 对应 Delete
    
    # 扩展功能 - Python特有
    with_metadata,
    CommonKeys,
    
    # 辅助函数
    set_request_id, get_request_id,
    set_trace_id, get_trace_id,
    set_user_id, get_user_id,
    set_authorization, get_authorization,
    # 其他辅助函数
)

# 保留此模块原有的、但metadata模块中不存在的功能
from py_micro.metadata import (
    _metadata_context,
    get_metadata,
    set_metadata,
    delete_metadata,
    to_context,
)

# 保留特有的异步上下文管理器
@asynccontextmanager
async def metadata_context(**kwargs) -> Metadata:
    """创建并设置新的元数据上下文"""
    metadata = Metadata(kwargs)
    async with with_metadata(metadata) as md:
        yield md

# 保留特有的服务信息操作函数
def set_service_info(name: str, version: str = None, namespace: str = None) -> None:
    """设置服务信息"""
    set(CommonKeys.SERVICE_NAME, name)
    if version:
        set(CommonKeys.SERVICE_VERSION, version)
    if namespace:
        set(CommonKeys.NAMESPACE, namespace)

def get_service_info() -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """获取服务信息"""
    name = get(CommonKeys.SERVICE_NAME)
    version = get(CommonKeys.SERVICE_VERSION)
    namespace = get(CommonKeys.NAMESPACE)
    return name, version, namespace

# 保留特有的客户端信息操作函数
def set_client_info(ip: str = None, user_agent: str = None) -> None:
    """设置客户端信息"""
    if ip:
        set(CommonKeys.CLIENT_IP, ip)
    if user_agent:
        set(CommonKeys.USER_AGENT, user_agent)

def get_client_info() -> Tuple[Optional[str], Optional[str]]:
    """获取客户端信息"""
    ip = get(CommonKeys.CLIENT_IP)
    user_agent = get(CommonKeys.USER_AGENT)
    return ip, user_agent