import json
import re
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_current_user
from app.core.rate_limiter import enforce_ai_rate_limit
from app.db.database import get_db
from app.db.models import User
from app.providers.ai_provider import ConfigurableAIProvider
from app.schemas.api_schemas import (
    AssistantAskRequest,
    AssistantAskResponse,
    ConversationItem,
    ConversationSummarizeRequest,
    ConversationSummarizeResponse,
)
from app.services.assistant_service import AssistantService

router = APIRouter(prefix="/assistant", tags=["AI Farming Assistant"])
assistant_service = AssistantService()
ai_diagnostics = ConfigurableAIProvider()


@router.get("/providers")
def get_ai_provider_status(current_user: Optional[User] = Depends(get_optional_current_user)):
    """Return non-secret status of configured AI, Vision, and Speech providers."""
    return ai_diagnostics.provider_diagnostics()


@router.post(
    "/ask",
    response_model=AssistantAskResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
)
async def ask_assistant(
    payload: AssistantAskRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    result = await assistant_service.ask(
        db=db,
        user=current_user,
        question=payload.question,
        language_code=payload.language_code,
        session_id=payload.session_id,
        input_mode=payload.input_mode,
        assistant_mode=payload.assistant_mode,
        response_style=payload.response_style,
        extra_context=payload.crop_context,
    )
    return AssistantAskResponse(**result)


@router.post(
    "/ask/stream",
    dependencies=[Depends(enforce_ai_rate_limit)],
)
async def ask_assistant_stream(
    payload: AssistantAskRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    """Stream conversational reply sentence-by-sentence via Server-Sent Events for low-latency voice turn-taking."""
    result = await assistant_service.ask(
        db=db,
        user=current_user,
        question=payload.question,
        language_code=payload.language_code,
        session_id=payload.session_id,
        input_mode=payload.input_mode,
        assistant_mode=payload.assistant_mode,
        response_style=payload.response_style,
        extra_context=payload.crop_context,
    )

    async def _event_stream():
        text = str(result.get("answer_text") or "")
        # Emit natural sentence chunks so TTS can start speaking on first clause immediately
        parts = [p.strip() for p in re.split(r"(?<=[.!?।\n])\s+", text) if p.strip()]
        if not parts and text:
            parts = [text]
        for idx, chunk in enumerate(parts):
            yield f"data: {json.dumps({'type': 'chunk', 'index': idx, 'text': chunk}, ensure_ascii=False)}\n\n"
        meta_payload = {
            **result,
            "created_at": result["created_at"].isoformat()
            if hasattr(result.get("created_at"), "isoformat")
            else str(result.get("created_at", "")),
        }
        yield f"data: {json.dumps({'type': 'meta', 'payload': meta_payload}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/summarize", response_model=ConversationSummarizeResponse)
async def summarize_conversation(
    payload: ConversationSummarizeRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    result = await assistant_service.summarize_conversation(
        db=db,
        user=current_user,
        session_id=payload.session_id,
        language_code=payload.language_code,
    )
    return ConversationSummarizeResponse(**result)


@router.get("/history", response_model=list[ConversationItem])
def get_conversation_history(
    session_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = assistant_service.get_history(db=db, user_id=current_user.id, session_id=session_id, limit=limit)
    return [
        ConversationItem(
            id=r.id,
            session_id=r.session_id,
            role=r.role,
            language_code=r.language_code,
            message_text=r.message_text,
            input_mode=r.input_mode,
            intent=r.intent,
            follow_up_questions=r.follow_up_questions or [],
            confidence_note=r.confidence_note,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.delete("/history")
def clear_conversation_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = assistant_service.clear_history(db=db, user_id=current_user.id)
    return {"deleted_messages": deleted, "status": "cleared"}
