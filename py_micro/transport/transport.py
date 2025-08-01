"""Core transport interfaces and models for py-micro."""

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Optional, Any, Callable, Tuple, List
from datetime import datetime


@dataclass
class TransportMessage:
    """Transport message."""
    id: str
    topic: str
    body: bytes
    headers: Dict[str, str] = field(default_factory=dict)
    timestamp: Optional[datetime] = None
    source: str = ""
    destination: str = ""
    
    def __post_init__(self):
        """Post-initialization processing."""
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class Socket:
    """Transport socket."""
    id: str
    local: str
    remote: str
    timeout: int = 30
    secure: bool = False
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class Listener:
    """Transport listener."""
    addr: str
    secure: bool = False
    metadata: Dict[str, str] = field(default_factory=dict)


class Transport(ABC):
    """Abstract transport interface."""
    
    @abstractmethod
    async def init(self, **kwargs) -> None:
        """Initialize transport."""
        pass
    
    @abstractmethod
    async def options(self) -> Dict[str, Any]:
        """Get transport options."""
        pass
    
    @abstractmethod
    async def dial(self, addr: str, **kwargs) -> Socket:
        """Dial to an address."""
        pass
    
    @abstractmethod
    async def listen(self, addr: str, **kwargs) -> Listener:
        """Listen on an address."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return the name of the implementation."""
        pass


class Client(ABC):
    """Transport client interface."""
    
    @abstractmethod
    async def send(self, message: TransportMessage) -> None:
        """Send message."""
        pass
    
    @abstractmethod
    async def recv(self) -> TransportMessage:
        """Receive message."""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close client."""
        pass


class Server(ABC):
    """Transport server interface."""
    
    @abstractmethod
    async def accept(self, handler: Callable[[Socket], None]) -> None:
        """Accept connections."""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close server."""
        pass


class Stream(ABC):
    """Transport stream interface."""
    
    @abstractmethod
    async def send(self, message: TransportMessage) -> None:
        """Send message."""
        pass
    
    @abstractmethod
    async def recv(self) -> TransportMessage:
        """Receive message."""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close stream."""
        pass


class Codec(ABC):
    """Transport codec interface."""
    
    @abstractmethod
    def marshal(self, data: Any) -> bytes:
        """Marshal data to bytes."""
        pass
    
    @abstractmethod
    def unmarshal(self, data: bytes) -> Any:
        """Unmarshal bytes to data."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return codec name."""
        pass


class JSONCodec(Codec):
    """JSON codec implementation."""
    
    def marshal(self, data: Any) -> bytes:
        """Marshal data to JSON bytes."""
        import json
        return json.dumps(data).encode('utf-8')
    
    def unmarshal(self, data: bytes) -> Any:
        """Unmarshal JSON bytes to data."""
        import json
        return json.loads(data.decode('utf-8'))
    
    def string(self) -> str:
        """Return codec name."""
        return "json"


class ProtobufCodec(Codec):
    """Protobuf codec implementation."""
    
    def marshal(self, data: Any) -> bytes:
        """Marshal data to protobuf bytes."""
        if hasattr(data, 'SerializeToString'):
            return data.SerializeToString()
        raise ValueError("Data must be a protobuf message")
    
    def unmarshal(self, data: bytes) -> Any:
        """Unmarshal protobuf bytes to data."""
        # This would need the specific protobuf message type
        raise NotImplementedError("Protobuf unmarshal requires message type")
    
    def string(self) -> str:
        """Return codec name."""
        return "protobuf"


class BytesCodec(Codec):
    """Bytes codec implementation."""
    
    def marshal(self, data: Any) -> bytes:
        """Marshal data to bytes."""
        if isinstance(data, bytes):
            return data
        elif isinstance(data, str):
            return data.encode('utf-8')
        else:
            return str(data).encode('utf-8')
    
    def unmarshal(self, data: bytes) -> Any:
        """Unmarshal bytes to data."""
        return data
    
    def string(self) -> str:
        """Return codec name."""
        return "bytes"


# Default codec registry
_codecs: Dict[str, Codec] = {
    'json': JSONCodec(),
    'protobuf': ProtobufCodec(),
    'bytes': BytesCodec(),
}


def get_codec(name: str) -> Codec:
    """Get codec by name."""
    codec = _codecs.get(name)
    if codec is None:
        raise ValueError(f"Unknown codec: {name}")
    return codec


def register_codec(name: str, codec: Codec) -> None:
    """Register a codec."""
    _codecs[name] = codec


def list_codecs() -> List[str]:
    """List available codecs."""
    return list(_codecs.keys())