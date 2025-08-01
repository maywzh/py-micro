from typing import Any
from ...client import Message, MessageOption, MessageOptions


class grpcEvent(Message):
    """GRPC event message implementation."""
    
    def __init__(self, topic: str, payload: Any, content_type: str):
        self.topic_name = topic
        self.content_type_value = content_type
        self.payload_value = payload
    
    def content_type(self) -> str:
        """Get the content type of the message."""
        return self.content_type_value
    
    def topic(self) -> str:
        """Get the topic of the message."""
        return self.topic_name
    
    def payload(self) -> Any:
        """Get the payload of the message."""
        return self.payload_value


def new_grpc_event(topic: str, payload: Any, content_type: str, *opts: MessageOption) -> Message:
    """Create a new GRPC event message."""
    options = MessageOptions()
    
    # Apply options
    for opt in opts:
        opt(options)
    
    # Use content type from options if provided
    if len(options.content_type) > 0:
        content_type = options.content_type
    
    return grpcEvent(topic, payload, content_type)