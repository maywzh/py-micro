"""Request implementation for py-micro."""

from typing import Any

from .client import Request, RequestOptions, CodecWriter


class RpcRequest(Request):
    """RpcRequest implements the Request interface."""

    def __init__(self, service: str, endpoint: str, body: Any, content_type: str, opts: RequestOptions):
        self._service = service
        self._endpoint = endpoint
        self._body = body
        self._content_type = content_type
        self._stream = opts.stream

    def service(self) -> str:
        return self._service

    def method(self) -> str:
        return self._endpoint

    def endpoint(self) -> str:
        return self._endpoint

    def content_type(self) -> str:
        return self._content_type

    def body(self) -> Any:
        return self._body

    def codec(self) -> CodecWriter:
        # This will be set by the client when making the call
        return getattr(self, '_codec', None)

    def stream(self) -> bool:
        return self._stream