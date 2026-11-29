from typing import Optional

from fastapi import APIRouter, Depends, Query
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
        extra_context=payload.crop_context,
    )
    return AssistantAskResponse(**result)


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
