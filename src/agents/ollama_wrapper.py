"""
Ollama local LLM wrapper for LangChain compatibility.

Provides a lightweight interface to Ollama's local API that's compatible
with LangChain's message/tool interface.
"""

import os
import json
import requests
from typing import List, Any, Optional
from langchain_core.messages import BaseMessage, AIMessage


# Configuration from environment variables
OLLAMA_API_URL = os.getenv("OLLAMA_API_URL", "http://localhost:11434")
OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL", "llama3:8b")


class OllamaChatModel:
    """
    LangChain-compatible wrapper for Ollama local models.
    
    Implements a minimal interface compatible with LangChain:
    - invoke(messages) -> AIMessage
    - bind_tools(tools) -> self
    
    Attributes:
        model: Model name (e.g., "llama3:8b", "gemma:2b")
        temperature: Sampling temperature (0.0 = deterministic)
        stream: Whether to stream responses
        tools: Bound tools for function calling (if any)
    """
    
    def __init__(
        self,
        model: str = OLLAMA_MODEL_NAME,
        temperature: float = 0.0,
        stream: bool = False
    ):
        """
        Initialize Ollama chat model.
        
        Args:
            model: Model name from Ollama (default from env var)
            temperature: Sampling temperature 0.0-1.0
            stream: Enable streaming responses
        """
        self.model = model
        self.temperature = temperature
        self.stream = stream
        self.tools = None
        self.api_url = OLLAMA_API_URL

    def _messages_to_prompt(self, messages: List[BaseMessage]) -> str:
        """
        Convert LangChain messages to a single prompt string.
        
        Args:
            messages: List of LangChain message objects
            
        Returns:
            Formatted prompt string
        """
        prompt_parts = []
        
        for m in messages:
            # Extract content and role
            content = getattr(m, "content", str(m))
            role = getattr(m, "type", None) or getattr(m, "role", None) or "user"
            
            prompt_parts.append(f"[{role}]\n{content.strip()}\n")
        
        # Add final instruction
        prompt_parts.append("[assistant]\n")
        
        return "\n".join(prompt_parts)

    def invoke(
        self,
        messages: List[BaseMessage],
        max_tokens: int = 1024,
        **kwargs
    ) -> AIMessage:
        """
        Synchronously invoke the model with messages.
        
        Args:
            messages: List of LangChain messages (HumanMessage, AIMessage, etc.)
            max_tokens: Maximum tokens to generate
            **kwargs: Additional arguments (ignored)
            
        Returns:
            AIMessage with the model's response
            
        Raises:
            Handles all exceptions gracefully, returning error messages
        """
        prompt = self._messages_to_prompt(messages)
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "temperature": float(self.temperature),
            "stream": self.stream,
            "options": {
                "num_predict": max_tokens
            }
        }
        
        try:
            if self.stream:
                return self._invoke_streaming(payload)
            else:
                return self._invoke_non_streaming(payload)
                
        except requests.exceptions.RequestException as e:
            return AIMessage(content=f"[Ollama API Request Error] {repr(e)}")
        except Exception as e:
            return AIMessage(content=f"[Ollama API Error] {repr(e)}")

    def _invoke_streaming(self, payload: dict) -> AIMessage:
        """Handle streaming mode invocation."""
        resp = requests.post(
            f"{self.api_url}/api/generate",
            json=payload,
            stream=True,
            timeout=180
        )
        resp.raise_for_status()
        
        full_text = ""
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            
            try:
                data = json.loads(line)
                token = data.get("response", "")
                if token:
                    full_text += token
                
                if data.get("done", False):
                    break
                    
            except json.JSONDecodeError:
                full_text += line
        
        return AIMessage(content=full_text)

    def _invoke_non_streaming(self, payload: dict) -> AIMessage:
        """Handle non-streaming mode invocation."""
        resp = requests.post(
            f"{self.api_url}/api/generate",
            json=payload,
            timeout=180
        )
        resp.raise_for_status()
        
        try:
            data = resp.json()
        except ValueError:
            return AIMessage(content=resp.text)
        
        if isinstance(data, dict):
            # Priority 1: Ollama's native 'response' field
            if "response" in data and isinstance(data["response"], str):
                return AIMessage(content=data["response"])
            
            # Priority 2: Common LLM API formats
            if "text" in data and isinstance(data["text"], str):
                return AIMessage(content=data["text"])
            elif "choices" in data and isinstance(data["choices"], list):
                if data["choices"]:
                    choice = data["choices"][0]
                    if isinstance(choice, dict):
                        msg = choice.get("message") or choice
                        if isinstance(msg, dict):
                            content = msg.get("content") or msg.get("text")
                            if content:
                                return AIMessage(content=str(content))
            
            # Fallback: Log unexpected format
            available_keys = list(data.keys())
            return AIMessage(
                content=f"[Error: Unexpected response format. "
                f"Keys: {available_keys}]"
            )
        else:
            return AIMessage(content=str(data))

    def bind_tools(self, tools: List[Any]) -> 'OllamaChatModel':
        """
        Bind tools for function calling (stub implementation).
        
        Args:
            tools: List of LangChain tool objects
            
        Returns:
            Self for method chaining
            
        Note:
            This is a stub for compatibility. Full tool calling would
            require implementing a tool dispatcher and structured output parsing.
        """
        self.tools = tools
        return self

    def __repr__(self) -> str:
        """String representation."""
        return f"OllamaChatModel(model='{self.model}', temperature={self.temperature})"


def test_ollama_connection(model_name: str = OLLAMA_MODEL_NAME) -> bool:
    """
    Test connection to Ollama API.
    
    Args:
        model_name: Model to test
        
    Returns:
        True if connection successful, False otherwise
    """
    try:
        response = requests.get(f"{OLLAMA_API_URL}/api/tags", timeout=5)
        return response.status_code == 200
    except:
        return False
