"""
元数据模块 - 提供请求头和元数据的处理功能

对应go-micro的metadata模块，该模块是定义消息头的方式。
它们在RPC级别使用，并在传输头之间来回转换。
"""

from .metadata import (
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
    
    # 上下文变量和辅助函数
    _metadata_context,
    get_metadata,
    set_metadata,
    delete_metadata,
    to_context,
    
    # 扩展功能 - Python特有
    with_metadata,  
    CommonKeys,
    
    # 辅助函数
    set_request_id, get_request_id,
    set_trace_id, get_trace_id,
    set_user_id, get_user_id,
    set_authorization, get_authorization,
)

__all__ = [
    'Metadata', 'MetadataKey',
    'copy_metadata', 'from_context', 'new_context', 'merge_context',
    'get', 'set', 'delete',
    '_metadata_context', 'get_metadata', 'set_metadata', 'delete_metadata', 'to_context',
    'with_metadata', 'CommonKeys',
    'set_request_id', 'get_request_id',
    'set_trace_id', 'get_trace_id',
    'set_user_id', 'get_user_id',
    'set_authorization', 'get_authorization',
]