from datetime import datetime, timezone
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.db.models import ConversationMessage, User
from app.providers.ai_provider import ConfigurableAIProvider
from app.providers.languages import get_language_spec


class AssistantService:
    """Orchestrates multilingual voice/text Q&A and conversation persistence."""

    def __init__(self) -> None:
        self.ai_provider = ConfigurableAIProvider()

    async def ask(
        self,
        db: Session,
        user: Optional[User],
        question: str,
        language_code: str,
        session_id: Optional[str] = None,
        input_mode: str = "voice",
        extra_context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        sid = session_id or str(uuid.uuid4())
        lang_spec = get_language_spec(language_code)

        history: list[dict[str, str]] = []
        if user is not None:
            prior_rows = (
                db.query(ConversationMessage)
                .filter(
                    ConversationMessage.user_id == user.id,
                    ConversationMessage.session_id == sid,
                )
                .order_by(ConversationMessage.created_at.asc())
                .all()
            )
            history = [{"role": r.role, "message_text": r.message_text} for r in prior_rows]

            user_msg = ConversationMessage(
                user_id=user.id,
                session_id=sid,
                role="user",
                language_code=lang_spec.code,
                message_text=question.strip(),
                input_mode=input_mode,
            )
            db.add(user_msg)
            db.flush()

        context: dict[str, Any] = (
            {
                "district": user.district,
                "state": user.state,
                "primary_crops": user.preferences.primary_crops if user.preferences else [],
                "soil_type": user.preferences.soil_type if user.preferences else None,
            }
            if user is not None
            else {}
        )
        if extra_context:
            context["crop_analysis"] = extra_context

        ai_resp = await self.ai_provider.generate_answer(
            question=question.strip(),
            language_code=lang_spec.code,
            history=history,
            context=context,
        )

        created_at = datetime.now(timezone.utc)
        if user is not None:
            bot_msg = ConversationMessage(
                user_id=user.id,
                session_id=sid,
                role="assistant",
                language_code=lang_spec.code,
                message_text=ai_resp.answer_text,
                input_mode=input_mode,
                intent=(ai_resp.intent or "general")[:60],
                follow_up_questions=ai_resp.follow_up_questions,
                confidence_note=(ai_resp.confidence_note or "")[:250],
                provider_used=(ai_resp.provider_used or "rule_based_agronomy")[:60],
            )
            db.add(bot_msg)
            db.commit()
            db.refresh(bot_msg)
            created_at = bot_msg.created_at

        return {
            "session_id": sid,
            "language_code": lang_spec.code,
            "bcp47_locale": lang_spec.bcp47_locale,
            "answer_text": ai_resp.answer_text,
            "intent": ai_resp.intent or "general",
            "follow_up_questions": ai_resp.follow_up_questions or [],
            "confidence_note": ai_resp.confidence_note or "",
            "provider_used": ai_resp.provider_used or "rule_based_agronomy",
            "is_live_ai": ai_resp.is_live_ai,
            "created_at": created_at,
        }

    @staticmethod
    def get_history(db: Session, user_id: int, session_id: Optional[str] = None, limit: int = 100) -> list[ConversationMessage]:
        query = db.query(ConversationMessage).filter(ConversationMessage.user_id == user_id)
        if session_id:
            query = query.filter(ConversationMessage.session_id == session_id)
        rows = query.order_by(ConversationMessage.created_at.desc()).limit(limit).all()
        return list(reversed(rows))

    @staticmethod
    def clear_history(db: Session, user_id: int) -> int:
        deleted = (
            db.query(ConversationMessage)
            .filter(ConversationMessage.user_id == user_id)
            .delete(synchronize_session=False)
        )
        db.commit()
        return int(deleted)
