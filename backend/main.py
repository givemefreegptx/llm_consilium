"""Main FastAPI application with all endpoints."""

import json
import asyncio
from typing import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings, AVAILABLE_PROVIDERS
from backend.models.requests import StartCouncilRequest
from backend.models.session import (
    CouncilSession,
    SessionStatus,
    get_session,
    delete_session,
    create_session,
)
from backend.models.responses import (
    CouncilSessionResponse,
    SessionStatusResponse,
    ProvidersResponse,
    ProviderInfo,
    DefaultPromptsResponse,
    MessageExportResponse,
)
from backend.pipeline.engine import run_pipeline, PipelineError
from backend.pipeline.prompt_builder import get_default_prompts


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    settings = get_settings()
    print(f"Starting {settings.app_name}")
    yield
    # Shutdown
    print("Shutting down")


app = FastAPI(
    title="AI Council API",
    description="AI-powered expert debate system",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "AI Council API", "version": "1.0.0"}


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/api/council/start")
async def start_council(request: StartCouncilRequest):
    """
    Start a new AI Council session.

    Creates a session and initiates the debate pipeline.
    Use the session_id to connect to the SSE stream.
    """
    from .models.session import SessionConfig

    config = SessionConfig(
        question=request.question,
        num_experts=request.num_experts,
        num_rounds=request.num_rounds,
        provider=request.provider,
        model=request.model,
        orchestrator_prompt=request.orchestrator_prompt,
        judge_prompt=request.judge_prompt,
    )

    # Create session
    session = create_session(config)

    # Start pipeline in background
    asyncio.create_task(_run_pipeline_async(session.id))

    return CouncilSessionResponse(
        session_id=session.id,
        status=session.status.value,
        created_at=session.created_at,
    )


async def _run_pipeline_async(session_id: str):
    """Run pipeline and store events for the session."""
    session = get_session(session_id)
    if not session:
        return

    # We'll store events that can be retrieved by the stream endpoint
    # For now, events are generated on-the-fly in the stream
    pass


@app.get("/api/council/{session_id}/stream")
async def stream_events(session_id: str):
    """
    SSE stream for session events.

    Connects to the debate pipeline and streams events in real-time.
    Events include: orchestrator_start, orchestrator_done, round_start,
    expert_start, expert_done, round_done, closing_start, closing_done,
    judge_start, judge_done, session_done, error
    """
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events."""
        try:
            async for event in run_pipeline(session.config):
                yield f"event: {event['event']}\ndata: {json.dumps(event['data'])}\n\n"
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/council/{session_id}/status")
async def get_session_status(session_id: str):
    """Get current session status."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    completed_experts = len(
        [m for m in session.messages if m.round == session.current_round]
    )

    return SessionStatusResponse(
        session_id=session.id,
        status=session.status.value,
        current_round=session.current_round,
        total_rounds=session.config.num_rounds,
        completed_experts=completed_experts,
        total_experts=len(session.experts)
        if session.experts
        else session.config.num_experts,
    )


@app.get("/api/council/{session_id}/messages")
async def get_messages(session_id: str):
    """Get all messages for a session."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return {
        "session_id": session_id,
        "messages": [
            {
                "id": m.id,
                "round": m.round,
                "phase": m.phase.value,
                "expert_id": m.expert_id,
                "order_in_round": m.order_in_round,
                "content": m.content,
                "tokens_used": m.tokens_used,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in session.messages
        ],
    }


@app.get("/api/council/{session_id}/export")
async def export_session(session_id: str):
    """Export session as markdown."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    markdown = session.to_markdown()

    return MessageExportResponse(session_id=session_id, markdown=markdown)


@app.delete("/api/council/{session_id}")
async def delete_council_session(session_id: str):
    """Delete a session."""
    success = delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")

    return {"message": "Session deleted"}


@app.get("/api/providers")
async def get_providers():
    """Get list of available providers and models."""
    providers = []
    for provider_id, info in AVAILABLE_PROVIDERS.items():
        providers.append(
            ProviderInfo(id=provider_id, name=info["name"], models=info["models"])
        )

    return ProvidersResponse(providers=providers)


@app.get("/api/prompts/defaults")
async def get_default_prompts_endpoint():
    """Get default prompts."""
    prompts = get_default_prompts()

    return DefaultPromptsResponse(
        orchestrator=prompts["orchestrator"],
        judge=prompts["judge"],
        expert=prompts["expert"],
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
