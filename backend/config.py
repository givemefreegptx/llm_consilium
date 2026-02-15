"""Configuration settings for AI Council backend."""

from functools import lru_cache
from typing import List, Dict
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Keys
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")
    cohere_api_key: str = Field(default="", alias="COHERE_API_KEY")

    # App Settings
    app_name: str = "AI Council"
    debug: bool = Field(default=False, alias="DEBUG")

    # LLM Defaults
    default_provider: str = Field(default="groq", alias="DEFAULT_PROVIDER")
    default_model: str = Field(default="llama-3.3-70b-versatile", alias="DEFAULT_MODEL")

    # Session Settings
    session_timeout_seconds: int = 3600  # 1 hour
    max_experts: int = 5
    min_experts: int = 2
    max_rounds: int = 5
    min_rounds: int = 1

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    def get_api_key(self, provider: str) -> str:
        """Get API key for a specific provider."""
        key_map = {
            "openai": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
            "groq": self.groq_api_key,
            "google": self.google_api_key,
            "cohere": self.cohere_api_key,
        }
        return key_map.get(provider.lower(), "")


# Available providers and models configuration
AVAILABLE_PROVIDERS: Dict[str, Dict] = {
    "openai": {
        "name": "OpenAI",
        "models": [
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4-turbo",
            "o1-preview",
            "o1-mini",
        ],
    },
    "anthropic": {
        "name": "Anthropic",
        "models": [
            "claude-3-5-sonnet-20241022",
            "claude-3-opus-20240229",
            "claude-3-haiku-20240307",
        ],
    },
    "groq": {
        "name": "Groq",
        "models": [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b-32768",
            "gemma2-9b-it",
            "qwen/qwen3-32b",
        ],
    },
    "google": {
        "name": "Google",
        "models": [
            "gemini-pro",
            "gemini-pro-vision",
            "gemini-1.5-flash",
            "gemini-1.5-pro",
        ],
    },
    "cohere": {
        "name": "Cohere",
        "models": [
            "command-r",
            "command-r-plus",
        ],
    },
}


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
