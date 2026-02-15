"""Session state management models."""

from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum
from uuid import uuid4
from pydantic import BaseModel, Field


class SessionStatus(str, Enum):
    """Session status enumeration."""

    ORCHESTRATING = "orchestrating"
    ROUND_0 = "round_0"
    DEBATING = "debating"
    CLOSING = "closing"
    JUDGING = "judging"
    DONE = "done"
    ERROR = "error"


class MessagePhase(str, Enum):
    """Message phase enumeration."""

    OPENING = "opening"
    DEBATE = "debate"
    CLOSING = "closing"


class Expert(BaseModel):
    """Expert in the council."""

    id: str
    name: str
    icon: str
    personality: str
    focus: str
    initial_stance: str
    system_prompt: str = ""


class Message(BaseModel):
    """A message in the session history."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    round: int  # 0 for opening, 1-N for debates, -1 for closing
    phase: MessagePhase
    expert_id: str
    order_in_round: int
    content: Dict[str, Any]  # Structured content (ExpertOpinion or DebateMessage)
    tokens_used: int = 0
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class SessionConfig(BaseModel):
    """Session configuration."""

    question: str
    num_experts: int
    num_rounds: int
    provider: str
    model: str
    orchestrator_prompt: Optional[str] = None
    judge_prompt: Optional[str] = None


class CouncilSession(BaseModel):
    """Full council session state."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    status: SessionStatus = SessionStatus.ORCHESTRATING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Configuration
    config: SessionConfig

    # Orchestrator output
    topic: Optional[str] = None
    goal: Optional[str] = None
    experts: List[Expert] = []

    # Message history (append-only)
    messages: List[Message] = []

    # Current debate state
    current_round: int = 0
    current_expert_index: int = 0
    debate_order: List[str] = []  # Random order for sequential debates

    # Results
    verdict: Optional[Dict[str, Any]] = None

    # Metrics
    total_tokens: int = 0
    total_time_seconds: float = 0.0
    error_message: Optional[str] = None

    def add_message(self, message: Message) -> None:
        """Add a message to the session history."""
        self.messages.append(message)
        self.total_tokens += message.tokens_used
        self.updated_at = datetime.utcnow()

    def get_messages_for_round(
        self, round_num: int, phase: Optional[MessagePhase] = None
    ) -> List[Message]:
        """Get all messages for a specific round."""
        messages = [m for m in self.messages if m.round == round_num]
        if phase:
            messages = [m for m in messages if m.phase == phase]
        return sorted(messages, key=lambda m: m.order_in_round)

    def get_all_debate_messages(self) -> List[Message]:
        """Get all debate messages ordered by round and order."""
        debate_msgs = [m for m in self.messages if m.phase == MessagePhase.DEBATE]
        return sorted(debate_msgs, key=lambda m: (m.round, m.order_in_round))

    def get_expert_by_id(self, expert_id: str) -> Optional[Expert]:
        """Get expert by ID."""
        for expert in self.experts:
            if expert.id == expert_id:
                return expert
        return None

    def generate_debate_order(self) -> List[str]:
        """Generate random order for debate round."""
        import random

        order = [e.id for e in self.experts]
        random.shuffle(order)
        return order

    def to_markdown(self) -> str:
        """Export session as markdown."""
        lines = [
            f"# AI Council Discussion",
            f"",
            f"**Topic:** {self.topic or 'N/A'}",
            f"**Goal:** {self.goal or 'N/A'}",
            f"**Question:** {self.config.question}",
            f"**Date:** {self.created_at.strftime('%Y-%m-%d %H:%M')}",
            f"",
            f"## Experts",
        ]

        for expert in self.experts:
            lines.append(f"- {expert.icon} **{expert.name}**: {expert.focus}")

        lines.extend(["", "## Discussion", ""])

        # Opening statements
        lines.append("### Opening Statements")
        opening = self.get_messages_for_round(0, MessagePhase.OPENING)
        for msg in opening:
            expert = self.get_expert_by_id(msg.expert_id)
            if expert:
                content = msg.content
                lines.append(f"\n#### {expert.icon} {expert.name}")
                lines.append(f"**Position:** {content.get('position', 'N/A')}")
                lines.append(f"**Stance:** {content.get('stance', 'N/A')}")
                lines.append(f"**Key Points:**")
                for point in content.get("key_points", []):
                    lines.append(f"- {point}")

        # Debate rounds
        for round_num in range(1, self.current_round + 1):
            lines.append(f"\n### Round {round_num}")
            round_msgs = self.get_messages_for_round(round_num, MessagePhase.DEBATE)
            for msg in round_msgs:
                expert = self.get_expert_by_id(msg.expert_id)
                if expert:
                    content = msg.content
                    lines.append(f"\n#### {expert.icon} {expert.name}")
                    lines.append(content.get("message", "N/A"))
                    if content.get("agreements"):
                        lines.append("**Agreements:**")
                        for a in content["agreements"]:
                            lines.append(f"- {a}")
                    if content.get("disagreements"):
                        lines.append("**Disagreements:**")
                        for d in content["disagreements"]:
                            lines.append(f"- {d}")

        # Closing statements
        lines.append("\n### Closing Statements")
        closing = self.get_messages_for_round(-1, MessagePhase.CLOSING)
        for msg in closing:
            expert = self.get_expert_by_id(msg.expert_id)
            if expert:
                content = msg.content
                lines.append(f"\n#### {expert.icon} {expert.name}")
                lines.append(f"**Final Position:** {content.get('position', 'N/A')}")

        # Verdict
        if self.verdict:
            lines.extend(
                [
                    "",
                    "## Judge Verdict",
                    "",
                    f"**Decision:** {self.verdict.get('decision', 'N/A')}",
                    "",
                    f"**Explanation:** {self.verdict.get('decision_explanation', 'N/A')}",
                    "",
                    "**Consensus Points:**",
                ]
            )
            for point in self.verdict.get("consensus", []):
                lines.append(f"- {point.get('point', 'N/A')}")

            lines.extend(["", "**Action Plan:**"])
            for step in self.verdict.get("action_plan", []):
                lines.append(
                    f"{step.get('step', 0)}. {step.get('action', 'N/A')} (Priority: {step.get('priority', 'N/A')})"
                )

            lines.extend(
                ["", f"**Summary:** {self.verdict.get('summary_for_user', 'N/A')}"]
            )

        return "\n".join(lines)


# In-memory session store (replace with Redis in production)
_sessions: Dict[str, CouncilSession] = {}


def create_session(config: SessionConfig) -> CouncilSession:
    """Create a new council session."""
    session = CouncilSession(config=config)
    _sessions[session.id] = session
    return session


def get_session(session_id: str) -> Optional[CouncilSession]:
    """Get session by ID."""
    return _sessions.get(session_id)


def delete_session(session_id: str) -> bool:
    """Delete a session."""
    if session_id in _sessions:
        del _sessions[session_id]
        return True
    return False


def list_sessions() -> List[str]:
    """List all session IDs."""
    return list(_sessions.keys())
