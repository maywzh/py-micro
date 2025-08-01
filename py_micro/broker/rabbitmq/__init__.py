"""RabbitMQ broker implementation for py-micro.

This module provides RabbitMQ broker implementation that is compatible
with the go-micro broker interface.
"""

from .rabbitmq import (
    RabbitMQBroker,
    RabbitMQSubscriber,
    RabbitMQPublication,
    new_broker as new_rabbitmq_broker,
)

# Import new modules for 1:1 alignment with go-micro
from .auth import (
    Authentication,
    ExternalAuthentication,
    new_external_authentication,
)

from .channel import (
    RabbitMQChannel,
    new_rabbit_channel,
)

from .connection import (
    RabbitMQConn,
    Exchange,
    MQExchangeType,
    new_rabbit_mq_conn,
    DEFAULT_EXCHANGE,
    DEFAULT_RABBIT_URL,
    DEFAULT_PREFETCH_COUNT,
    DEFAULT_PREFETCH_GLOBAL,
    DEFAULT_REQUEUE_ON_ERROR,
    DEFAULT_CONFIRM_PUBLISH,
    DEFAULT_WITHOUT_EXCHANGE,
)

from .context import (
    set_subscribe_option,
    set_broker_option,
    set_server_subscriber_option,
    set_publish_option,
    get_context,
    set_context,
    with_context,
    get_context_value,
    set_context_value,
)

from .options import (
    # Exchange types and classes
    MQExchangeType,
    Exchange,
    
    # Broker options
    DurableQueue,
    DurableExchange,
    Headers,
    QueueArguments,
    RequeueOnError,
    ExchangeName,
    WithoutExchange,
    ExchangeType,
    PrefetchCount,
    PrefetchGlobal,
    ConfirmPublish,
    ExternalAuth,
    
    # Publish options
    DeliveryMode,
    Priority,
    ContentType,
    ContentEncoding,
    CorrelationID,
    ReplyTo,
    Expiration,
    MessageId,
    Timestamp,
    TypeMsg,
    UserID,
    AppID,
    
    # Subscribe options
    SubscribeContext,
    AckOnSuccess,
    
    # Server options (for compatibility)
    ServerDurableQueue,
    ServerAckOnSuccess,
    
    # Client options (for compatibility)
    PublishDeliveryMode,
)

__all__ = [
    # Core classes
    "RabbitMQBroker",
    "RabbitMQSubscriber", 
    "RabbitMQPublication",
    "new_rabbitmq_broker",
    
    # Authentication classes
    "Authentication",
    "ExternalAuthentication",
    "new_external_authentication",
    
    # Channel classes
    "RabbitMQChannel",
    "new_rabbit_channel",
    
    # Connection classes
    "RabbitMQConn",
    "new_rabbit_mq_conn",
    "DEFAULT_EXCHANGE",
    "DEFAULT_RABBIT_URL",
    "DEFAULT_PREFETCH_COUNT",
    "DEFAULT_PREFETCH_GLOBAL",
    "DEFAULT_REQUEUE_ON_ERROR",
    "DEFAULT_CONFIRM_PUBLISH",
    "DEFAULT_WITHOUT_EXCHANGE",
    
    # Context functions
    "set_subscribe_option",
    "set_broker_option",
    "set_server_subscriber_option",
    "set_publish_option",
    "get_context",
    "set_context",
    "with_context",
    "get_context_value",
    "set_context_value",
    
    # Exchange types and classes
    "MQExchangeType",
    "Exchange",
    
    # Broker options
    "DurableQueue",
    "DurableExchange",
    "Headers",
    "QueueArguments",
    "RequeueOnError",
    "ExchangeName",
    "WithoutExchange",
    "ExchangeType",
    "PrefetchCount",
    "PrefetchGlobal",
    "ConfirmPublish",
    "ExternalAuth",
    
    # Publish options
    "DeliveryMode",
    "Priority",
    "ContentType",
    "ContentEncoding",
    "CorrelationID",
    "ReplyTo",
    "Expiration",
    "MessageId",
    "Timestamp",
    "TypeMsg",
    "UserID",
    "AppID",
    
    # Subscribe options
    "SubscribeContext",
    "AckOnSuccess",
    
    # Server options (for compatibility)
    "ServerDurableQueue",
    "ServerAckOnSuccess",
    
    # Client options (for compatibility)
    "PublishDeliveryMode",
]