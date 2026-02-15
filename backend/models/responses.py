"""Response models - data going from backend to frontend."""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class ExpertInfo(BaseModel):
    """Expert information for frontend display."""

    id: str
    name: str
    icon: str
    personality: str
    focus: str
    initial_stance: str


class CouncilSessionResponse(BaseModel):
    """Response when creating a new session."""

    session_id: str
    status: str
    created_at: datetime


class SessionStatusResponse(BaseModel):
    """Current session status."""

    session_id: str
    status: str  # orchestrating, round_0, debating, closing, judging, done, error
    current_round: Optional[int] = None
    total_rounds: int
    completed_experts: int
    total_experts: int


class SSEEvent(BaseModel):
    """Base SSE event structure."""

    event: str
    data: Dict[str, Any]


# Orchestrator Events
class OrchestratorStartEvent(BaseModel):
    """Event: orchestrator_start"""

    pass


class OrchestratorDoneEvent(BaseModel):
    """Event: orchestrator_done"""

    topic: str
    goal: str
    experts: List[ExpertInfo]


# Round Events
class RoundStartEvent(BaseModel):
    """Event: round_start"""

    round: int
    type: str  # parallel, sequential
    label: Optional[str] = None
    order: Optional[List[str]] = None  # For sequential rounds


class RoundDoneEvent(BaseModel):
    """Event: round_done"""

    round: int


# Expert Events
class ExpertStartEvent(BaseModel):
    """Event: expert_start"""

    round: int
    expert_id: str
    expert_name: str
    phase: Optional[str] = None  # opening, debate, closing


class ExpertChunkEvent(BaseModel):
    """Event: expert_chunk - streaming text content"""

    expert_id: str
    chunk: str
    phase: Optional[str] = None


class ExpertDoneEvent(BaseModel):
    """Event: expert_done"""

    round: int
    expert_id: str
    phase: str  # opening, debate, closing
    content: Dict[str, Any]  # Full structured response


# Closing Events
class ClosingStartEvent(BaseModel):
    """Event: closing_start"""

    pass


class ClosingDoneEvent(BaseModel):
    """Event: closing_done"""

    pass


# Judge Events
class JudgeStartEvent(BaseModel):
    """Event: judge_start"""

    pass


class JudgeChunkEvent(BaseModel):
    """Event: judge_chunk"""

    chunk: str


class JudgeDoneEvent(BaseModel):
    """Event: judge_done"""

    verdict: Dict[str, Any]


# Session Complete
class SessionDoneEvent(BaseModel):
    """Event: session_done"""

    session_id: str
    total_tokens: int
    total_time_seconds: float


# Error Event
class ErrorEvent(BaseModel):
    """Event: error"""

    error: str
    details: Optional[str] = None


# Provider Info
class ProviderInfo(BaseModel):
    """Available provider information."""

    id: str
    name: str
    models: List[str]


class ProvidersResponse(BaseModel):
    """Response for available providers endpoint."""

    providers: List[ProviderInfo]


# Default Prompts
class DefaultPromptsResponse(BaseModel):
    """Response for default prompts endpoint."""

    orchestrator: str
    judge: str
    expert: str


# Message Export
class MessageExportResponse(BaseModel):
    """Response for message export endpoint."""

    session_id: str
    markdown: str
