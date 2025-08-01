"""统一配置系统 - 类似 Go-Micro 的 Options 模式"""

from typing import Optional, Dict, Any, Callable, TypeVar, List
from pydantic import BaseModel
from abc import ABC, abstractmethod

# 类型定义
T = TypeVar('T')
Option = Callable[[T], None]


class BaseOptions(BaseModel):
    """基础配置选项"""
    
    class Config:
        arbitrary_types_allowed = True
        extra = "allow"


class ServiceOptions(BaseOptions):
    """服务配置选项"""
    
    name: str
    version: str = "1.0.0"
    address: str = "localhost:0"
    metadata: Dict[str, str] = {}
    
    # 组件配置
    broker: Optional[Any] = None
    registry: Optional[Any] = None
    transport: Optional[Any] = None
    client: Optional[Any] = None
    server: Optional[Any] = None
    auth: Optional[Any] = None
    config: Optional[Any] = None
    logger: Optional[Any] = None
    selector: Optional[Any] = None
    
    # 高级配置
    wrappers: List[Any] = []
    context: Optional[Dict[str, Any]] = None
    
    # 生命周期钩子
    before_start: List[Callable] = []
    after_start: List[Callable] = []
    before_stop: List[Callable] = []
    after_stop: List[Callable] = []


class BrokerOptions(BaseOptions):
    """消息代理配置选项"""
    
    address: str = "localhost:4222"
    codec: Optional[Any] = None
    tls_config: Optional[Dict[str, Any]] = None
    auth: Optional[Dict[str, str]] = None
    context: Optional[Dict[str, Any]] = None
    
    # NATS 特定配置
    servers: List[str] = []
    user: Optional[str] = None
    password: Optional[str] = None
    token: Optional[str] = None
    
    # 连接配置
    max_reconnect: int = 60
    reconnect_wait: float = 2.0
    timeout: float = 2.0


class RegistryOptions(BaseOptions):
    """注册中心配置选项"""
    
    address: str = "localhost:8500"
    timeout: float = 5.0
    secure: bool = False
    tls_config: Optional[Dict[str, Any]] = None
    
    # Consul 特定配置
    token: Optional[str] = None
    datacenter: Optional[str] = None
    
    # 服务注册配置
    ttl: int = 30
    interval: int = 10


class ClientOptions(BaseOptions):
    """客户端配置选项"""
    
    timeout: float = 5.0
    retries: int = 3
    retry_delay: float = 1.0
    
    # 连接池配置
    pool_size: int = 10
    pool_ttl: int = 60
    
    # 负载均衡
    selector: Optional[Any] = None
    
    # 中间件
    wrappers: List[Any] = []


class ServerOptions(BaseOptions):
    """服务器配置选项"""
    
    address: str = "localhost:0"
    advertise: Optional[str] = None
    
    # gRPC 配置
    max_workers: int = 10
    max_message_size: int = 4 * 1024 * 1024  # 4MB
    
    # 中间件
    wrappers: List[Any] = []
    
    # TLS 配置
    tls_config: Optional[Dict[str, Any]] = None


# 函数式选项模式实现
def with_broker(broker: Any) -> Option[ServiceOptions]:
    """设置消息代理"""
    def apply(opts: ServiceOptions) -> None:
        opts.broker = broker
    return apply


def with_registry(registry: Any) -> Option[ServiceOptions]:
    """设置注册中心"""
    def apply(opts: ServiceOptions) -> None:
        opts.registry = registry
    return apply


def with_transport(transport: Any) -> Option[ServiceOptions]:
    """设置传输层"""
    def apply(opts: ServiceOptions) -> None:
        opts.transport = transport
    return apply


def with_client(client: Any) -> Option[ServiceOptions]:
    """设置客户端"""
    def apply(opts: ServiceOptions) -> None:
        opts.client = client
    return apply


def with_server(server: Any) -> Option[ServiceOptions]:
    """设置服务器"""
    def apply(opts: ServiceOptions) -> None:
        opts.server = server
    return apply


def with_auth(auth: Any) -> Option[ServiceOptions]:
    """设置认证"""
    def apply(opts: ServiceOptions) -> None:
        opts.auth = auth
    return apply


def with_logger(logger: Any) -> Option[ServiceOptions]:
    """设置日志器"""
    def apply(opts: ServiceOptions) -> None:
        opts.logger = logger
    return apply


def with_address(address: str) -> Option[ServiceOptions]:
    """设置服务地址"""
    def apply(opts: ServiceOptions) -> None:
        opts.address = address
    return apply


def with_version(version: str) -> Option[ServiceOptions]:
    """设置服务版本"""
    def apply(opts: ServiceOptions) -> None:
        opts.version = version
    return apply


def with_metadata(metadata: Dict[str, str]) -> Option[ServiceOptions]:
    """设置元数据"""
    def apply(opts: ServiceOptions) -> None:
        opts.metadata.update(metadata)
    return apply


def with_wrapper(wrapper: Any) -> Option[ServiceOptions]:
    """添加中间件"""
    def apply(opts: ServiceOptions) -> None:
        opts.wrappers.append(wrapper)
    return apply


def with_before_start(hook: Callable) -> Option[ServiceOptions]:
    """添加启动前钩子"""
    def apply(opts: ServiceOptions) -> None:
        opts.before_start.append(hook)
    return apply


def with_after_start(hook: Callable) -> Option[ServiceOptions]:
    """添加启动后钩子"""
    def apply(opts: ServiceOptions) -> None:
        opts.after_start.append(hook)
    return apply


def with_before_stop(hook: Callable) -> Option[ServiceOptions]:
    """添加停止前钩子"""
    def apply(opts: ServiceOptions) -> None:
        opts.before_stop.append(hook)
    return apply


def with_after_stop(hook: Callable) -> Option[ServiceOptions]:
    """添加停止后钩子"""
    def apply(opts: ServiceOptions) -> None:
        opts.after_stop.append(hook)
    return apply


# Broker 选项函数
def with_broker_address(address: str) -> Option[BrokerOptions]:
    """设置 Broker 地址"""
    def apply(opts: BrokerOptions) -> None:
        opts.address = address
    return apply


def with_broker_auth(user: str, password: str) -> Option[BrokerOptions]:
    """设置 Broker 认证"""
    def apply(opts: BrokerOptions) -> None:
        opts.user = user
        opts.password = password
    return apply


def with_broker_tls(tls_config: Dict[str, Any]) -> Option[BrokerOptions]:
    """设置 Broker TLS 配置"""
    def apply(opts: BrokerOptions) -> None:
        opts.tls_config = tls_config
    return apply


# Registry 选项函数
def with_registry_address(address: str) -> Option[RegistryOptions]:
    """设置 Registry 地址"""
    def apply(opts: RegistryOptions) -> None:
        opts.address = address
    return apply


def with_registry_timeout(timeout: float) -> Option[RegistryOptions]:
    """设置 Registry 超时"""
    def apply(opts: RegistryOptions) -> None:
        opts.timeout = timeout
    return apply


def with_registry_ttl(ttl: int) -> Option[RegistryOptions]:
    """设置服务 TTL"""
    def apply(opts: RegistryOptions) -> None:
        opts.ttl = ttl
    return apply


# 选项应用器
class OptionsApplier:
    """选项应用器 - 用于应用函数式选项"""
    
    @staticmethod
    def apply_options(options: T, *option_funcs: Option[T]) -> T:
        """应用选项函数到配置对象"""
        for option_func in option_funcs:
            option_func(options)
        return options


__all__ = [
    "BaseOptions",
    "ServiceOptions",
    "BrokerOptions",
    "RegistryOptions",
    "ClientOptions",
    "ServerOptions",
    "Option",
    "with_broker",
    "with_registry",
    "with_transport",
    "with_client",
    "with_server",
    "with_auth",
    "with_logger",
    "with_address",
    "with_version",
    "with_metadata",
    "with_wrapper",
    "with_before_start",
    "with_after_start",
    "with_before_stop",
    "with_after_stop",
    "with_broker_address",
    "with_broker_auth",
    "with_broker_tls",
    "with_registry_address",
    "with_registry_timeout",
    "with_registry_ttl",
    "OptionsApplier"
]