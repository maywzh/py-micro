"""Response implementation for py-micro."""

from typing import Dict

from .client import Response
from ..codec import Codec


class RpcResponse(Response):
    """RpcResponse implements the Response interface."""

    def __init__(self, codec: Codec, header: Dict[str, str], body: bytes):
        self._codec = codec
        self._header = header
        self._body = body

    def codec(self) -> Codec:
        return self._codec

    def header(self) -> Dict[str, str]:
        return self._header

    def read(self) -> bytes:
        return self._body