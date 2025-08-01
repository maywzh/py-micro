"""Client interface for py-micro."""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Optional
import contextvars

from ..codec import codec

# Forward declarations for type hinting
class Client:
    pass

class Message:
    pass

class Request:
    pass

class Stream:
    pass

class Options:
    pass

class CallOptions:
    pass

class PublishOptions:
    pass

class MessageOptions:
    pass

class RequestOptions:
    pass

# Import codec interfaces
CodecWriter = codec.Writer
CodecReader = codec.Reader


# Option types
Option = Callable[[Options], None]
CallOption = Callable[[CallOptions], None]
PublishOption = Callable[[PublishOptions], None]
MessageOption = Callable[[MessageOptions], None]
RequestOption = Callable[[RequestOptions], None]


class Router(ABC):
    """Router manages request routing."""
    @abstractmethod
    async def send_request(self, ctx: contextvars.Context, req: Request) -> 'Response':
        pass


class Closer(ABC):
    """Closer handle client close."""
    @abstractmethod
    def close_send(self) -> None:
        pass


class Stream(Closer, ABC):
    """Stream is the interface for a bidirectional synchronous stream."""
    @abstractmethod
    def context(self) -> contextvars.Context:
        pass

    @abstractmethod
    def request(self) -> Request:
        pass

    @abstractmethod
    def response(self) -> 'Response':
        pass

    @abstractmethod
    async def send(self, msg: Any) -> None:
        pass

    @abstractmethod
    async def recv(self, msg: Any) -> None:
        pass

    @abstractmethod
    def error(self) -> Optional[Exception]:
        pass

    @abstractmethod
    def close(self) -> None:
        pass


class Response(ABC):
    """Response is the response received from a service."""
    @abstractmethod
    def codec(self) -> CodecReader:
        pass

    @abstractmethod
    def header(self) -> Dict[str, str]:
        pass

    @abstractmethod
    def read(self) -> bytes:
        pass


class Request(ABC):
    """Request is the interface for a synchronous request used by Call or Stream."""
    @abstractmethod
    def service(self) -> str:
        pass

    @abstractmethod
    def method(self) -> str:
        pass

    @abstractmethod
    def endpoint(self) -> str:
        pass

    @abstractmethod
    def content_type(self) -> str:
        pass

    @abstractmethod
    def body(self) -> Any:
        pass

    @abstractmethod
    def codec(self) -> CodecWriter:
        pass

    @abstractmethod
    def stream(self) -> bool:
        pass


class Message(ABC):
    """Message is the interface for publishing asynchronously."""
    @abstractmethod
    def topic(self) -> str:
        pass

    @abstractmethod
    def payload(self) -> Any:
        pass

    @abstractmethod
    def content_type(self) -> str:
        pass


class Client(ABC):
    """Client is the interface used to make requests to services."""
    @abstractmethod
    def init(self, *opts: Option) -> None:
        pass

    @abstractmethod
    def options(self) -> Options:
        pass

    @abstractmethod
    def new_message(self, topic: str, msg: Any, *opts: MessageOption) -> Message:
        pass

    @abstractmethod
    def new_request(self, service: str, endpoint: str, req: Any, *opts: RequestOption) -> Request:
        pass

    @abstractmethod
    async def call(self, ctx: contextvars.Context, req: Request, rsp: Any, *opts: CallOption) -> Optional[Exception]:
        pass

    @abstractmethod
    async def stream(self, ctx: contextvars.Context, req: Request, *opts: CallOption) -> Stream:
        pass

    @abstractmethod
    async def publish(self, ctx: contextvars.Context, msg: Message, *opts: PublishOption) -> Optional[Exception]:
        pass

    @abstractmethod
    def __str__(self) -> str:
        pass

from py_micro.client.rpc_client import new_rpc_client

# Global variables similar to Go's
NewClient: Callable[..., Client] = new_rpc_client
DefaultClient: Client = new_rpc_client()

# Module-level functions that use the DefaultClient
async def call(ctx: contextvars.Context, request: Request, response: Any, *opts: CallOption) -> Optional[Exception]:
    return await DefaultClient.call(ctx, request, response, *opts)

async def publish(ctx: contextvars.Context, msg: Message, *opts: PublishOption) -> Optional[Exception]:
    return await DefaultClient.publish(ctx, msg, *opts)

def new_message(topic: str, payload: Any, *opts: MessageOption) -> Message:
    return DefaultClient.new_message(topic, payload, *opts)

def new_request(service: str, endpoint: str, request: Any, *req_opts: RequestOption) -> Request:
    return DefaultClient.new_request(service, endpoint, request, *req_opts)


async def new_stream(ctx: contextvars.Context, request: Request, *opts: CallOption) -> Stream:
    return await DefaultClient.stream(ctx, request, *opts)


def string() -> str:
    return DefaultClient.__str__()