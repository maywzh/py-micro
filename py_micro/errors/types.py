"""错误类型定义 - 错误相关的数据类型和配置"""

from typing import Optional, Dict, Any, List, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta


class ErrorSeverity(str, Enum):
    """错误严重程度"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(str, Enum):
    """错误分类"""
    BUSINESS = "business"  # 业务逻辑错误
    TECHNICAL = "technical"  # 技术错误
    SECURITY = "security"  # 安全错误
    PERFORMANCE = "performance"  # 性能错误
    INTEGRATION = "integration"  # 集成错误
    DATA = "data"  # 数据错误
    CONFIGURATION = "configuration"  # 配置错误
    INFRASTRUCTURE = "infrastructure"  # 基础设施错误


@dataclass
class ErrorInfo:
    """错误信息"""
    code: str
    message: str
    severity: ErrorSeverity = ErrorSeverity.MEDIUM
    category: ErrorCategory = ErrorCategory.TECHNICAL
    recoverable: bool = True
    retry_after: Optional[int] = None  # 重试间隔（秒）
    documentation_url: Optional[str] = None
    support_contact: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            "code": self.code,
            "message": self.message,
            "severity": self.severity,
            "category": self.category,
            "recoverable": self.recoverable
        }
        
        if self.retry_after is not None:
            result["retry_after"] = self.retry_after
        
        if self.documentation_url:
            result["documentation_url"] = self.documentation_url
        
        if self.support_contact:
            result["support_contact"] = self.support_contact
        
        return result


@dataclass
class ErrorContext:
    """错误上下文信息"""
    request_id: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    trace_id: Optional[str] = None
    span_id: Optional[str] = None
    service_name: Optional[str] = None
    service_version: Optional[str] = None
    environment: Optional[str] = None
    region: Optional[str] = None
    instance_id: Optional[str] = None
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    request_path: Optional[str] = None
    request_method: Optional[str] = None
    request_headers: Optional[Dict[str, str]] = None
    custom_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {}
        
        for key, value in self.__dict__.items():
            if value is not None:
                result[key] = value
        
        return result
    
    def add_custom_data(self, key: str, value: Any) -> 'ErrorContext':
        """添加自定义数据"""
        self.custom_data[key] = value
        return self
    
    def merge(self, other: 'ErrorContext') -> 'ErrorContext':
        """合并另一个错误上下文"""
        for key, value in other.__dict__.items():
            if value is not None and getattr(self, key) is None:
                setattr(self, key, value)
        
        # 合并自定义数据
        self.custom_data.update(other.custom_data)
        return self


@dataclass
class ErrorMetadata:
    """错误元数据"""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    hostname: Optional[str] = None
    process_id: Optional[int] = None
    thread_id: Optional[int] = None
    correlation_id: Optional[str] = None
    causation_id: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    labels: Dict[str, str] = field(default_factory=dict)
    metrics: Dict[str, Union[int, float]] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            "timestamp": self.timestamp.isoformat() + "Z"
        }
        
        for key, value in self.__dict__.items():
            if key != "timestamp" and value is not None:
                if isinstance(value, (list, dict)) and len(value) == 0:
                    continue
                result[key] = value
        
        return result
    
    def add_tag(self, tag: str) -> 'ErrorMetadata':
        """添加标签"""
        if tag not in self.tags:
            self.tags.append(tag)
        return self
    
    def add_label(self, key: str, value: str) -> 'ErrorMetadata':
        """添加标签"""
        self.labels[key] = value
        return self
    
    def add_metric(self, key: str, value: Union[int, float]) -> 'ErrorMetadata':
        """添加指标"""
        self.metrics[key] = value
        return self


class RetryPolicy(str, Enum):
    """重试策略"""
    NONE = "none"  # 不重试
    FIXED = "fixed"  # 固定间隔
    LINEAR = "linear"  # 线性递增
    EXPONENTIAL = "exponential"  # 指数退避
    RANDOM = "random"  # 随机间隔
    CUSTOM = "custom"  # 自定义策略


@dataclass
class RetryConfig:
    """重试配置"""
    policy: RetryPolicy = RetryPolicy.EXPONENTIAL
    max_attempts: int = 3
    initial_delay: float = 1.0  # 初始延迟（秒）
    max_delay: float = 60.0  # 最大延迟（秒）
    multiplier: float = 2.0  # 指数退避倍数
    jitter: bool = True  # 是否添加随机抖动
    retry_on_codes: List[str] = field(default_factory=lambda: [
        "timeout", "service_unavailable", "bad_gateway", "gateway_timeout"
    ])
    retry_on_status: List[int] = field(default_factory=lambda: [
        408, 429, 502, 503, 504
    ])
    custom_retry_func: Optional[Callable] = None
    
    def should_retry(self, error_code: str, status_code: int, attempt: int) -> bool:
        """判断是否应该重试"""
        if attempt >= self.max_attempts:
            return False
        
        if self.custom_retry_func:
            return self.custom_retry_func(error_code, status_code, attempt)
        
        return (
            error_code in self.retry_on_codes or
            status_code in self.retry_on_status
        )
    
    def get_delay(self, attempt: int) -> float:
        """获取重试延迟"""
        if self.policy == RetryPolicy.NONE:
            return 0.0
        elif self.policy == RetryPolicy.FIXED:
            delay = self.initial_delay
        elif self.policy == RetryPolicy.LINEAR:
            delay = self.initial_delay * attempt
        elif self.policy == RetryPolicy.EXPONENTIAL:
            delay = self.initial_delay * (self.multiplier ** (attempt - 1))
        elif self.policy == RetryPolicy.RANDOM:
            import random
            delay = random.uniform(self.initial_delay, self.max_delay)
        else:
            delay = self.initial_delay
        
        # 限制最大延迟
        delay = min(delay, self.max_delay)
        
        # 添加随机抖动
        if self.jitter:
            import random
            jitter_range = delay * 0.1
            delay += random.uniform(-jitter_range, jitter_range)
        
        return max(0.0, delay)


@dataclass
class CircuitBreakerConfig:
    """熔断器配置"""
    failure_threshold: int = 5  # 失败阈值
    recovery_timeout: float = 60.0  # 恢复超时（秒）
    expected_recovery_time: float = 30.0  # 预期恢复时间（秒）
    monitor_window: float = 300.0  # 监控窗口（秒）
    success_threshold: int = 3  # 成功阈值（半开状态下）
    failure_rate_threshold: float = 0.5  # 失败率阈值
    min_requests: int = 10  # 最小请求数
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
            "expected_recovery_time": self.expected_recovery_time,
            "monitor_window": self.monitor_window,
            "success_threshold": self.success_threshold,
            "failure_rate_threshold": self.failure_rate_threshold,
            "min_requests": self.min_requests
        }


# 预定义的错误信息
ERROR_INFO_REGISTRY: Dict[str, ErrorInfo] = {
    "bad_request": ErrorInfo(
        code="bad_request",
        message="The request is invalid or malformed",
        severity=ErrorSeverity.LOW,
        category=ErrorCategory.BUSINESS,
        recoverable=True
    ),
    "unauthorized": ErrorInfo(
        code="unauthorized",
        message="Authentication is required",
        severity=ErrorSeverity.MEDIUM,
        category=ErrorCategory.SECURITY,
        recoverable=True
    ),
    "forbidden": ErrorInfo(
        code="forbidden",
        message="Access is denied",
        severity=ErrorSeverity.MEDIUM,
        category=ErrorCategory.SECURITY,
        recoverable=False
    ),
    "not_found": ErrorInfo(
        code="not_found",
        message="The requested resource was not found",
        severity=ErrorSeverity.LOW,
        category=ErrorCategory.BUSINESS,
        recoverable=False
    ),
    "timeout": ErrorInfo(
        code="timeout",
        message="The request timed out",
        severity=ErrorSeverity.MEDIUM,
        category=ErrorCategory.PERFORMANCE,
        recoverable=True,
        retry_after=5
    ),
    "internal_server_error": ErrorInfo(
        code="internal_server_error",
        message="An internal server error occurred",
        severity=ErrorSeverity.HIGH,
        category=ErrorCategory.TECHNICAL,
        recoverable=True,
        retry_after=10
    ),
    "service_unavailable": ErrorInfo(
        code="service_unavailable",
        message="The service is temporarily unavailable",
        severity=ErrorSeverity.HIGH,
        category=ErrorCategory.INFRASTRUCTURE,
        recoverable=True,
        retry_after=30
    )
}


def get_error_info(code: str) -> Optional[ErrorInfo]:
    """获取错误信息"""
    return ERROR_INFO_REGISTRY.get(code)


def register_error_info(error_info: ErrorInfo) -> None:
    """注册错误信息"""
    ERROR_INFO_REGISTRY[error_info.code] = error_info


def unregister_error_info(code: str) -> None:
    """注销错误信息"""
    ERROR_INFO_REGISTRY.pop(code, None)