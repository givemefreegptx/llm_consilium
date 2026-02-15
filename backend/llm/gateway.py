"""LLM Gateway - Unified interface to any LLM provider using LiteLLM."""

import json
import asyncio
from typing import Optional, Dict, Any, Type, AsyncGenerator
from pydantic import BaseModel

from litellm import acompletion, completion
from litellm.utils import trim_messages

from backend.config import get_settings, AVAILABLE_PROVIDERS
from backend.llm.groq_provider import GroqProvider


class LLMGateway:
    """Gateway for LLM calls with structured output support."""

    def __init__(self, provider: str, model: str):
        """Initialize gateway with provider and model."""
        self.provider = provider.lower()
        self.model = model
        self.settings = get_settings()

        # Use direct Groq provider for Groq to support all Groq models
        if self.provider == "groq":
            self._groq_provider = GroqProvider(model)
            self._use_groq = True
        else:
            self._use_groq = False
            self.api_key = self._setup_api_key()

    def _setup_api_key(self) -> str:
        """Set up API key for the provider and return it."""
        api_key = self.settings.get_api_key(self.provider)
        if not api_key:
            raise ValueError(f"No API key found for provider: {self.provider}")
        return api_key

    def _get_model_string(self) -> str:
        """Get the full model string for LiteLLM."""
        # For Groq, use the model directly without provider prefix
        # since Groq models may already contain namespaces like "qwen/qwen3-32b"
        if self.provider == "groq":
            return self.model
        # For other providers, use provider/model format
        return f"{self.provider}/{self.model}"

    async def complete(
        self,
        messages: list,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        response_format: Optional[Type[BaseModel]] = None,
        stream: bool = False,
    ) -> Dict[str, Any]:
        """
        Complete a conversation with the LLM.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature
            max_tokens: Max tokens to generate
            response_format: Pydantic model for structured output
            stream: Whether to stream the response

        Returns:
            Dict with 'content', 'usage', and 'raw_response'
        """
        # Use Groq provider directly for all Groq models
        if self._use_groq:
            return await self._groq_provider.complete(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                stream=stream,
            )

        model_str = self._get_model_string()

        # Trim messages to fit context window
        messages = trim_messages(messages, model=model_str)

        kwargs = {
            "model": model_str,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
            "api_key": self.api_key,
        }

        # Explicitly set custom_llm_provider for Groq
        if self.provider == "groq":
            kwargs["custom_llm_provider"] = "groq"

        if max_tokens:
            kwargs["max_tokens"] = max_tokens

        # Handle structured output
        if response_format:
            # For providers that support native JSON mode
            if self.provider in ["openai", "anthropic", "groq"]:
                kwargs["response_format"] = {"type": "json_object"}
                # Add JSON instructions to the last message
                schema_desc = self._generate_schema_description(response_format)
                messages = self._add_json_instructions(messages, schema_desc)

        try:
            response = await acompletion(**kwargs)

            if stream:
                return {"stream": response, "usage": None}

            content = response.choices[0].message.content
            usage = response.usage

            # Parse JSON if response_format was specified
            if response_format:
                parsed = self._parse_json_response(content, response_format)
                return {
                    "content": content,
                    "parsed": parsed,
                    "usage": usage,
                    "raw_response": response,
                }

            return {
                "content": content,
                "usage": usage,
                "raw_response": response,
            }

        except Exception as e:
            raise LLMError(
                f"LLM call failed: {str(e)}", provider=self.provider, model=self.model
            ) from e

    async def complete_stream(
        self,
        messages: list,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream completion from LLM.

        Yields text chunks as they arrive.
        """
        # Use Groq provider directly for all Groq models
        if self._use_groq:
            async for chunk in self._groq_provider.complete_stream(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            ):
                yield chunk
            return

        model_str = self._get_model_string()
        messages = trim_messages(messages, model=model_str)

        kwargs = {
            "model": model_str,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
            "api_key": self.api_key,
        }

        if self.provider == "groq":
            kwargs["custom_llm_provider"] = "groq"

        if max_tokens:
            kwargs["max_tokens"] = max_tokens

        try:
            response = await acompletion(**kwargs)
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise LLMError(
                f"LLM stream failed: {str(e)}", provider=self.provider, model=self.model
            ) from e

    def _generate_schema_description(self, model_class: Type[BaseModel]) -> str:
        """Generate schema description for the prompt."""
        schema = model_class.model_json_schema()

        lines = [
            "\n\nYou MUST respond with a valid JSON object matching this schema:\n"
        ]
        lines.append(json.dumps(schema, indent=2))
        lines.append("\n\nIMPORTANT:")
        lines.append("1. Return ONLY the JSON object, no markdown, no explanations")
        lines.append("2. Start with '{' and end with '}'")
        lines.append("3. All fields are required unless marked optional")

        return "\n".join(lines)

    def _add_json_instructions(self, messages: list, schema_desc: str) -> list:
        """Add JSON instructions to the last user message."""
        if not messages:
            return messages

        messages = list(messages)  # Copy
        last_msg = messages[-1]

        if last_msg.get("role") == "user":
            last_msg = dict(last_msg)  # Copy
            last_msg["content"] = last_msg["content"] + schema_desc
            messages[-1] = last_msg
        else:
            # Add as a new user message
            messages.append(
                {
                    "role": "user",
                    "content": schema_desc,
                }
            )

        return messages

    def _parse_json_response(
        self, content: str, model_class: Type[BaseModel]
    ) -> BaseModel:
        """Parse and validate JSON response."""
        # Clean up common LLM JSON issues
        content = content.strip()

        # Remove markdown code blocks
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]

        content = content.strip()

        # Find JSON object
        start_idx = content.find("{")
        end_idx = content.rfind("}")

        if start_idx == -1 or end_idx == -1:
            raise LLMError(
                f"No JSON object found in response",
                provider=self.provider,
                model=self.model,
            )

        json_str = content[start_idx : end_idx + 1]

        try:
            data = json.loads(json_str)
            return model_class(**data)
        except json.JSONDecodeError as e:
            raise LLMError(
                f"Invalid JSON: {str(e)}",
                provider=self.provider,
                model=self.model,
            ) from e
        except Exception as e:
            raise LLMError(
                f"JSON validation failed: {str(e)}",
                provider=self.provider,
                model=self.model,
            ) from e


class LLMError(Exception):
    """LLM-specific error."""

    def __init__(self, message: str, provider: str, model: str):
        super().__init__(message)
        self.provider = provider
        self.model = model
        self.message = message

    def __str__(self) -> str:
        return f"[{self.provider}/{self.model}] {self.message}"


def validate_provider_model(provider: str, model: str) -> bool:
    """Validate that provider and model are supported."""
    provider = provider.lower()

    if provider not in AVAILABLE_PROVIDERS:
        return False

    if model not in AVAILABLE_PROVIDERS[provider]["models"]:
        return False

    return True


def get_available_providers() -> Dict[str, Any]:
    """Get all available providers and models."""
    return AVAILABLE_PROVIDERS
