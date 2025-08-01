from typing import Optional

from ..broker import Message as BrokerMessage
from ..transport import Message as TransportMessage
from ..transport import headers

class event:
    """Event is a broker event we handle on the server transport."""
    
    def __init__(self):
        self.err: Optional[Exception] = None
        self.message: Optional[BrokerMessage] = None
    
    def Ack(self) -> Optional[Exception]:
        """Ack acknowledges the event.
        
        Returns:
            None as there is no ack support
        """
        # there is no ack support
        return None
    
    def Message(self) -> BrokerMessage:
        """Message returns the broker message.
        
        Returns:
            The broker message
        """
        return self.message
    
    def Error(self) -> Optional[Exception]:
        """Error returns any error associated with the event.
        
        Returns:
            The error if any
        """
        return self.err
    
    def Topic(self) -> str:
        """Topic returns the topic for the event.
        
        Returns:
            The topic string from message headers
        """
        if self.message and self.message.Header:
            return self.message.Header.get(headers.Message, "")
        return ""

def newEvent(msg: TransportMessage) -> event:
    """Create a new event from a transport message.
    
    Args:
        msg: Transport message to create event from
        
    Returns:
        New event instance
    """
    e = event()
    e.message = BrokerMessage(
        Header=msg.header.copy() if msg.header else {},
        Body=msg.body
    )
    return e