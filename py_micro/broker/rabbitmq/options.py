"""RabbitMQ broker options for py-micro.

This module provides RabbitMQ-specific options that can be used
to configure the RabbitMQ broker behavior.
"""

import time
from enum import Enum
from typing import Any, Dict, Callable
from .. import broker


class MQExchangeType(Enum):
    """RabbitMQ exchange types."""
    DIRECT = "direct"
    FANOUT = "fanout"
    TOPIC = "topic"
    HEADERS = "headers"


class Exchange:
    """RabbitMQ exchange configuration."""
    
    def __init__(self, name: str, type: MQExchangeType = MQExchangeType.TOPIC, durable: bool = False):
        self.name = name
        self.type = type
        self.durable = durable


# Option keys for internal use
class DurableQueueKey:
    pass

class HeadersKey:
    pass

class QueueArgumentsKey:
    pass

class PrefetchCountKey:
    pass

class PrefetchGlobalKey:
    pass

class ConfirmPublishKey:
    pass

class ExchangeKey:
    pass

class ExchangeTypeKey:
    pass

class WithoutExchangeKey:
    pass

class RequeueOnErrorKey:
    pass

class DeliveryModeKey:
    pass

class PriorityKey:
    pass

class ContentTypeKey:
    pass

class ContentEncodingKey:
    pass

class CorrelationIDKey:
    pass

class ReplyToKey:
    pass

class ExpirationKey:
    pass

class MessageIDKey:
    pass

class TimestampKey:
    pass

class TypeMsgKey:
    pass

class UserIDKey:
    pass

class AppIDKey:
    pass

class ExternalAuthKey:
    pass

class DurableExchangeKey:
    pass

class AckSuccessKey:
    pass


# Broker options
def DurableQueue() -> broker.SubscribeOption:
    """Create a durable queue when subscribing."""
    def set_option(options: Dict[str, Any]) -> None:
        options['durable_queue'] = True
    return set_option


def DurableExchange() -> broker.Option:
    """Set the exchange to be durable."""
    def set_option(options: Dict[str, Any]) -> None:
        options['durable_exchange'] = True
    return set_option


def Headers(headers: Dict[str, Any]) -> broker.SubscribeOption:
    """Add headers used by the headers exchange."""
    def set_option(options: Dict[str, Any]) -> None:
        options['headers'] = headers
    return set_option


def QueueArguments(args: Dict[str, Any]) -> broker.SubscribeOption:
    """Set arguments for queue creation."""
    def set_option(options: Dict[str, Any]) -> None:
        options['queue_args'] = args
    return set_option


def RequeueOnError() -> broker.SubscribeOption:
    """Requeue message on error."""
    def set_option(options: Dict[str, Any]) -> None:
        options['requeue_on_error'] = True
    return set_option


def ExchangeName(name: str) -> broker.Option:
    """Set the exchange name."""
    def set_option(options: Dict[str, Any]) -> None:
        options['exchange_name'] = name
    return set_option


def WithoutExchange() -> broker.Option:
    """Use the RabbitMQ default exchange (no custom exchange)."""
    def set_option(options: Dict[str, Any]) -> None:
        options['without_exchange'] = True
    return set_option


def ExchangeType(exchange_type: MQExchangeType) -> broker.Option:
    """Set the RabbitMQ exchange type."""
    def set_option(options: Dict[str, Any]) -> None:
        options['exchange_type'] = exchange_type
    return set_option


def PrefetchCount(count: int) -> broker.Option:
    """Set the prefetch count for QoS."""
    def set_option(options: Dict[str, Any]) -> None:
        options['prefetch_count'] = count
    return set_option


def PrefetchGlobal() -> broker.Option:
    """Set prefetch to be global."""
    def set_option(options: Dict[str, Any]) -> None:
        options['prefetch_global'] = True
    return set_option


def ConfirmPublish() -> broker.Option:
    """Ensure all published messages are confirmed by waiting for ack/nack."""
    def set_option(options: Dict[str, Any]) -> None:
        options['confirm_publish'] = True
    return set_option


# Publish options
def DeliveryMode(mode: int) -> broker.PublishOption:
    """Set message delivery mode (1=non-persistent, 2=persistent)."""
    def set_option(options: Dict[str, Any]) -> None:
        options['delivery_mode'] = mode
    return set_option


def Priority(priority: int) -> broker.PublishOption:
    """Set message priority (0-255)."""
    def set_option(options: Dict[str, Any]) -> None:
        options['priority'] = priority
    return set_option


def ContentType(content_type: str) -> broker.PublishOption:
    """Set message content type."""
    def set_option(options: Dict[str, Any]) -> None:
        options['content_type'] = content_type
    return set_option


def ContentEncoding(encoding: str) -> broker.PublishOption:
    """Set message content encoding."""
    def set_option(options: Dict[str, Any]) -> None:
        options['content_encoding'] = encoding
    return set_option


def CorrelationID(correlation_id: str) -> broker.PublishOption:
    """Set message correlation ID."""
    def set_option(options: Dict[str, Any]) -> None:
        options['correlation_id'] = correlation_id
    return set_option


def ReplyTo(reply_to: str) -> broker.PublishOption:
    """Set message reply-to address."""
    def set_option(options: Dict[str, Any]) -> None:
        options['reply_to'] = reply_to
    return set_option


def Expiration(expiration: str) -> broker.PublishOption:
    """Set message expiration time."""
    def set_option(options: Dict[str, Any]) -> None:
        options['expiration'] = expiration
    return set_option


def MessageId(message_id: str) -> broker.PublishOption:
    """Set message ID."""
    def set_option(options: Dict[str, Any]) -> None:
        options['message_id'] = message_id
    return set_option


def Timestamp(timestamp: float) -> broker.PublishOption:
    """Set message timestamp."""
    def set_option(options: Dict[str, Any]) -> None:
        options['timestamp'] = timestamp
    return set_option


def TypeMsg(msg_type: str) -> broker.PublishOption:
    """Set message type."""
    def set_option(options: Dict[str, Any]) -> None:
        options['type'] = msg_type
    return set_option


def UserID(user_id: str) -> broker.PublishOption:
    """Set message user ID."""
    def set_option(options: Dict[str, Any]) -> None:
        options['user_id'] = user_id
    return set_option


def AppID(app_id: str) -> broker.PublishOption:
    """Set message application ID."""
    def set_option(options: Dict[str, Any]) -> None:
        options['app_id'] = app_id
    return set_option


def ExternalAuth() -> broker.Option:
    """Enable external authentication."""
    def set_option(options: Dict[str, Any]) -> None:
        options['external_auth'] = True
    return set_option


# Subscribe options
def SubscribeContext(context: Dict[str, Any]) -> broker.SubscribeOption:
    """Set subscription context."""
    def set_option(options: Dict[str, Any]) -> None:
        options['context'] = context
    return set_option


def AckOnSuccess() -> broker.SubscribeOption:
    """Automatically acknowledge message on successful processing."""
    def set_option(options: Dict[str, Any]) -> None:
        options['ack_on_success'] = True
    return set_option


# Client publish options (for compatibility)
def PublishDeliveryMode(mode: int) -> Callable:
    """Set delivery mode for client publish operations."""
    def set_option(options: Dict[str, Any]) -> None:
        options['delivery_mode'] = mode
    return set_option


# Server subscriber options (for compatibility)
def ServerDurableQueue() -> Callable:
    """Provide durable queue option for server subscribers."""
    def set_option(options: Dict[str, Any]) -> None:
        options['durable_queue'] = True
    return set_option


def ServerAckOnSuccess() -> Callable:
    """Export AckOnSuccess for server subscribers."""
    def set_option(options: Dict[str, Any]) -> None:
        options['ack_on_success'] = True
    return set_option