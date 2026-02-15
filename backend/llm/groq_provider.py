"""Groq provider using official Groq SDK."""

import json
from typing import Optional, Dict, Any, Type, AsyncGenerator
from pydantic import BaseModel

from groq import AsyncGroq

from backend.config import get_settings


class GroqProvider:
    """Direct Groq provider using the official Groq SDK."""

    def __init__(self, model: str):
        """Initialize Groq provider with model."""
        self.model = model
        self.settings = get_settings()
        self.api_key = self.settings.get_api_key("groq")
        if not self.api_key:
            raise ValueError("No Groq API key found")
        self.client = AsyncGroq(api_key=self.api_key)

    async def complete(
        self,
        messages: list,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        response_format: Optional[Type[BaseModel]] = None,
        stream: bool = False,
    ) -> Dict[str, Any]:
        """Complete a chat request."""
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }

        if max_tokens:
            kwargs["max_completion_tokens"] = max_tokens

        if response_format:
            kwargs["response_format"] = {"type": "json_object"}
            schema_desc = self._generate_schema_description(response_format)
            messages = self._add_json_instructions(messages, schema_desc)
            kwargs["messages"] = messages

        try:
            response = await self.client.chat.completions.create(**kwargs)

            if stream:
                return {"stream": response, "usage": None}

            content = response.choices[0].message.content
            usage = response.usage
            usage_dict = (
                {
                    "prompt_tokens": usage.prompt_tokens,
                    "completion_tokens": usage.completion_tokens,
                    "total_tokens": usage.total_tokens,
                }
                if usage
                else None
            )

            if response_format:
                parsed = self._parse_json_response(content, response_format)
                return {
                    "content": content,
                    "parsed": parsed,
                    "usage": usage_dict,
                    "raw_response": response,
                }

            return {
                "content": content,
                "usage": usage_dict,
                "raw_response": response,
            }
        except Exception as e:
            raise Exception(f"Groq API error: {str(e)}") from e

    async def complete_stream(
        self,
        messages: list,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """Stream completion from Groq."""
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }

        if max_tokens:
            kwargs["max_completion_tokens"] = max_tokens

        try:
            response = await self.client.chat.completions.create(**kwargs)
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise Exception(f"Groq stream error: {str(e)}") from e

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
        messages = list(messages)
        last_msg = messages[-1]
        if last_msg.get("role") == "user":
            last_msg = dict(last_msg)
            last_msg["content"] = last_msg["content"] + schema_desc
            messages[-1] = last_msg
        else:
            messages.append({"role": "user", "content": schema_desc})
        return messages

    def _parse_json_response(
        self, content: str, model_class: Type[BaseModel]
    ) -> BaseModel:
        """Parse and validate JSON response."""
        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        start_idx = content.find("{")
        end_idx = content.rfind("}")

        if start_idx == -1 or end_idx == -1:
            raise Exception("No JSON object found in response")

        json_str = content[start_idx : end_idx + 1]
        data = json.loads(json_str)
        return model_class(**data)
