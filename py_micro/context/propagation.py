"""上下文传播 - 提供跨服务的上下文传递功能"""

import json
import base64
from typing import Dict, Any, Optional, Protocol, List, Union
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

from .context import Context, get_context, set_context
from .metadata import Metadata, get_metadata, set_metadata, CommonKeys


class Propagator(Protocol):
    """上下文传播器接口"""
    
    def inject(self, context: Context, carrier: Dict[str, str]) -> None:
        """将上下文注入到载体中"""
        ...
    
    def extract(self, carrier: Dict[str, str]) -> Optional[Context]:
        """从载体中提取上下文"""
        ...
    
    def fields(self) -> List[str]:
        """返回传播器使用的字段列表"""
        ...


class BasePropagator(ABC):
    """基础传播器"""
    
    @abstractmethod
    def inject(self, context: Context, carrier: Dict[str, str]) -> None:
        """将上下文注入到载体中"""
        pass
    
    @abstractmethod
    def extract(self, carrier: Dict[str, str]) -> Optional[Context]:
        """从载体中提取上下文"""
        pass
    
    @abstractmethod
    def fields(self) -> List[str]:
        """返回传播器使用的字段列表"""
        pass


class TraceContextPropagator(BasePropagator):
    """W3C Trace Context 传播器"""
    
    TRACEPARENT_HEADER = "traceparent"
    TRACESTATE_HEADER = "tracestate"
    
    def inject(self, context: Context, carrier: Dict[str, str]) -> None:
        """注入追踪上下文"""
        trace_id = context.get_value("trace_id")
        span_id = context.get_value("span_id")
        
        if trace_id and span_id:
            # 构造 traceparent: version-trace_id-span_id-flags
            traceparent = f"00-{trace_id}-{span_id}-01"
            carrier[self.TRACEPARENT_HEADER] = traceparent
        
        # 处理 tracestate
        tracestate = context.get_value("tracestate")
        if tracestate:
            carrier[self.TRACESTATE_HEADER] = tracestate
    
    def extract(self, carrier: Dict[str, str]) -> Optional[Context]:
        """提取追踪上下文"""
        traceparent = carrier.get(self.TRACEPARENT_HEADER)
        if not traceparent:
            return None
        
        try:
            # 解析 traceparent: version-trace_id-span_id-flags
            parts = traceparent.split("-")
            if len(parts) != 4:
                return None
            
            version, trace_id, span_id, flags = parts
            if version != "00":
                return None
            
            context = Context()
            context = context.with_value("trace_id", trace_id)
            context = context.with_value("span_id", span_id)
            context = context.with_value("trace_flags", flags)
            
            # 处理 tracestate
            tracestate = carrier.get(self.TRACESTATE_HEADER)
            if tracestate:
                context = context.with_value("tracestate", tracestate)
            
            return context
        
        except Exception:
            return None
    
    def fields(self) -> List[str]:
        return [self.TRACEPARENT_HEADER, self.TRACESTATE_HEADER]


class B3Propagator(BasePropagator):
    """B3 传播器（Zipkin 格式）"""
    
    B3_TRACE_ID_HEADER = "X-B3-TraceId"
    B3_SPAN_ID_HEADER = "X-B3-SpanId"
    B3_PARENT_SPAN_ID_HEADER = "X-B3-ParentSpanId"
    B3_SAMPLED_HEADER = "X-B3-Sampled"
    B3_FLAGS_HEADER = "X-B3-Flags"
    
    def inject(self, context: Context, carrier: Dict[str, str]) -> None:
        """注入 B3 上下文"""
        trace_id = context.get_value("trace_id")
        span_id = context.get_value("span_id")
        parent_span_id = context.get_value("parent_span_id")
        
        if trace_id:
            carrier[self.B3_TRACE_ID_HEADER] = trace_id
        
        if span_id:
            carrier[self.B3_SPAN_ID_HEADER] = span_id
        
        if parent_span_id:
            carrier[self.B3_PARENT_SPAN_ID_HEADER] = parent_span_id
        
        # 默认采样
        carrier[self.B3_SAMPLED_HEADER] = "1"
    
    def extract(self, carrier: Dict[str, str]) -> Optional[Context]:
        """提取 B3 上下文"""
        trace_id = carrier.get(self.B3_TRACE_ID_HEADER)
        if not trace_id:
            return None
        
        context = Context()
        context = context.with_value("trace_id", trace_id)
        
        span_id = carrier.get(self.B3_SPAN_ID_HEADER)
        if span_id:
            context = context.with_value("span_id", span_id)
        
        parent_span_id = carrier.get(self.B3_PARENT_SPAN_ID_HEADER)
        if parent_span_id:
            context = context.with_value("parent_span_id", parent_span_id)
        
        sampled = carrier.get(self.B3_SAMPLED_HEADER)
        if sampled:
            context = context.with_value("sampled", sampled == "1")
        
        return context
    
    def fields(self) -> List[str]:
        return [
            self.B3_TRACE_ID_HEADER,
            self.B3_SPAN_ID_HEADER,
            self.B3_PARENT_SPAN_ID_HEADER,
            self.B3_SAMPLED_HEADER,
            self.B3_FLAGS_HEADER
        ]


class PyMicroPropagator(BasePropagator):
    """Py-Micro 自定义传播器"""
    
    CONTEXT_HEADER = "X-PyMicro-Context"
    REQUEST_ID_HEADER = "X-Request-Id"
    CORRELATION_ID_HEADER = "X-Correlation-Id"
    
    def inject(self, context: Context, carrier: Dict[str, str]) -> None:
        """注入 Py-Micro 上下文"""
        # 注入请求ID和关联ID
        if context.request_id:
            carrier[self.REQUEST_ID_HEADER] = context.request_id
        
        if context.correlation_id:
            carrier[self.CORRELATION_ID_HEADER] = context.correlation_id
        
        # 序列化完整上下文
        try:
            context_data = {
                'request_id': context.request_id,
                'correlation_id': context.correlation_id,
                'created_at': context.created_at.isoformat(),
                'deadline': context.deadline.isoformat() if context.deadline else None,
                'timeout': context.timeout,
                'values': context.values,
                'cancelled': context.cancelled,
                'cancel_reason': context.cancel_reason
            }
            
            # Base64 编码
            context_json = json.dumps(context_data, ensure_ascii=False)
            context_b64 = base64.b64encode(context_json.encode('utf-8')).decode('ascii')
            carrier[self.CONTEXT_HEADER] = context_b64
        
        except Exception:
            # 如果序列化失败，只传递基本信息
            pass
    
    def extract(self, carrier: Dict[str, str]) -> Optional[Context]:
        """提取 Py-Micro 上下文"""
        # 尝试从完整上下文恢复
        context_b64 = carrier.get(self.CONTEXT_HEADER)
        if context_b64:
            try:
                context_json = base64.b64decode(context_b64).decode('utf-8')
                context_data = json.loads(context_json)
                return Context.from_dict(context_data)
            except Exception:
                pass
        
        # 从基本头部信息创建上下文
        request_id = carrier.get(self.REQUEST_ID_HEADER)
        correlation_id = carrier.get(self.CORRELATION_ID_HEADER)
        
        if request_id or correlation_id:
            return Context(
                request_id=request_id,
                correlation_id=correlation_id
            )
        
        return None
    
    def fields(self) -> List[str]:
        return [
            self.CONTEXT_HEADER,
            self.REQUEST_ID_HEADER,
            self.CORRELATION_ID_HEADER
        ]


class MetadataPropagator(BasePropagator):
    """元数据传播器"""
    
    def __init__(self, prefix: str = "X-Meta-"):
        self.prefix = prefix
    
    def inject(self, context: Context, carrier: Dict[str, str]) -> None:
        """注入元数据"""
        if context.metadata:
            for key, value in context.metadata.items():
                # 如果键不是以前缀开头，添加前缀
                if not key.startswith(self.prefix):
                    header_key = f"{self.prefix}{key}"
                else:
                    header_key = key
                carrier[header_key] = value
    
    def extract(self, carrier: Dict[str, str]) -> Optional[Context]:
        """提取元数据"""
        metadata = Metadata()
        found_metadata = False
        
        for key, value in carrier.items():
            if key.startswith(self.prefix):
                # 移除前缀
                meta_key = key[len(self.prefix):]
                metadata.set(meta_key, value)
                found_metadata = True
        
        if found_metadata:
            context = Context(metadata=metadata)
            return context
        
        return None
    
    def fields(self) -> List[str]:
        # 元数据传播器的字段是动态的
        return []


class CompositePropagator(BasePropagator):
    """组合传播器"""
    
    def __init__(self, propagators: List[BasePropagator]):
        self.propagators = propagators
    
    def inject(self, context: Context, carrier: Dict[str, str]) -> None:
        """使用所有传播器注入上下文"""
        for propagator in self.propagators:
            propagator.inject(context, carrier)
    
    def extract(self, carrier: Dict[str, str]) -> Optional[Context]:
        """使用所有传播器提取上下文并合并"""
        base_context = None
        
        for propagator in self.propagators:
            extracted_context = propagator.extract(carrier)
            if extracted_context:
                if base_context is None:
                    base_context = extracted_context
                else:
                    # 合并上下文
                    base_context = self._merge_contexts(base_context, extracted_context)
        
        return base_context
    
    def fields(self) -> List[str]:
        """返回所有传播器的字段"""
        all_fields = []
        for propagator in self.propagators:
            all_fields.extend(propagator.fields())
        return list(set(all_fields))  # 去重
    
    def _merge_contexts(self, base: Context, other: Context) -> Context:
        """合并两个上下文"""
        # 使用 base 作为基础，用 other 的非空值覆盖
        merged = base.copy()
        
        if other.request_id and not merged.request_id:
            merged.request_id = other.request_id
        
        if other.correlation_id and not merged.correlation_id:
            merged.correlation_id = other.correlation_id
        
        if other.deadline and not merged.deadline:
            merged.deadline = other.deadline
        
        if other.timeout and not merged.timeout:
            merged.timeout = other.timeout
        
        # 合并值
        for key, value in other.values.items():
            if key not in merged.values:
                merged.values[key] = value
        
        # 合并元数据
        if other.metadata:
            if merged.metadata is None:
                merged.metadata = other.metadata.copy()
            else:
                merged.metadata.update(other.metadata, overwrite=False)
        
        return merged


@dataclass
class PropagationConfig:
    """传播配置"""
    
    # 启用的传播器
    trace_context: bool = True
    b3: bool = False
    pymicro: bool = True
    metadata: bool = True
    
    # 元数据传播器配置
    metadata_prefix: str = "X-Meta-"
    
    # 自定义传播器
    custom_propagators: List[BasePropagator] = field(default_factory=list)


class PropagationManager:
    """传播管理器"""
    
    def __init__(self, config: Optional[PropagationConfig] = None):
        self.config = config or PropagationConfig()
        self._propagator = self._create_propagator()
    
    def _create_propagator(self) -> BasePropagator:
        """创建组合传播器"""
        propagators = []
        
        if self.config.trace_context:
            propagators.append(TraceContextPropagator())
        
        if self.config.b3:
            propagators.append(B3Propagator())
        
        if self.config.pymicro:
            propagators.append(PyMicroPropagator())
        
        if self.config.metadata:
            propagators.append(MetadataPropagator(self.config.metadata_prefix))
        
        # 添加自定义传播器
        propagators.extend(self.config.custom_propagators)
        
        if len(propagators) == 1:
            return propagators[0]
        else:
            return CompositePropagator(propagators)
    
    def inject(self, context: Optional[Context] = None, carrier: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        """注入上下文到载体"""
        if context is None:
            context = get_context()
        
        if context is None:
            return carrier or {}
        
        if carrier is None:
            carrier = {}
        
        self._propagator.inject(context, carrier)
        return carrier
    
    def extract(self, carrier: Dict[str, str]) -> Optional[Context]:
        """从载体提取上下文"""
        return self._propagator.extract(carrier)
    
    def inject_to_metadata(self, context: Optional[Context] = None) -> Metadata:
        """注入上下文到元数据"""
        carrier = self.inject(context)
        metadata = Metadata(carrier)
        return metadata
    
    def extract_from_metadata(self, metadata: Metadata) -> Optional[Context]:
        """从元数据提取上下文"""
        carrier = metadata.to_dict()
        return self.extract(carrier)
    
    def propagate_context(self, carrier: Dict[str, str]) -> Context:
        """传播上下文（提取并设置为当前上下文）"""
        context = self.extract(carrier)
        if context:
            set_context(context)
            return context
        else:
            # 如果没有提取到上下文，创建新的
            context = Context()
            set_context(context)
            return context
    
    def get_fields(self) -> List[str]:
        """获取传播器使用的字段列表"""
        return self._propagator.fields()


# 全局传播管理器
propagation_manager = PropagationManager()


# 便捷函数
def inject_context(context: Optional[Context] = None, carrier: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """注入上下文到载体"""
    return propagation_manager.inject(context, carrier)


def extract_context(carrier: Dict[str, str]) -> Optional[Context]:
    """从载体提取上下文"""
    return propagation_manager.extract(carrier)


def propagate_context(carrier: Dict[str, str]) -> Context:
    """传播上下文"""
    return propagation_manager.propagate_context(carrier)


def inject_to_metadata(context: Optional[Context] = None) -> Metadata:
    """注入上下文到元数据"""
    return propagation_manager.inject_to_metadata(context)


def extract_from_metadata(metadata: Metadata) -> Optional[Context]:
    """从元数据提取上下文"""
    return propagation_manager.extract_from_metadata(metadata)


def configure_propagation(config: PropagationConfig) -> None:
    """配置传播管理器"""
    global propagation_manager
    propagation_manager = PropagationManager(config)


def get_propagation_fields() -> List[str]:
    """获取传播字段列表"""
    return propagation_manager.get_fields()