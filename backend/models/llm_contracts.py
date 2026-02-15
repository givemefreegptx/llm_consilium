"""LLM Contract models - JSON schemas for structured LLM outputs.
These define the exact JSON structure that LLMs must return.
"""

from typing import List, Optional, Literal, Dict
from pydantic import BaseModel, Field


class ExpertDefinition(BaseModel):
    """Expert definition created by orchestrator."""

    id: str = Field(..., description="Unique expert ID (e.g., expert_0)")
    name: str = Field(..., description="Expert role name (e.g., 'System Architect')")
    icon: str = Field(..., description="Single emoji representing the expert")
    personality: str = Field(..., description="Detailed personality description")
    focus: str = Field(..., description="Area of expertise")
    initial_stance: Literal["optimistic", "skeptical", "cautious", "neutral"] = Field(
        default="neutral", description="Initial stance on the topic"
    )


class OrchestratorOutput(BaseModel):
    """Expected JSON output from orchestrator LLM."""

    topic: str = Field(..., description="Professional topic for the debate")
    goal: str = Field(..., description="Goal of the debate")
    experts: List[ExpertDefinition] = Field(..., min_length=2, max_length=5)


class ExpertOpinion(BaseModel):
    """Expected JSON output from expert in opening/closing phase."""

    position: str = Field(..., description="Expert's position statement")
    key_points: List[str] = Field(..., min_length=1, max_length=5)
    stance: Literal["for", "against", "neutral", "for_with_conditions"] = Field(
        default="neutral"
    )
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence level")
    concerns: List[str] = Field(default=[], description="Potential concerns or risks")


class DebateMessage(BaseModel):
    """Expected JSON output from expert during debate rounds."""

    reply_to: List[str] = Field(
        default=[], description="List of expert IDs being replied to"
    )
    agreements: List[str] = Field(default=[], description="Points of agreement")
    disagreements: List[str] = Field(default=[], description="Points of disagreement")
    new_points: List[str] = Field(
        default=[], description="New information/insights added"
    )
    updated_stance: Literal[
        "for", "against", "neutral", "for_with_conditions", "unchanged"
    ] = Field(default="unchanged")
    message: str = Field(..., description="Full text of the expert's message")


class ConsensusPoint(BaseModel):
    """A point of consensus in the verdict."""

    point: str = Field(..., description="The consensus point")
    agreed_by: List[str] = Field(..., description="List of expert IDs who agree")
    why_important: str = Field(..., description="Why this matters")


class DisagreementPoint(BaseModel):
    """A point of disagreement in the verdict."""

    point: str = Field(..., description="What is being disagreed upon")
    sides: Dict = Field(..., description="Different sides of the disagreement")
    judge_note: Optional[str] = Field(
        default=None, description="Judge's neutral assessment"
    )


class KeyInsight(BaseModel):
    """Key insight extracted from the debate."""

    insight: str = Field(..., description="The insight")
    source_expert: str = Field(..., description="Expert who provided this insight")
    why_valuable: str = Field(..., description="Why this insight is valuable")


class ActionStep(BaseModel):
    """Action step in the verdict."""

    step: int = Field(..., description="Step number")
    action: str = Field(..., description="What to do")
    priority: Literal["critical", "high", "medium", "low"] = Field(default="medium")
    effort: str = Field(..., description="Estimated effort")


class RiskAssessment(BaseModel):
    """Risk assessment in the verdict."""

    risk: str = Field(..., description="The risk")
    severity: Literal["critical", "high", "medium", "low"] = Field(default="medium")
    mitigation: str = Field(..., description="How to mitigate")


class JudgeVerdict(BaseModel):
    """Expected JSON output from judge LLM."""

    decision: str = Field(..., description="Final decision/recommendation")
    decision_explanation: str = Field(..., description="Why this decision")
    consensus: List[ConsensusPoint] = Field(default=[])
    disagreements: List[DisagreementPoint] = Field(default=[])
    key_insights: List[KeyInsight] = Field(default=[])
    action_plan: List[ActionStep] = Field(..., min_length=1)
    risks: List[RiskAssessment] = Field(default=[])
    summary_for_user: str = Field(
        ..., description="Simple language summary for non-experts"
    )
