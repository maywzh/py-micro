from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

class Server(ABC):
    pass

class Request:
    pass

class Response:
    pass

class Handler(ABC):
    @abstractmethod
    def handle(self, req: Request) -> Response:
        pass

class BaseServer(ABC):
    @abstractmethod
    def start(self):
        pass

    @abstractmethod
    def stop(self):
        pass