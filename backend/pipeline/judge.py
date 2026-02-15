"""Judge - analyzes the entire debate and renders a verdict."""

from backend.llm.gateway import LLMGateway, LLMError
from backend.models.llm_contracts import JudgeVerdict
from backend.models.session import CouncilSession, SessionStatus
from backend.pipeline.prompt_builder import (
    build_judge_system_prompt,
    build_judge_user_message,
)


class JudgeError(Exception):
    """Error during judgment."""

    pass


async def judge(session: CouncilSession) -> JudgeVerdict:
    """
    Analyze the debate and render a verdict.

    Args:
        session: Council session with complete discussion history

    Returns:
        JudgeVerdict with structured verdict
    """
    gateway = LLMGateway(session.config.provider, session.config.model)

    # Build messages
    system_prompt = build_judge_system_prompt(session)
    user_message = build_judge_user_message(session)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        response = await gateway.complete(
            messages=messages,
            temperature=0.5,  # Lower for more consistent, analytical output
            response_format=JudgeVerdict,
        )

        verdict: JudgeVerdict = response["parsed"]

        # Update session
        session.verdict = verdict.model_dump()
        session.status = SessionStatus.DONE

        # Update token count
        if response["usage"]:
            session.total_tokens += response["usage"].get("total_tokens", 0)

        return verdict

    except LLMError as e:
        session.status = SessionStatus.ERROR
        session.error_message = f"Judge failed: {str(e)}"
        raise JudgeError(f"Failed to render verdict: {str(e)}") from e
    except Exception as e:
        session.status = SessionStatus.ERROR
        session.error_message = f"Judge unexpected error: {str(e)}"
        raise JudgeError(f"Unexpected error in judge: {str(e)}") from e
