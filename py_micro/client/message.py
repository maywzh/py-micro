"""Message implementation for py-micro."""

from typing import Any, Dict

from .client import Message, MessageOptions


class RpcMessage(Message):
    """RpcMessage implements the Message interface."""

    def __init__(self, topic: str, payload: Any, content_type: str = ""):
        self._topic = topic
        self._payload = payload
        self._content_type = content_type

    def topic(self) -> str:
        return self._topic

    def payload(self) -> Any:
        return self._payload

    def content_type(self) -> str:
        return self._content_type