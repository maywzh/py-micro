"""Gemini implementation for py-micro GenAI.

Provides Google Gemini API integration.
"""

import asyncio
import json
from typing import Any, Dict, List, Optional, AsyncIterator
from .genai import GenAI, Request, Response


class Gemini(GenAI):
    """Gemini implementation of GenAI interface."""
    
    def __init__(self, api_key: Optional[str] = None, **kwargs):
        self.api_key = api_key
        self.default_model = kwargs.get("model", "gemini-pro")
        self._client = None
    
    def _get_client(self):
        """Get or create Gemini client."""
        if self._client is None:
            import google.generativeai as genai
            if self.api_key:
                genai.configure(api_key=self.api_key)
            self._client = genai
        return self._client
    
    async def generate(self, request: Request) -> Response:
        """Generate text using Gemini API."""
        try:
            client = self._get_client()
            model = client.GenerativeModel(request.model or self.default_model)
            
            # Prepare prompt
            if request.messages:
                # Convert messages to Gemini format
                prompt_parts = []
                for msg in request.messages:
                    if msg.get("role") == "user":
                        prompt_parts.append(msg["content"])
                prompt = "\n".join(prompt_parts)
            else:
                prompt = request.prompt
            
            # Generate content
            response = await asyncio.to_thread(
                model.generate_content,
                prompt,
                generation_config={
                    "max_output_tokens": request.max_tokens,
                    "temperature": request.temperature,
                    "top_p": request.top_p,
                } if any([request.max_tokens, request.temperature, request.top_p]) else None
            )
            
            return Response(
                text=response.text if response.text else "",
                model=request.model or self.default_model,
                usage={
                    "prompt_tokens": response.usage_metadata.prompt_token_count if hasattr(response, 'usage_metadata') else 0,
                    "completion_tokens": response.usage_metadata.candidates_token_count if hasattr(response, 'usage_metadata') else 0,
                } if hasattr(response, 'usage_metadata') else None
            )
            
        except Exception as e:
            return Response(
                text="",
                error=str(e)
            )
    
    async def generate_stream(self, request: Request) -> AsyncIterator[Response]:
        """Generate text as a stream using Gemini API."""
        try:
            client = self._get_client()
            model = client.GenerativeModel(request.model or self.default_model)
            
            # Prepare prompt
            if request.messages:
                prompt_parts = []
                for msg in request.messages:
                    if msg.get("role") == "user":
                        prompt_parts.append(msg["content"])
                prompt = "\n".join(prompt_parts)
            else:
                prompt = request.prompt
            
            # Generate streaming content
            response_stream = await asyncio.to_thread(
                model.generate_content,
                prompt,
                generation_config={
                    "max_output_tokens": request.max_tokens,
                    "temperature": request.temperature,
                    "top_p": request.top_p,
                } if any([request.max_tokens, request.temperature, request.top_p]) else None,
                stream=True
            )
            
            for chunk in response_stream:
                if chunk.text:
                    yield Response(
                        text=chunk.text,
                        model=request.model or self.default_model
                    )
                    
        except Exception as e:
            yield Response(
                text="",
                error=str(e)
            )
    
    async def embed(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate embeddings using Gemini API."""
        try:
            client = self._get_client()
            
            # Use embedding model
            embedding_model = model or "models/embedding-001"
            result = await asyncio.to_thread(
                client.embed_content,
                model=embedding_model,
                content=text
            )
            
            return result['embedding']
            
        except Exception as e:
            # Return dummy embedding on error
            return [0.0] * 768  # Gemini embedding size
    
    def string(self) -> str:
        """Return string representation."""
        return "gemini"


def New(**kwargs) -> Gemini:
    """Create a new Gemini GenAI instance."""
    return Gemini(**kwargs)