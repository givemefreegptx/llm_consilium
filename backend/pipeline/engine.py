"""Pipeline Engine - orchestrates the entire debate flow."""

import asyncio
import time
from typing import AsyncGenerator, Dict, Any, Optional
from datetime import datetime

from backend.pipeline.orchestrator import orchestrate, OrchestratorError
from backend.pipeline.expert import (
    generate_opening_statement,
    generate_debate_message,
    generate_closing_statement,
    ExpertError,
)
from backend.pipeline.judge import judge, JudgeError
from backend.models.session import (
    CouncilSession,
    SessionConfig,
    SessionStatus,
    Message,
    MessagePhase,
    create_session,
)
from backend.models.llm_contracts import ExpertOpinion, DebateMessage


class PipelineError(Exception):
    """Pipeline execution error."""

    pass


async def run_pipeline(
    config: SessionConfig,
    event_callback: Optional[callable] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Run the complete AI Council pipeline.

    Pipeline Flow:
    1. ORCHESTRATE - Create experts
    2. PARALLEL OPENING (Round 0) - All experts state initial positions
    3. SEQUENTIAL DEBATE (Rounds 1-N) - Experts debate in random order
    4. PARALLEL CLOSING - All experts state final positions
    5. JUDGE - Render verdict

    Args:
        config: Session configuration
        event_callback: Optional callback for events

    Yields:
        Event dictionaries for SSE streaming
    """
    start_time = time.time()
    session = create_session(config)

    try:
        # Phase 1: Orchestrator
        yield _make_event("orchestrator_start", {})

        experts = await orchestrate(session)

        yield _make_event(
            "orchestrator_done",
            {
                "topic": session.topic,
                "goal": session.goal,
                "experts": [
                    {
                        "id": e.id,
                        "name": e.name,
                        "icon": e.icon,
                        "personality": e.personality,
                        "focus": e.focus,
                        "initial_stance": e.initial_stance,
                    }
                    for e in experts
                ],
            },
        )

        # Phase 2: Parallel Opening (Round 0)
        yield _make_event(
            "round_start",
            {"round": 0, "type": "parallel", "label": "Opening Statements"},
        )

        # Run all experts in parallel for opening
        opening_tasks = []
        for i, expert in enumerate(experts):
            task = _run_expert_opening(session, expert, i)
            opening_tasks.append(task)

        opening_results = await asyncio.gather(*opening_tasks, return_exceptions=True)

        for i, result in enumerate(opening_results):
            expert = experts[i]
            if isinstance(result, Exception):
                yield _make_event(
                    "expert_error",
                    {"round": 0, "expert_id": expert.id, "error": str(result)},
                )
            else:
                opinion, message = result
                yield _make_event(
                    "expert_done",
                    {
                        "round": 0,
                        "expert_id": expert.id,
                        "phase": "opening",
                        "content": opinion.model_dump(),
                    },
                )

        yield _make_event("round_done", {"round": 0})

        # Phase 3: Sequential Debate (Rounds 1-N)
        for round_num in range(1, config.num_rounds + 1):
            session.current_round = round_num
            session.status = SessionStatus.DEBATING

            # Generate random order for this round
            debate_order = session.generate_debate_order()
            session.debate_order = debate_order

            yield _make_event(
                "round_start",
                {
                    "round": round_num,
                    "type": "sequential",
                    "order": debate_order,
                    "label": f"Debate Round {round_num}",
                },
            )

            # Run experts sequentially in random order
            for order_idx, expert_id in enumerate(debate_order):
                expert = session.get_expert_by_id(expert_id)
                if not expert:
                    continue

                yield _make_event(
                    "expert_start",
                    {
                        "round": round_num,
                        "expert_id": expert.id,
                        "expert_name": expert.name,
                        "phase": "debate",
                    },
                )

                try:
                    debate_msg, message = await _run_expert_debate(
                        session, expert, round_num, order_idx
                    )

                    yield _make_event(
                        "expert_done",
                        {
                            "round": round_num,
                            "expert_id": expert.id,
                            "phase": "debate",
                            "content": debate_msg.model_dump(),
                        },
                    )

                except Exception as e:
                    yield _make_event(
                        "expert_error",
                        {"round": round_num, "expert_id": expert.id, "error": str(e)},
                    )

            yield _make_event("round_done", {"round": round_num})

        # Phase 4: Parallel Closing
        yield _make_event("closing_start", {})
        session.status = SessionStatus.CLOSING

        closing_tasks = []
        for i, expert in enumerate(experts):
            task = _run_expert_closing(session, expert, i)
            closing_tasks.append(task)

        closing_results = await asyncio.gather(*closing_tasks, return_exceptions=True)

        for i, result in enumerate(closing_results):
            expert = experts[i]
            if isinstance(result, Exception):
                yield _make_event(
                    "expert_error",
                    {"phase": "closing", "expert_id": expert.id, "error": str(result)},
                )
            else:
                opinion, message = result
                yield _make_event(
                    "expert_done",
                    {
                        "phase": "closing",
                        "expert_id": expert.id,
                        "content": opinion.model_dump(),
                    },
                )

        yield _make_event("closing_done", {})

        # Phase 5: Judge
        yield _make_event("judge_start", {})
        session.status = SessionStatus.JUDGING

        try:
            verdict = await judge(session)

            yield _make_event("judge_done", {"verdict": verdict.model_dump()})

        except Exception as e:
            yield _make_event("error", {"error": "Judge failed", "details": str(e)})
            raise PipelineError(f"Judge phase failed: {str(e)}") from e

        # Complete
        session.total_time_seconds = time.time() - start_time

        yield _make_event(
            "session_done",
            {
                "session_id": session.id,
                "total_tokens": session.total_tokens,
                "total_time": session.total_time_seconds,
            },
        )

    except Exception as e:
        session.status = SessionStatus.ERROR
        session.error_message = str(e)
        yield _make_event("error", {"error": "Pipeline failed", "details": str(e)})
        raise PipelineError(f"Pipeline failed: {str(e)}") from e


async def _run_expert_opening(
    session: CouncilSession,
    expert,
    order_idx: int,
):
    """Run expert opening statement."""
    opinion = await generate_opening_statement(session, expert)

    message = Message(
        round=0,
        phase=MessagePhase.OPENING,
        expert_id=expert.id,
        order_in_round=order_idx,
        content=opinion.model_dump(),
    )

    session.add_message(message)

    return opinion, message


async def _run_expert_debate(
    session: CouncilSession,
    expert,
    round_num: int,
    order_idx: int,
):
    """Run expert debate message."""
    debate_msg = await generate_debate_message(session, expert, round_num)

    message = Message(
        round=round_num,
        phase=MessagePhase.DEBATE,
        expert_id=expert.id,
        order_in_round=order_idx,
        content=debate_msg.model_dump(),
    )

    session.add_message(message)

    return debate_msg, message


async def _run_expert_closing(
    session: CouncilSession,
    expert,
    order_idx: int,
):
    """Run expert closing statement."""
    opinion = await generate_closing_statement(session, expert)

    message = Message(
        round=-1,  # Special value for closing
        phase=MessagePhase.CLOSING,
        expert_id=expert.id,
        order_in_round=order_idx,
        content=opinion.model_dump(),
    )

    session.add_message(message)

    return opinion, message


def _make_event(event_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Create an event dictionary."""
    return {"event": event_type, "data": data}
