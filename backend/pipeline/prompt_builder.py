"""Prompt builder - assembles prompts from templates and session data."""

import os
from typing import Optional, List
from datetime import datetime

from backend.models.llm_contracts import ExpertDefinition
from backend.models.session import CouncilSession, Expert, Message


# Load default prompts
PROMPTS_DIR = os.path.join(os.path.dirname(__file__), "..", "prompts")


def load_default_prompt(filename: str) -> str:
    """Load a default prompt from file."""
    filepath = os.path.join(PROMPTS_DIR, filename)
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


# Cache default prompts
DEFAULT_ORCHESTRATOR_PROMPT = load_default_prompt("orchestrator.txt")
DEFAULT_EXPERT_PROMPT = load_default_prompt("expert.txt")
DEFAULT_JUDGE_PROMPT = load_default_prompt("judge.txt")


def build_orchestrator_prompt(session: CouncilSession) -> str:
    """Build orchestrator system prompt."""
    custom_prompt = session.config.orchestrator_prompt

    if custom_prompt:
        return custom_prompt

    return DEFAULT_ORCHESTRATOR_PROMPT


def build_orchestrator_user_message(question: str, num_experts: int) -> str:
    """Build orchestrator user message."""
    return f"""User Question: "{question}"

Number of Experts: {num_experts}

Analyze this question and create {num_experts} diverse experts who will debate this topic.

Return your response as a JSON object matching the required schema."""


def build_expert_system_prompt(
    expert: Expert, custom_template: Optional[str] = None
) -> str:
    """Build system prompt for an expert."""
    template = custom_template or DEFAULT_EXPERT_PROMPT

    return template.format(
        name=expert.name,
        personality=expert.personality,
        focus=expert.focus,
    )


def build_expert_opening_user_message(
    session: CouncilSession,
    expert: Expert,
) -> str:
    """Build user message for expert opening statement."""
    return f"""Debate Topic: "{session.topic}"
Debate Goal: "{session.goal}"

Original User Question: "{session.config.question}"

State your initial position on this topic.
Be specific and professional.

Return your response as JSON matching the required schema."""


def build_debate_user_message(
    session: CouncilSession,
    expert: Expert,
    round_num: int,
) -> str:
    """Build user message for debate round."""
    lines = [
        f'Debate Topic: "{session.topic}"',
        "",
        "PREVIOUS STATEMENTS:",
        "",
    ]

    # Add Round 0 (opening statements)
    opening_messages = session.get_messages_for_round(0)
    if opening_messages:
        lines.append("--- Round 0 (Opening Statements) ---")
        lines.append("")
        for msg in opening_messages:
            expert_info = session.get_expert_by_id(msg.expert_id)
            if expert_info:
                content = msg.content
                lines.append(f"{expert_info.name}: {content.get('position', '')}")
        lines.append("")

    # Add all previous debate rounds
    for r in range(1, round_num):
        round_messages = session.get_messages_for_round(r)
        if round_messages:
            lines.append(f"--- Round {r} ---")
            lines.append("")
            for msg in round_messages:
                expert_info = session.get_expert_by_id(msg.expert_id)
                if expert_info:
                    content = msg.content
                    lines.append(f"{expert_info.name}: {content.get('message', '')}")
            lines.append("")

    # Add current round messages so far
    current_messages = session.get_messages_for_round(round_num)
    if current_messages:
        lines.append(f"--- Round {round_num} (Current) ---")
        lines.append("")
        for msg in current_messages:
            expert_info = session.get_expert_by_id(msg.expert_id)
            if expert_info:
                content = msg.content
                lines.append(f"{expert_info.name}: {content.get('message', '')}")
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "It's your turn. You see all previous arguments.",
            "",
            "YOUR TASK:",
            "- Respond to arguments from other experts",
            "- Agree with what is correct",
            "- Challenge what you disagree with",
            "- Add NEW information that others missed",
            "- Be specific: numbers, examples, technologies",
            "",
            "Return your response as JSON matching the required schema.",
        ]
    )

    return "\n".join(lines)


def build_closing_user_message(
    session: CouncilSession,
    expert: Expert,
) -> str:
    """Build user message for expert closing statement."""
    lines = [
        f'Debate Topic: "{session.topic}"',
        "",
        "FULL DISCUSSION HISTORY:",
        "",
    ]

    # Add all messages
    opening = session.get_messages_for_round(0)
    if opening:
        lines.append("--- Opening Statements ---")
        lines.append("")
        for msg in opening:
            expert_info = session.get_expert_by_id(msg.expert_id)
            if expert_info:
                content = msg.content
                lines.append(f"{expert_info.name}: {content.get('position', '')}")
        lines.append("")

    for r in range(1, session.config.num_rounds + 1):
        debate_msgs = session.get_messages_for_round(r)
        if debate_msgs:
            lines.append(f"--- Round {r} ---")
            lines.append("")
            for msg in debate_msgs:
                expert_info = session.get_expert_by_id(msg.expert_id)
                if expert_info:
                    content = msg.content
                    lines.append(f"{expert_info.name}: {content.get('message', '')}")
            lines.append("")

    lines.extend(
        [
            "---",
            "",
            "Provide your FINAL position based on the entire discussion.",
            "Consider what you've learned from others.",
            "",
            "Return your response as JSON matching the required schema.",
        ]
    )

    return "\n".join(lines)


def build_judge_system_prompt(session: CouncilSession) -> str:
    """Build judge system prompt."""
    custom_prompt = session.config.judge_prompt

    if custom_prompt:
        return custom_prompt

    return DEFAULT_JUDGE_PROMPT


def build_judge_user_message(session: CouncilSession) -> str:
    """Build judge user message with full discussion history."""
    lines = [
        "FULL DISCUSSION:",
        "",
        f'Topic: "{session.topic}"',
        f'Goal: "{session.goal}"',
        f'Original Question: "{session.config.question}"',
        "",
    ]

    # Opening statements
    opening = session.get_messages_for_round(0)
    if opening:
        lines.append("--- Round 0: Opening Statements ---")
        lines.append("")
        for msg in opening:
            expert = session.get_expert_by_id(msg.expert_id)
            if expert:
                content = msg.content
                lines.append(f"{expert.name} ({expert.icon}):")
                lines.append(f"Position: {content.get('position', 'N/A')}")
                lines.append(f"Stance: {content.get('stance', 'N/A')}")
                lines.append(f"Key Points:")
                for point in content.get("key_points", []):
                    lines.append(f"  - {point}")
                lines.append("")

    # Debate rounds
    for r in range(1, session.config.num_rounds + 1):
        debate_msgs = session.get_messages_for_round(r)
        if debate_msgs:
            lines.append(f"--- Round {r}: Debates ---")
            lines.append("")
            for msg in debate_msgs:
                expert = session.get_expert_by_id(msg.expert_id)
                if expert:
                    content = msg.content
                    lines.append(f"{expert.name} ({expert.icon}):")
                    lines.append(content.get("message", "N/A"))
                    if content.get("agreements"):
                        lines.append("Agreements:")
                        for a in content["agreements"]:
                            lines.append(f"  + {a}")
                    if content.get("disagreements"):
                        lines.append("Disagreements:")
                        for d in content["disagreements"]:
                            lines.append(f"  - {d}")
                    lines.append("")

    # Closing statements
    closing = session.get_messages_for_round(-1)
    if closing:
        lines.append("--- Final Positions ---")
        lines.append("")
        for msg in closing:
            expert = session.get_expert_by_id(msg.expert_id)
            if expert:
                content = msg.content
                lines.append(f"{expert.name} ({expert.icon}):")
                lines.append(f"Final Position: {content.get('position', 'N/A')}")
                lines.append("")

    lines.extend(
        [
            "---",
            "",
            "Render your verdict. Return JSON matching the required schema.",
        ]
    )

    return "\n".join(lines)


def get_default_prompts() -> dict:
    """Get all default prompts."""
    return {
        "orchestrator": DEFAULT_ORCHESTRATOR_PROMPT,
        "judge": DEFAULT_JUDGE_PROMPT,
        "expert": DEFAULT_EXPERT_PROMPT,
    }
