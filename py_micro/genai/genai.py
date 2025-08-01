"""GenAI core implementation for py-micro.

Provides generative AI interface and base implementations.
"""

import asyncio
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union, AsyncIterator
from dataclasses import dataclass
from enum import Enum


class ModelType(Enum):
    """Supported model types."""
    TEXT = "text"
    CHAT = "chat"
    EMBEDDING = "embedding"
    IMAGE = "image"


@dataclass
class Request:
    """GenAI request."""
    model: str
    prompt: str
    messages: Optional[List[Dict[str, str]]] = None
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    stream: bool = False
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class Response:
    """GenAI response."""
    text: str
    usage: Optional[Dict[str, int]] = None
    model: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class GenAI(ABC):
    """GenAI interface for generative AI providers."""
    
    @abstractmethod
    async def generate(self, request: Request) -> Response:
        """Generate text based on the request."""
        pass
    
    @abstractmethod
    async def generate_stream(self, request: Request) -> AsyncIterator[Response]:
        """Generate text as a stream."""
        pass
    
    @abstractmethod
    async def embed(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate embeddings for text."""
        pass
    
    @abstractmethod
    def string(self) -> str:
        """Return string representation."""
        pass


class NoOpGenAI(GenAI):
    """No-operation GenAI implementation for testing."""
    
    async def generate(self, request: Request) -> Response:
        """Generate a simple response."""
        return Response(
            text=f"Echo: {request.prompt}",
            model=request.model,
            usage={"prompt_tokens": len(request.prompt.split()), "completion_tokens": 2}
        )
    
    async def generate_stream(self, request: Request) -> AsyncIterator[Response]:
        """Generate a simple streaming response."""
        words = request.prompt.split()
        for i, word in enumerate(words):
            yield Response(
                text=word + (" " if i < len(words) - 1 else ""),
                model=request.model
            )
    
    async def embed(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate dummy embeddings."""
        # Return dummy embedding vector
        return [0.1] * 1536  # OpenAI embedding size
    
    def string(self) -> str:
        """Return string representation."""
        return "noop"


# Type alias for options
Option = Callable[[GenAI], None]


def New(provider: str = "noop", **kwargs) -> GenAI:
    """Create a new GenAI instance."""
    if provider == "noop":
        return NoOpGenAI()
    elif provider == "openai":
        from .openai import OpenAI
        return OpenAI(**kwargs)
    elif provider == "gemini":
        from .gemini import Gemini
        return Gemini(**kwargs)
    else:
        raise ValueError(f"Unknown GenAI provider: {provider}")


# Default GenAI instance
DefaultGenAI: Optional[GenAI] = None


def get_default_genai() -> GenAI:
    """Get or create the default GenAI instance."""
    global DefaultGenAI
    if DefaultGenAI is None:
        DefaultGenAI = New("noop")
    return DefaultGenAI


def set_default_genai(genai: GenAI) -> None:
    """Set the default GenAI instance."""
    global DefaultGenAI
    DefaultGenAI = genai