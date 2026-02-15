"""Expert logic - generates opinions and debate messages."""

from typing import AsyncGenerator

from backend.llm.gateway import LLMGateway, LLMError
from backend.models.llm_contracts import ExpertOpinion, DebateMessage
from backend.models.session import CouncilSession, Expert, Message, MessagePhase
from backend.pipeline.prompt_builder import (
    build_expert_system_prompt,
    build_expert_opening_user_message,
    build_debate_user_message,
    build_closing_user_message,
)


class ExpertError(Exception):
    """Error during expert processing."""

    pass


async def generate_opening_statement(
    session: CouncilSession,
    expert: Expert,
) -> ExpertOpinion:
    """
    Generate expert's opening statement.

    Args:
        session: Council session
        expert: The expert

    Returns:
        ExpertOpinion with structured content
    """
    gateway = LLMGateway(session.config.provider, session.config.model)

    # Build system prompt for this expert
    system_prompt = build_expert_system_prompt(expert)
    user_message = build_expert_opening_user_message(session, expert)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        response = await gateway.complete(
            messages=messages,
            temperature=0.7,
            response_format=ExpertOpinion,
        )

        opinion: ExpertOpinion = response["parsed"]

        # Update token count
        if response["usage"]:
            session.total_tokens += response["usage"].get("total_tokens", 0)

        return opinion

    except LLMError as e:
        raise ExpertError(f"Expert {expert.id} opening failed: {str(e)}") from e


async def generate_debate_message(
    session: CouncilSession,
    expert: Expert,
    round_num: int,
) -> DebateMessage:
    """
    Generate expert's debate message for a round.

    Args:
        session: Council session
        expert: The expert
        round_num: Current round number

    Returns:
        DebateMessage with structured content
    """
    gateway = LLMGateway(session.config.provider, session.config.model)

    # Build system prompt for this expert
    system_prompt = build_expert_system_prompt(expert)
    user_message = build_debate_user_message(session, expert, round_num)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        response = await gateway.complete(
            messages=messages,
            temperature=0.8,  # Slightly higher for more dynamic debate
            response_format=DebateMessage,
        )

        debate_msg: DebateMessage = response["parsed"]

        # Update token count
        if response["usage"]:
            session.total_tokens += response["usage"].get("total_tokens", 0)

        return debate_msg

    except LLMError as e:
        raise ExpertError(f"Expert {expert.id} debate failed: {str(e)}") from e


async def generate_closing_statement(
    session: CouncilSession,
    expert: Expert,
) -> ExpertOpinion:
    """
    Generate expert's closing statement.

    Args:
        session: Council session
        expert: The expert

    Returns:
        ExpertOpinion with structured content
    """
    gateway = LLMGateway(session.config.provider, session.config.model)

    # Build system prompt for this expert
    system_prompt = build_expert_system_prompt(expert)
    user_message = build_closing_user_message(session, expert)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        response = await gateway.complete(
            messages=messages,
            temperature=0.7,
            response_format=ExpertOpinion,
        )

        opinion: ExpertOpinion = response["parsed"]

        # Update token count
        if response["usage"]:
            session.total_tokens += response["usage"].get("total_tokens", 0)

        return opinion

    except LLMError as e:
        raise ExpertError(f"Expert {expert.id} closing failed: {str(e)}") from e
