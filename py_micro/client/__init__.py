from .client import (
    Client,
    Request,
    Response,
    Message,
    Stream,
    CallOption,
    PublishOption,
    MessageOption,
    RequestOption,
    new_request,
    new_message,
    new_stream,
    call,
    publish,
    string,
)
from .options import (
    Options,
    CallOptions,
    PublishOptions,
    MessageOptions,
    RequestOptions,
    with_address,
    with_backoff,
    with_retries,
    with_request_timeout,
    with_dial_timeout,
    with_stream_timeout,
    with_content_type,
    with_router,
    with_exchange,
    with_select_option,
    with_call_wrapper,
    with_retry,
    with_conn_close,
    with_service_token,
    with_cache,
    with_message_content_type,
)
from .rpc_client import new_rpc_client
from .http_client import create_http_client
from .http_request import create_get_request, create_post_request
from .pool import create_client_pool
from .factory import create_client_with_middleware

def New(client_type: str = "rpc", **kwargs) -> Client:
    """Create a new client instance."""
    if client_type == "rpc":
        return new_rpc_client(**kwargs)
    else:
        raise ValueError(f"Unknown client type: {client_type}")


# Set the default client
DefaultClient = new_rpc_client()

__all__ = [
    "New",
    "create_http_client",
    "create_get_request",
    "create_post_request",
    "create_client_pool",
    "create_client_with_middleware",
    "Client",
    "Request",
    "Response",
    "Message",
    "Stream",
    "CallOption",
    "PublishOption",
    "MessageOption",
    "RequestOption",
    "new_request",
    "new_message",
    "new_stream",
    "call",
    "publish",
    "string",
    "Options",
    "CallOptions",
    "PublishOptions",
    "MessageOptions",
    "RequestOptions",
    "with_address",
    "with_backoff",
    "with_retries",
    "with_request_timeout",
    "with_dial_timeout",
    "with_stream_timeout",
    "with_content_type",
    "with_router",
    "with_exchange",
    "with_select_option",
    "with_call_wrapper",
    "with_retry",
    "with_conn_close",
    "with_service_token",
    "with_cache",
    "with_message_content_type",
    "new_rpc_client",
    "DefaultClient",
]
