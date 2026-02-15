"""Orchestrator - creates experts for the council."""

from typing import List

from backend.llm.gateway import LLMGateway, LLMError
from backend.models.llm_contracts import OrchestratorOutput, ExpertDefinition
from backend.models.session import CouncilSession, Expert, SessionStatus
from backend.pipeline.prompt_builder import (
    build_orchestrator_prompt,
    build_orchestrator_user_message,
)


class OrchestratorError(Exception):
    """Error during orchestration."""

    pass


async def orchestrate(session: CouncilSession, callback=None) -> List[Expert]:
    """
    Run the orchestrator to create experts.

    Args:
        session: The council session
        callback: Optional callback for streaming updates

    Returns:
        List of created experts
    """
    gateway = LLMGateway(session.config.provider, session.config.model)

    # Build messages
    system_prompt = build_orchestrator_prompt(session)
    user_message = build_orchestrator_user_message(
        session.config.question, session.config.num_experts
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        # Call LLM with structured output
        response = await gateway.complete(
            messages=messages,
            temperature=0.8,
            response_format=OrchestratorOutput,
        )

        result: OrchestratorOutput = response["parsed"]

        # Update session with topic and goal
        session.topic = result.topic
        session.goal = result.goal

        # Create Expert objects with system prompts
        experts = []
        for expert_def in result.experts:
            expert = Expert(
                id=expert_def.id,
                name=expert_def.name,
                icon=expert_def.icon,
                personality=expert_def.personality,
                focus=expert_def.focus,
                initial_stance=expert_def.initial_stance,
                system_prompt="",  # Will be set later
            )
            experts.append(expert)

        session.experts = experts
        session.status = SessionStatus.ROUND_0

        # Update token count
        if response["usage"]:
            session.total_tokens += response["usage"].get("total_tokens", 0)

        return experts

    except LLMError as e:
        session.status = SessionStatus.ERROR
        session.error_message = f"Orchestrator failed: {str(e)}"
        raise OrchestratorError(f"Failed to create experts: {str(e)}") from e
    except Exception as e:
        session.status = SessionStatus.ERROR
        session.error_message = f"Orchestrator unexpected error: {str(e)}"
        raise OrchestratorError(f"Unexpected error in orchestrator: {str(e)}") from e
