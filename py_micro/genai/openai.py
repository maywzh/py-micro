"""OpenAI implementation for py-micro GenAI.

Provides OpenAI API integration.
"""

import asyncio
import json
from typing import Any, Dict, List, Optional, AsyncIterator
import openai
from .genai import GenAI, Request, Response


class OpenAI(GenAI):
    """OpenAI implementation of GenAI interface."""
    
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, **kwargs):
        self.api_key = api_key
        self.base_url = base_url or "https://api.openai.com/v1"
        self.default_model = kwargs.get("model", "gpt-3.5-turbo")
        self._client = None
    
    def _get_client(self):
        """Get or create OpenAI client."""
        if self._client is None:
            self._client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url
            )
        return self._client
    
    async def generate(self, request: Request) -> Response:
        """Generate text using OpenAI API."""
        try:
            client = self._get_client()
            
            # Prepare messages
            if request.messages:
                messages = request.messages
            else:
                messages = [{"role": "user", "content": request.prompt}]
            
            # Make API call
            response = await client.chat.completions.create(
                model=request.model or self.default_model,
                messages=messages,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                top_p=request.top_p,
                stream=False
            )
            
            return Response(
                text=response.choices[0].message.content,
                model=response.model,
                usage={
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                } if response.usage else None
            )
            
        except Exception as e:
            return Response(
                text="",
                error=str(e)
            )
    
    async def generate_stream(self, request: Request) -> AsyncIterator[Response]:
        """Generate text as a stream using OpenAI API."""
        try:
            client = self._get_client()
            
            # Prepare messages
            if request.messages:
                messages = request.messages
            else:
                messages = [{"role": "user", "content": request.prompt}]
            
            # Make streaming API call
            stream = await client.chat.completions.create(
                model=request.model or self.default_model,
                messages=messages,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                top_p=request.top_p,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield Response(
                        text=chunk.choices[0].delta.content,
                        model=chunk.model
                    )
                    
        except Exception as e:
            yield Response(
                text="",
                error=str(e)
            )
    
    async def embed(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate embeddings using OpenAI API."""
        try:
            client = self._get_client()
            
            response = await client.embeddings.create(
                model=model or "text-embedding-ada-002",
                input=text
            )
            
            return response.data[0].embedding
            
        except Exception as e:
            # Return dummy embedding on error
            return [0.0] * 1536
    
    def string(self) -> str:
        """Return string representation."""
        return "openai"


def New(**kwargs) -> OpenAI:
    """Create a new OpenAI GenAI instance."""
    return OpenAI(**kwargs)