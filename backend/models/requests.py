"""Request models - data coming from frontend to backend."""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class StartCouncilRequest(BaseModel):
    """Request to start a new AI Council session."""

    question: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="User's question for the council",
    )
    num_experts: int = Field(
        default=3, ge=2, le=5, description="Number of experts (2-5)"
    )
    num_rounds: int = Field(
        default=2, ge=1, le=5, description="Number of debate rounds (1-5)"
    )
    provider: str = Field(
        default="groq",
        description="LLM provider (openai, anthropic, groq, google, cohere)",
    )
    model: str = Field(..., description="Model name for the selected provider")
    orchestrator_prompt: Optional[str] = Field(
        default=None, description="Custom orchestrator system prompt"
    )
    judge_prompt: Optional[str] = Field(
        default=None, description="Custom judge system prompt"
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, v: str) -> str:
        """Validate question is not empty and has meaningful content."""
        v = v.strip()
        if len(v) < 10:
            raise ValueError("Question must be at least 10 characters")
        return v


class UpdatePromptsRequest(BaseModel):
    """Request to update custom prompts for a session."""

    orchestrator_prompt: Optional[str] = None
    judge_prompt: Optional[str] = None
