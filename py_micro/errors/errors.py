"""错误定义 - 核心错误类型和创建函数"""

import json
import traceback
from typing import Optional, Dict, Any, List, Union, Type
from dataclasses import dataclass, field
from enum import Enum


class ErrorCode(str, Enum):
    """错误代码枚举"""
    # 客户端错误 (4xx)
    BAD_REQUEST = "bad_request"
    UNAUTHORIZED = "unauthorized"
    FORBIDDEN = "forbidden"
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    TIMEOUT = "timeout"
    CONFLICT = "conflict"
    UNPROCESSABLE_ENTITY = "unprocessable_entity"
    TOO_MANY_REQUESTS = "too_many_requests"
    PRECONDITION_FAILED = "precondition_failed"
    REQUEST_ENTITY_TOO_LARGE = "request_entity_too_large"
    UNSUPPORTED_MEDIA_TYPE = "unsupported_media_type"
    EXPECTATION_FAILED = "expectation_failed"
    LOCKED = "locked"
    FAILED_DEPENDENCY = "failed_dependency"
    UPGRADE_REQUIRED = "upgrade_required"
    PRECONDITION_REQUIRED = "precondition_required"
    REQUEST_HEADER_FIELDS_TOO_LARGE = "request_header_fields_too_large"
    UNAVAILABLE_FOR_LEGAL_REASONS = "unavailable_for_legal_reasons"
    
    # 服务器错误 (5xx)
    INTERNAL_SERVER_ERROR = "internal_server_error"
    NOT_IMPLEMENTED = "not_implemented"
    BAD_GATEWAY = "bad_gateway"
    SERVICE_UNAVAILABLE = "service_unavailable"
    GATEWAY_TIMEOUT = "gateway_timeout"
    HTTP_VERSION_NOT_SUPPORTED = "http_version_not_supported"
    VARIANT_ALSO_NEGOTIATES = "variant_also_negotiates"
    INSUFFICIENT_STORAGE = "insufficient_storage"
    LOOP_DETECTED = "loop_detected"
    NOT_EXTENDED = "not_extended"
    NETWORK_AUTHENTICATION_REQUIRED = "network_authentication_required"


class ErrorType(str, Enum):
    """错误类型枚举"""
    CLIENT_ERROR = "client_error"
    SERVER_ERROR = "server_error"
    NETWORK_ERROR = "network_error"
    VALIDATION_ERROR = "validation_error"
    AUTHENTICATION_ERROR = "authentication_error"
    AUTHORIZATION_ERROR = "authorization_error"
    BUSINESS_ERROR = "business_error"
    SYSTEM_ERROR = "system_error"


@dataclass
class Error(Exception):
    """微服务错误类 - 参考 go-micro Error 结构"""
    id: str = ""
    code: str = ""
    detail: str = ""
    status: int = 500
    error_type: str = ErrorType.SERVER_ERROR
    metadata: Dict[str, Any] = field(default_factory=dict)
    cause: Optional[Exception] = None
    stack_trace: Optional[str] = None
    timestamp: Optional[str] = None
    
    def __post_init__(self):
        """初始化后处理"""
        if not self.id:
            self.id = f"{self.code}_{id(self)}"
        
        if not self.stack_trace and self.cause:
            self.stack_trace = ''.join(traceback.format_exception(
                type(self.cause), self.cause, self.cause.__traceback__
            ))
        
        if not self.timestamp:
            from datetime import datetime
            self.timestamp = datetime.utcnow().isoformat() + "Z"
        
        # 调用父类初始化
        super().__init__(self.detail)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            "id": self.id,
            "code": self.code,
            "detail": self.detail,
            "status": self.status,
            "type": self.error_type,
            "timestamp": self.timestamp
        }
        
        if self.metadata:
            result["metadata"] = self.metadata
        
        if self.stack_trace:
            result["stack_trace"] = self.stack_trace
        
        return result
    
    def to_json(self) -> str:
        """转换为 JSON 字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Error':
        """从字典创建错误"""
        return cls(
            id=data.get("id", ""),
            code=data.get("code", ""),
            detail=data.get("detail", ""),
            status=data.get("status", 500),
            error_type=data.get("type", ErrorType.SERVER_ERROR),
            metadata=data.get("metadata", {}),
            stack_trace=data.get("stack_trace"),
            timestamp=data.get("timestamp")
        )
    
    @classmethod
    def from_json(cls, json_str: str) -> 'Error':
        """从 JSON 字符串创建错误"""
        try:
            data = json.loads(json_str)
            return cls.from_dict(data)
        except (json.JSONDecodeError, KeyError) as e:
            return cls(
                code=ErrorCode.INTERNAL_SERVER_ERROR,
                detail=f"Failed to parse error JSON: {e}",
                status=500
            )
    
    def with_metadata(self, **metadata) -> 'Error':
        """添加元数据"""
        self.metadata.update(metadata)
        return self
    
    def with_cause(self, cause: Exception) -> 'Error':
        """设置原因"""
        self.cause = cause
        if not self.stack_trace:
            self.stack_trace = ''.join(traceback.format_exception(
                type(cause), cause, cause.__traceback__
            ))
        return self


@dataclass
class MultiError(Exception):
    """多错误容器 - 参考 go-micro MultiError"""
    errors: List[Error] = field(default_factory=list)
    
    def __post_init__(self):
        """初始化后处理"""
        if self.errors:
            details = [err.detail for err in self.errors]
            super().__init__(f"Multiple errors: {'; '.join(details)}")
        else:
            super().__init__("Multiple errors occurred")
    
    def add(self, error: Union[Error, Exception, str]) -> 'MultiError':
        """添加错误"""
        if isinstance(error, Error):
            self.errors.append(error)
        elif isinstance(error, Exception):
            self.errors.append(from_error(error))
        else:
            self.errors.append(Error(detail=str(error)))
        return self
    
    def is_empty(self) -> bool:
        """检查是否为空"""
        return len(self.errors) == 0
    
    def count(self) -> int:
        """错误数量"""
        return len(self.errors)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "errors": [err.to_dict() for err in self.errors]
        }
    
    def to_json(self) -> str:
        """转换为 JSON 字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


# 错误创建函数
def new_error(code: str, detail: str, status: int = 500, **kwargs) -> Error:
    """创建新错误 - 参考 go-micro New 函数"""
    return Error(
        code=code,
        detail=detail,
        status=status,
        **kwargs
    )


def parse_error(error_str: str) -> Error:
    """解析错误字符串 - 参考 go-micro Parse 函数"""
    try:
        return Error.from_json(error_str)
    except Exception as e:
        return Error(
            code=ErrorCode.INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse error: {e}",
            status=500
        )


def from_error(err: Exception) -> Error:
    """从异常创建错误 - 参考 go-micro FromError 函数"""
    if isinstance(err, Error):
        return err
    
    # 根据异常类型映射错误代码
    error_name = err.__class__.__name__.lower()
    
    if "timeout" in error_name:
        code = ErrorCode.TIMEOUT
        status = 408
        error_type = ErrorType.NETWORK_ERROR
    elif "connection" in error_name or "network" in error_name:
        code = ErrorCode.BAD_GATEWAY
        status = 502
        error_type = ErrorType.NETWORK_ERROR
    elif "validation" in error_name or "value" in error_name:
        code = ErrorCode.BAD_REQUEST
        status = 400
        error_type = ErrorType.VALIDATION_ERROR
    elif "permission" in error_name or "access" in error_name:
        code = ErrorCode.FORBIDDEN
        status = 403
        error_type = ErrorType.AUTHORIZATION_ERROR
    elif "auth" in error_name:
        code = ErrorCode.UNAUTHORIZED
        status = 401
        error_type = ErrorType.AUTHENTICATION_ERROR
    elif "notfound" in error_name or "missing" in error_name:
        code = ErrorCode.NOT_FOUND
        status = 404
        error_type = ErrorType.CLIENT_ERROR
    else:
        code = ErrorCode.INTERNAL_SERVER_ERROR
        status = 500
        error_type = ErrorType.SERVER_ERROR
    
    return Error(
        code=code,
        detail=str(err),
        status=status,
        error_type=error_type,
        cause=err
    )


def as_error(err: Exception) -> Optional[Error]:
    """在错误链中查找 Error 类型 - 参考 go-micro As 函数"""
    if isinstance(err, Error):
        return err
    
    # 检查异常链
    current = err
    while current:
        if isinstance(current, Error):
            return current
        current = getattr(current, '__cause__', None)
    
    return None


def equal_errors(err1: Error, err2: Error) -> bool:
    """比较两个错误是否相等 - 参考 go-micro Equal 函数"""
    if not isinstance(err1, Error) or not isinstance(err2, Error):
        return False
    
    return (
        err1.code == err2.code and
        err1.detail == err2.detail and
        err1.status == err2.status
    )


# HTTP 状态码对应的错误创建函数
def bad_request(detail: str, **kwargs) -> Error:
    """400 错误请求"""
    return new_error(ErrorCode.BAD_REQUEST, detail, 400, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def unauthorized(detail: str, **kwargs) -> Error:
    """401 未授权"""
    return new_error(ErrorCode.UNAUTHORIZED, detail, 401, error_type=ErrorType.AUTHENTICATION_ERROR, **kwargs)


def forbidden(detail: str, **kwargs) -> Error:
    """403 禁止访问"""
    return new_error(ErrorCode.FORBIDDEN, detail, 403, error_type=ErrorType.AUTHORIZATION_ERROR, **kwargs)


def not_found(detail: str, **kwargs) -> Error:
    """404 未找到"""
    return new_error(ErrorCode.NOT_FOUND, detail, 404, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def method_not_allowed(detail: str, **kwargs) -> Error:
    """405 方法不允许"""
    return new_error(ErrorCode.METHOD_NOT_ALLOWED, detail, 405, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def timeout(detail: str, **kwargs) -> Error:
    """408 请求超时"""
    return new_error(ErrorCode.TIMEOUT, detail, 408, error_type=ErrorType.NETWORK_ERROR, **kwargs)


def conflict(detail: str, **kwargs) -> Error:
    """409 冲突"""
    return new_error(ErrorCode.CONFLICT, detail, 409, error_type=ErrorType.BUSINESS_ERROR, **kwargs)


def unprocessable_entity(detail: str, **kwargs) -> Error:
    """422 无法处理的实体"""
    return new_error(ErrorCode.UNPROCESSABLE_ENTITY, detail, 422, error_type=ErrorType.VALIDATION_ERROR, **kwargs)


def too_many_requests(detail: str, **kwargs) -> Error:
    """429 请求过多"""
    return new_error(ErrorCode.TOO_MANY_REQUESTS, detail, 429, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def precondition_failed(detail: str, **kwargs) -> Error:
    """412 前置条件失败"""
    return new_error(ErrorCode.PRECONDITION_FAILED, detail, 412, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def request_entity_too_large(detail: str, **kwargs) -> Error:
    """413 请求实体过大"""
    return new_error(ErrorCode.REQUEST_ENTITY_TOO_LARGE, detail, 413, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def unsupported_media_type(detail: str, **kwargs) -> Error:
    """415 不支持的媒体类型"""
    return new_error(ErrorCode.UNSUPPORTED_MEDIA_TYPE, detail, 415, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def expectation_failed(detail: str, **kwargs) -> Error:
    """417 期望失败"""
    return new_error(ErrorCode.EXPECTATION_FAILED, detail, 417, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def locked(detail: str, **kwargs) -> Error:
    """423 锁定"""
    return new_error(ErrorCode.LOCKED, detail, 423, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def failed_dependency(detail: str, **kwargs) -> Error:
    """424 依赖失败"""
    return new_error(ErrorCode.FAILED_DEPENDENCY, detail, 424, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def upgrade_required(detail: str, **kwargs) -> Error:
    """426 需要升级"""
    return new_error(ErrorCode.UPGRADE_REQUIRED, detail, 426, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def precondition_required(detail: str, **kwargs) -> Error:
    """428 需要前置条件"""
    return new_error(ErrorCode.PRECONDITION_REQUIRED, detail, 428, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def request_header_fields_too_large(detail: str, **kwargs) -> Error:
    """431 请求头字段过大"""
    return new_error(ErrorCode.REQUEST_HEADER_FIELDS_TOO_LARGE, detail, 431, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def unavailable_for_legal_reasons(detail: str, **kwargs) -> Error:
    """451 因法律原因不可用"""
    return new_error(ErrorCode.UNAVAILABLE_FOR_LEGAL_REASONS, detail, 451, error_type=ErrorType.CLIENT_ERROR, **kwargs)


def internal_server_error(detail: str, **kwargs) -> Error:
    """500 内部服务器错误"""
    return new_error(ErrorCode.INTERNAL_SERVER_ERROR, detail, 500, error_type=ErrorType.SERVER_ERROR, **kwargs)


def not_implemented(detail: str, **kwargs) -> Error:
    """501 未实现"""
    return new_error(ErrorCode.NOT_IMPLEMENTED, detail, 501, error_type=ErrorType.SERVER_ERROR, **kwargs)


def bad_gateway(detail: str, **kwargs) -> Error:
    """502 错误网关"""
    return new_error(ErrorCode.BAD_GATEWAY, detail, 502, error_type=ErrorType.NETWORK_ERROR, **kwargs)


def service_unavailable(detail: str, **kwargs) -> Error:
    """503 服务不可用"""
    return new_error(ErrorCode.SERVICE_UNAVAILABLE, detail, 503, error_type=ErrorType.SERVER_ERROR, **kwargs)


def gateway_timeout(detail: str, **kwargs) -> Error:
    """504 网关超时"""
    return new_error(ErrorCode.GATEWAY_TIMEOUT, detail, 504, error_type=ErrorType.NETWORK_ERROR, **kwargs)


def http_version_not_supported(detail: str, **kwargs) -> Error:
    """505 HTTP 版本不支持"""
    return new_error(ErrorCode.HTTP_VERSION_NOT_SUPPORTED, detail, 505, error_type=ErrorType.SERVER_ERROR, **kwargs)


def variant_also_negotiates(detail: str, **kwargs) -> Error:
    """506 变体也协商"""
    return new_error(ErrorCode.VARIANT_ALSO_NEGOTIATES, detail, 506, error_type=ErrorType.SERVER_ERROR, **kwargs)


def insufficient_storage(detail: str, **kwargs) -> Error:
    """507 存储不足"""
    return new_error(ErrorCode.INSUFFICIENT_STORAGE, detail, 507, error_type=ErrorType.SERVER_ERROR, **kwargs)


def loop_detected(detail: str, **kwargs) -> Error:
    """508 检测到循环"""
    return new_error(ErrorCode.LOOP_DETECTED, detail, 508, error_type=ErrorType.SERVER_ERROR, **kwargs)


def not_extended(detail: str, **kwargs) -> Error:
    """510 未扩展"""
    return new_error(ErrorCode.NOT_EXTENDED, detail, 510, error_type=ErrorType.SERVER_ERROR, **kwargs)


def network_authentication_required(detail: str, **kwargs) -> Error:
    """511 需要网络认证"""
    return new_error(ErrorCode.NETWORK_AUTHENTICATION_REQUIRED, detail, 511, error_type=ErrorType.AUTHENTICATION_ERROR, **kwargs)