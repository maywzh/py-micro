"""NoOp implementation for py-micro GenAI.

Provides a no-operation GenAI implementation for testing and development.
"""

import asyncio
from typing import Any, Dict, List, Optional, AsyncIterator
from .genai import GenAI, Request, Response


class NoOp(GenAI):
    """No-operation GenAI implementation."""
    
    def __init__(self, **kwargs):
        self.default_model = kwargs.get("model", "noop-model")
    
    async def generate(self, request: Request) -> Response:
        """Generate a simple echo response."""
        return Response(
            text=f"NoOp Echo: {request.prompt}",
            model=request.model or self.default_model,
            usage={
                "prompt_tokens": len(request.prompt.split()),
                "completion_tokens": len(request.prompt.split()) + 2,
                "total_tokens": len(request.prompt.split()) * 2 + 2
            }
        )
    
    async def generate_stream(self, request: Request) -> AsyncIterator[Response]:
        """Generate a simple streaming echo response."""
        words = ["NoOp", "Echo:"] + request.prompt.split()
        
        for i, word in enumerate(words):
            await asyncio.sleep(0.1)  # Simulate streaming delay
            yield Response(
                text=word + (" " if i < len(words) - 1 else ""),
                model=request.model or self.default_model
            )
    
    async def embed(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate dummy embeddings based on text hash."""
        # Create a simple hash-based embedding
        text_hash = hash(text)
        embedding_size = 768  # Standard embedding size
        
        # Generate deterministic "embedding" based on hash
        embedding = []
        for i in range(embedding_size):
            value = ((text_hash + i) % 1000) / 1000.0 - 0.5  # Normalize to [-0.5, 0.5]
            embedding.append(value)
        
        return embedding
    
    def string(self) -> str:
        """Return string representation."""
        return "noop"


def New(**kwargs) -> NoOp:
    """Create a new NoOp GenAI instance."""
    return NoOp(**kwargs)