from typing import Any, Dict

class Message:
    def __init__(self, topic: str, body: Any, headers: Dict[str, str], content_type: str):
        self.topic = topic
        self.body = body
        self.headers = headers
        self.content_type = content_type

class RpcMessage(Message):
    pass