"""Stream implementation for py-micro."""

import contextvars
from typing import Any, Optional

from .client import Request, Response, Stream


class RpcStream(Stream):
    """RpcStream implements the Stream interface."""

    def __init__(self, context: contextvars.Context, request: Request):
        self._context = context
        self._request = request
        self._closed = False
        self._err: Optional[Exception] = None

    def context(self) -> contextvars.Context:
        return self._context

    def request(self) -> Request:
        return self._request

    def response(self) -> Response:
        # This needs to be implemented to return a proper response
        raise NotImplementedError()

    async def send(self, msg: Any) -> None:
        # This needs to be implemented
        raise NotImplementedError()

    async def recv(self, msg: Any) -> None:
        # This needs to be implemented
        raise NotImplementedError()

    def error(self) -> Optional[Exception]:
        return self._err

    def close(self) -> None:
        self._closed = True

    def close_send(self) -> None:
        # This needs to be implemented
        raise NotImplementedError()