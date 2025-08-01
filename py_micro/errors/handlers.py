"""错误处理器 - 错误处理逻辑和策略"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List, Callable, Union, Type
from dataclasses import dataclass, field
from contextvars import ContextVar
from contextlib import asynccontextmanager
from enum import Enum

from .errors import Error, MultiError
from .types import (
    ErrorContext, ErrorMetadata, RetryConfig, CircuitBreakerConfig,
    ErrorSeverity, ErrorCategory
)


class CircuitBreakerStateEnum(str, Enum):
    """熔断器状态枚举"""
    CLOSED = "closed"  # 关闭状态，正常处理请求
    OPEN = "open"  # 开启状态，拒绝请求
    HALF_OPEN = "half_open"  # 半开状态，尝试恢复


class ErrorHandler(ABC):
    """错误处理器接口"""
    
    @abstractmethod
    async def handle(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """处理错误
        
        Args:
            error: 要处理的错误
            context: 错误上下文
            
        Returns:
            处理后的错误，如果返回 None 表示错误已被处理
        """
        pass
    
    @abstractmethod
    def can_handle(self, error: Error) -> bool:
        """判断是否可以处理该错误"""
        pass
    
    @property
    @abstractmethod
    def priority(self) -> int:
        """处理器优先级，数字越小优先级越高"""
        pass


class BaseErrorHandler(ErrorHandler):
    """基础错误处理器"""
    
    def __init__(self, priority: int = 100):
        self._priority = priority
    
    @property
    def priority(self) -> int:
        return self._priority
    
    def can_handle(self, error: Error) -> bool:
        """默认可以处理所有错误"""
        return True
    
    async def handle(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """默认处理逻辑：记录错误并返回"""
        return error


class LoggingErrorHandler(BaseErrorHandler):
    """日志错误处理器"""
    
    def __init__(self, logger: Optional[logging.Logger] = None, priority: int = 10):
        super().__init__(priority)
        self.logger = logger or logging.getLogger(__name__)
    
    async def handle(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """记录错误日志"""
        log_data = {
            "error_id": error.id,
            "error_code": error.code,
            "error_detail": error.detail,
            "error_status": error.status,
            "error_type": error.error_type
        }
        
        if context:
            log_data.update({
                "request_id": context.request_id,
                "user_id": context.user_id,
                "trace_id": context.trace_id,
                "service_name": context.service_name
            })
        
        if error.metadata:
            log_data["metadata"] = error.metadata
        
        # 根据错误状态码选择日志级别
        if error.status >= 500:
            self.logger.error("Server error occurred", extra=log_data)
        elif error.status >= 400:
            self.logger.warning("Client error occurred", extra=log_data)
        else:
            self.logger.info("Error occurred", extra=log_data)
        
        return error


class MetricsErrorHandler(BaseErrorHandler):
    """指标错误处理器"""
    
    def __init__(self, priority: int = 20):
        super().__init__(priority)
        self.error_counts: Dict[str, int] = {}
        self.error_rates: Dict[str, List[float]] = {}
    
    async def handle(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """收集错误指标"""
        # 统计错误次数
        self.error_counts[error.code] = self.error_counts.get(error.code, 0) + 1
        
        # 记录错误时间戳
        current_time = time.time()
        if error.code not in self.error_rates:
            self.error_rates[error.code] = []
        
        self.error_rates[error.code].append(current_time)
        
        # 清理过期的时间戳（保留最近5分钟）
        cutoff_time = current_time - 300  # 5分钟
        self.error_rates[error.code] = [
            ts for ts in self.error_rates[error.code] if ts > cutoff_time
        ]
        
        return error
    
    def get_error_count(self, code: str) -> int:
        """获取错误次数"""
        return self.error_counts.get(code, 0)
    
    def get_error_rate(self, code: str, window_seconds: int = 300) -> float:
        """获取错误率（每秒）"""
        if code not in self.error_rates:
            return 0.0
        
        current_time = time.time()
        cutoff_time = current_time - window_seconds
        
        recent_errors = [
            ts for ts in self.error_rates[code] if ts > cutoff_time
        ]
        
        return len(recent_errors) / window_seconds


class RetryErrorHandler(BaseErrorHandler):
    """重试错误处理器"""
    
    def __init__(self, retry_config: RetryConfig, priority: int = 30):
        super().__init__(priority)
        self.retry_config = retry_config
        self.retry_attempts: Dict[str, int] = {}
    
    def can_handle(self, error: Error) -> bool:
        """判断是否可以重试"""
        error_id = error.id
        attempt = self.retry_attempts.get(error_id, 0)
        
        return self.retry_config.should_retry(
            error.code, error.status, attempt + 1
        )
    
    async def handle(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """处理重试逻辑"""
        error_id = error.id
        attempt = self.retry_attempts.get(error_id, 0) + 1
        self.retry_attempts[error_id] = attempt
        
        if not self.retry_config.should_retry(error.code, error.status, attempt):
            # 清理重试记录
            self.retry_attempts.pop(error_id, None)
            return error
        
        # 计算延迟时间
        delay = self.retry_config.get_delay(attempt)
        
        # 添加重试信息到错误元数据
        error.metadata.update({
            "retry_attempt": attempt,
            "retry_delay": delay,
            "max_attempts": self.retry_config.max_attempts
        })
        
        if delay > 0:
            await asyncio.sleep(delay)
        
        # 返回 None 表示错误已被处理（将进行重试）
        return None


@dataclass
class CircuitBreakerState:
    """熔断器状态数据"""
    state: CircuitBreakerStateEnum = CircuitBreakerStateEnum.CLOSED
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: float = 0.0
    last_success_time: float = 0.0
    next_attempt_time: float = 0.0


class CircuitBreakerErrorHandler(BaseErrorHandler):
    """熔断器错误处理器"""
    
    def __init__(self, config: CircuitBreakerConfig, priority: int = 40):
        super().__init__(priority)
        self.config = config
        self.states: Dict[str, CircuitBreakerState] = {}
    
    def _get_state(self, service_key: str) -> CircuitBreakerState:
        """获取服务的熔断器状态"""
        if service_key not in self.states:
            self.states[service_key] = CircuitBreakerState()
        return self.states[service_key]
    
    def _should_attempt(self, state: CircuitBreakerState) -> bool:
        """判断是否应该尝试请求"""
        current_time = time.time()
        
        if state.state == CircuitBreakerStateEnum.CLOSED:
            return True
        elif state.state == CircuitBreakerStateEnum.OPEN:
            if current_time >= state.next_attempt_time:
                state.state = CircuitBreakerStateEnum.HALF_OPEN
                state.success_count = 0
                return True
            return False
        else:  # HALF_OPEN
            return True
    
    def _record_success(self, state: CircuitBreakerState) -> None:
        """记录成功"""
        current_time = time.time()
        state.last_success_time = current_time
        
        if state.state == CircuitBreakerStateEnum.HALF_OPEN:
            state.success_count += 1
            if state.success_count >= self.config.success_threshold:
                state.state = CircuitBreakerStateEnum.CLOSED
                state.failure_count = 0
        elif state.state == CircuitBreakerStateEnum.CLOSED:
            state.failure_count = 0
    
    def _record_failure(self, state: CircuitBreakerState) -> None:
        """记录失败"""
        current_time = time.time()
        state.last_failure_time = current_time
        state.failure_count += 1
        
        if state.state == CircuitBreakerStateEnum.CLOSED:
            if state.failure_count >= self.config.failure_threshold:
                state.state = CircuitBreakerStateEnum.OPEN
                state.next_attempt_time = current_time + self.config.recovery_timeout
        elif state.state == CircuitBreakerStateEnum.HALF_OPEN:
            state.state = CircuitBreakerStateEnum.OPEN
            state.next_attempt_time = current_time + self.config.recovery_timeout
    
    def can_handle(self, error: Error) -> bool:
        """判断是否需要熔断处理"""
        # 只处理服务相关的错误
        return error.status >= 500 or error.code in [
            "service_unavailable", "timeout", "bad_gateway", "gateway_timeout"
        ]
    
    async def handle(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """处理熔断逻辑"""
        service_key = "default"
        if context and context.service_name:
            service_key = context.service_name
        
        state = self._get_state(service_key)
        
        # 记录失败
        self._record_failure(state)
        
        # 添加熔断信息到错误元数据
        error.metadata.update({
            "circuit_breaker_state": state.state,
            "failure_count": state.failure_count,
            "next_attempt_time": state.next_attempt_time
        })
        
        return error
    
    def is_circuit_open(self, service_key: str = "default") -> bool:
        """检查熔断器是否开启"""
        state = self._get_state(service_key)
        return not self._should_attempt(state)


class CompositeErrorHandler(BaseErrorHandler):
    """组合错误处理器"""
    
    def __init__(self, handlers: List[ErrorHandler], priority: int = 50):
        super().__init__(priority)
        self.handlers = sorted(handlers, key=lambda h: h.priority)
    
    def can_handle(self, error: Error) -> bool:
        """如果任何一个处理器可以处理，则返回 True"""
        return any(handler.can_handle(error) for handler in self.handlers)
    
    async def handle(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """依次调用所有可以处理该错误的处理器"""
        current_error = error
        
        for handler in self.handlers:
            if handler.can_handle(current_error):
                result = await handler.handle(current_error, context)
                if result is None:
                    # 错误已被处理
                    return None
                current_error = result
        
        return current_error


class ErrorHandlerChain:
    """错误处理器链"""
    
    def __init__(self):
        self.handlers: List[ErrorHandler] = []
    
    def add_handler(self, handler: ErrorHandler) -> 'ErrorHandlerChain':
        """添加处理器"""
        self.handlers.append(handler)
        self.handlers.sort(key=lambda h: h.priority)
        return self
    
    def remove_handler(self, handler: ErrorHandler) -> 'ErrorHandlerChain':
        """移除处理器"""
        if handler in self.handlers:
            self.handlers.remove(handler)
        return self
    
    async def handle(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """处理错误"""
        current_error = error
        
        for handler in self.handlers:
            if handler.can_handle(current_error):
                result = await handler.handle(current_error, context)
                if result is None:
                    # 错误已被处理
                    return None
                current_error = result
        
        return current_error


class ErrorHandlerManager:
    """错误处理器管理器"""
    
    def __init__(self):
        self.handlers: Dict[str, ErrorHandler] = {}
        self.default_chain = ErrorHandlerChain()
        self._setup_default_handlers()
    
    def _setup_default_handlers(self):
        """设置默认处理器"""
        # 添加默认的日志处理器
        logging_handler = LoggingErrorHandler(priority=10)
        self.register_handler("logging", logging_handler)
        
        # 添加默认的指标处理器
        metrics_handler = MetricsErrorHandler(priority=20)
        self.register_handler("metrics", metrics_handler)
    
    def register_handler(self, name: str, handler: ErrorHandler) -> None:
        """注册错误处理器"""
        self.handlers[name] = handler
        self.default_chain.add_handler(handler)
    
    def unregister_handler(self, name: str) -> None:
        """注销错误处理器"""
        if name in self.handlers:
            handler = self.handlers.pop(name)
            self.default_chain.remove_handler(handler)
    
    def get_handler(self, name: str) -> Optional[ErrorHandler]:
        """获取错误处理器"""
        return self.handlers.get(name)
    
    def get_handlers(self) -> Dict[str, ErrorHandler]:
        """获取所有错误处理器"""
        return self.handlers.copy()
    
    def clear_handlers(self) -> None:
        """清空所有处理器"""
        self.handlers.clear()
        self.default_chain = ErrorHandlerChain()
    
    async def handle_error(self, error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
        """处理错误"""
        return await self.default_chain.handle(error, context)


# 全局错误处理器管理器
error_handler_manager = ErrorHandlerManager()

# 上下文变量
_error_handler_context: ContextVar[Optional[ErrorHandler]] = ContextVar(
    'error_handler_context', default=None
)


# 便捷函数
async def handle_error(error: Error, context: Optional[ErrorContext] = None) -> Optional[Error]:
    """处理错误"""
    # 检查上下文中是否有特定的处理器
    handler = _error_handler_context.get()
    if handler and handler.can_handle(error):
        return await handler.handle(error, context)
    
    # 使用全局处理器管理器
    return await error_handler_manager.handle_error(error, context)


def register_error_handler(name: str, handler: ErrorHandler) -> None:
    """注册错误处理器"""
    error_handler_manager.register_handler(name, handler)


def unregister_error_handler(name: str) -> None:
    """注销错误处理器"""
    error_handler_manager.unregister_handler(name)


def get_error_handlers() -> Dict[str, ErrorHandler]:
    """获取所有错误处理器"""
    return error_handler_manager.get_handlers()


def clear_error_handlers() -> None:
    """清空所有处理器"""
    error_handler_manager.clear_handlers()


@asynccontextmanager
async def with_error_handler(handler: ErrorHandler):
    """错误处理器上下文管理器"""
    token = _error_handler_context.set(handler)
    try:
        yield
    finally:
        _error_handler_context.reset(token)


@asynccontextmanager
async def error_handler_context(handler: ErrorHandler):
    """错误处理器上下文管理器（别名）"""
    async with with_error_handler(handler):
        yield