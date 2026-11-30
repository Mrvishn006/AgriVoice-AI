from datetime import datetime, timezone
import re
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.db.models import ConversationMessage, User
from app.providers.ai_provider import ConfigurableAIProvider
from app.providers.language_detector import detect_input_language
from app.providers.languages import get_language_spec
from app.providers.weather_provider import fetch_weather_with_cache, search_locations_open_meteo
from app.services.mandi.cache import get_mandi_service

_COMMODITY_ALIASES: dict[str, str] = {
    "cotton": "Cotton",
    "పత్తి": "Cotton",
    "patti": "Cotton",
    "kapas": "Cotton",
    "कपास": "Cotton",
    "paddy": "Paddy",
    "వరి": "Paddy",
    "vari": "Paddy",
    "rice": "Rice",
    "బియ్యం": "Rice",
    "धान": "Paddy",
    "tomato": "Tomato",
    "టమోటా": "Tomato",
    "టమాట": "Tomato",
    "टमाटर": "Tomato",
    "chilli": "Dry Chillies",
    "mirchi": "Dry Chillies",
    "మిర్చి": "Dry Chillies",
    "మిరప": "Dry Chillies",
    "maize": "Maize",
    "మొక్కజొన్న": "Maize",
    "makka": "Maize",
    "onion": "Onion",
    "ఉల్లిపాయ": "Onion",
    "ఉల్లి": "Onion",
    "pyaz": "Onion",
    "groundnut": "Groundnut",
    "వేరుశనగ": "Groundnut",
    "soyabean": "Soyabean",
    "soybean": "Soyabean",
    "turmeric": "Turmeric",
    "పసుపు": "Turmeric",
    "wheat": "Wheat",
    "గోధుమ": "Wheat",
    "गेहूं": "Wheat",
    "potato": "Potato",
    "ఆలుగడ్డ": "Potato",
    "bengal gram": "Bengal Gram",
    "red gram": "Arhar (Tur/Red Gram)",
    "arhar": "Arhar (Tur/Red Gram)",
    "banana": "Banana",
}

_KNOWN_MANDI_LOCATIONS: dict[str, tuple[str, Optional[str]]] = {
    "warangal": ("Warangal", "Telangana"),
    "వరంగల్": ("Warangal", "Telangana"),
    "karimnagar": ("Karimnagar", "Telangana"),
    "కరీంనగర్": ("Karimnagar", "Telangana"),
    "nizamabad": ("Nizamabad", "Telangana"),
    "నిజామాబాద్": ("Nizamabad", "Telangana"),
    "khammam": ("Khammam", "Telangana"),
    "ఖమ్మం": ("Khammam", "Telangana"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "హైదరాబాద్": ("Hyderabad", "Telangana"),
    "nalgonda": ("Nalgonda", "Telangana"),
    "adilabad": ("Adilabad", "Telangana"),
    "siddipet": ("Siddipet", "Telangana"),
    "suryapet": ("Suryapet", "Telangana"),
    "mahabubnagar": ("Mahabubnagar", "Telangana"),
    "guntur": ("Guntur", "Andhra Pradesh"),
    "గుంటూరు": ("Guntur", "Andhra Pradesh"),
    "vijayawada": ("Vijayawada", "Andhra Pradesh"),
    "విజయవాడ": ("Vijayawada", "Andhra Pradesh"),
    "kurnool": ("Kurnool", "Andhra Pradesh"),
    "anantapur": ("Anantapur", "Andhra Pradesh"),
    "kadapa": ("Kadapa", "Andhra Pradesh"),
    "nashik": ("Nashik", "Maharashtra"),
    "indore": ("Indore", "Madhya Pradesh"),
    "ludhiana": ("Ludhiana", "Punjab"),
    "telangana": ("", "Telangana"),
    "andhra pradesh": ("", "Andhra Pradesh"),
    "maharashtra": ("", "Maharashtra"),
}

_MANDI_TRIGGER_TOKENS = (
    "price",
    "mandi",
    "market",
    "rate",
    "quintal",
    "dhara",
    "bhav",
    "ధర",
    "మండి",
    "మార్కెట్",
    "भाव",
    "मंडी",
)

_WEATHER_TRIGGER_TOKENS = (
    "weather",
    "rain",
    "rainfall",
    "forecast",
    "temperature",
    "humidity",
    "వాతావరణం",
    "వర్షం",
    "ఎండ",
    "मौसम",
    "बारिश",
    "तापमान",
    "vaatavaranam",
)


def _extract_mandi_filters(question: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    q_low = question.lower()
    commodity: Optional[str] = None
    for alias, canonical in _COMMODITY_ALIASES.items():
        if alias in q_low:
            commodity = canonical
            break

    market: Optional[str] = None
    state: Optional[str] = None
    for loc_key, (loc_market, loc_state) in _KNOWN_MANDI_LOCATIONS.items():
        if loc_key in q_low:
            if loc_market:
                market = loc_market
            if loc_state:
                state = loc_state
            break

    return commodity, market, state


def _extract_weather_location(question: str) -> Optional[str]:
    q_low = question.lower()
    for loc_key, (loc_market, _) in _KNOWN_MANDI_LOCATIONS.items():
        if loc_market and loc_key in q_low:
            return loc_market

    m = re.search(r"\b(?:in|at|for|near)\s+([A-Z][a-zA-Z]{2,24}(?:\s+[A-Z][a-zA-Z]{2,20})?)", question)
    if m:
        candidate = m.group(1).strip()
        if candidate.lower() not in {"india", "farm", "field", "today", "tomorrow", "telangana", "andhra"}:
            return candidate
    return None


class AssistantService:
    """Conversational AI companion service with live Mandi/Weather grounding and DB persistence."""

    def __init__(self) -> None:
        self.ai_provider = ConfigurableAIProvider()

    async def ask(
        self,
        db: Session,
        user: Optional[User],
        question: str,
        language_code: str = "auto",
        session_id: Optional[str] = None,
        input_mode: str = "voice",
        assistant_mode: str = "auto",
        response_style: str = "balanced",
        extra_context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        sid = session_id or str(uuid.uuid4())
        clean_q = question.strip()
        lang_det = detect_input_language(clean_q, preferred_language=language_code or "auto")
        lang_spec = get_language_spec(lang_det.language_code)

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
                message_text=clean_q,
                input_mode=input_mode,
            )
            db.add(user_msg)
            db.commit()
        elif isinstance(extra_context, dict) and isinstance(extra_context.get("client_history"), list):
            for item in extra_context["client_history"][-10:]:
                if isinstance(item, dict) and item.get("role") in ("user", "assistant") and item.get("message_text"):
                    history.append({"role": str(item["role"]), "message_text": str(item["message_text"])})

        context: dict[str, Any] = {
            "farmer_name": user.full_name if user else "Friend",
            "district": user.district if user else None,
            "state": user.state if user else None,
            "village": user.village if user else None,
            "code_switched": lang_det.code_switched,
            "language_detection_reason": lang_det.reason,
        }
        if extra_context:
            cleaned_extra = {k: v for k, v in extra_context.items() if k != "client_history"}
            if cleaned_extra:
                context["crop_analysis"] = cleaned_extra

        # Live tool grounding when query is in auto / agriculture mode
        q_low = clean_q.lower()
        if assistant_mode != "general":
            if any(tok in q_low for tok in _MANDI_TRIGGER_TOKENS):
                try:
                    commodity, market, state = _extract_mandi_filters(clean_q)
                    mandi_svc = get_mandi_service()
                    mandi_res = await mandi_svc.fetch_prices(
                        db,
                        commodity=commodity,
                        market=market,
                        state=state or (user.state if user and not market else None),
                        page=1,
                        page_size=5,
                    )
                    if not (mandi_res.get("items") or []) and market and commodity:
                        broader = await mandi_svc.fetch_prices(
                            db,
                            commodity=commodity,
                            state=state,
                            page=1,
                            page_size=5,
                        )
                        if broader.get("items") and not broader.get("is_demo"):
                            mandi_res = broader
                    # Strictly filter out demonstration prices from assistant voice responses
                    if mandi_res.get("is_demo"):
                        context["live_mandi"] = {
                            "items": [],
                            "is_live": False,
                            "status": "UNAVAILABLE",
                            "data_source": "AGMARKNET / data.gov.in",
                            "notice": "Live AGMARKNET feed is currently unreachable; demonstration rows are excluded.",
                            "last_updated": mandi_res.get("last_updated", ""),
                        }
                    else:
                        context["live_mandi"] = mandi_res
                except Exception as exc:
                    context["live_mandi"] = {
                        "items": [],
                        "is_live": False,
                        "status": "UNAVAILABLE",
                        "data_source": "AGMARKNET / data.gov.in",
                        "notice": f"Mandi lookup failed: {exc}",
                        "last_updated": datetime.now(timezone.utc).isoformat(),
                    }

            if any(tok in q_low for tok in _WEATHER_TRIGGER_TOKENS):
                try:
                    loc_query = _extract_weather_location(clean_q)
                    lat = user.latitude if user else None
                    lon = user.longitude if user else None
                    loc_name = (
                        f"{user.district}, {user.state}"
                        if user and user.district and user.state
                        else (user.district if user and user.district else None)
                    )
                    if loc_query:
                        matches = await search_locations_open_meteo(loc_query)
                        if matches:
                            lat = matches[0]["latitude"]
                            lon = matches[0]["longitude"]
                            loc_name = matches[0]["name"]
                    if lat is not None and lon is not None:
                        context["live_weather"] = await fetch_weather_with_cache(
                            db,
                            latitude=float(lat),
                            longitude=float(lon),
                            location_name=loc_name,
                        )
                except Exception:
                    pass

        ai_resp = await self.ai_provider.generate_answer(
            question=clean_q,
            language_code=lang_spec.code,
            history=history,
            context=context,
            assistant_mode=assistant_mode,
            response_style=response_style,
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
            "detected_language": lang_det.language_code,
            "code_switched": lang_det.code_switched,
            "bcp47_locale": lang_spec.bcp47_locale,
            "answer_text": ai_resp.answer_text,
            "intent": ai_resp.intent or "general",
            "assistant_mode_used": ai_resp.assistant_mode_used or (
                "general" if assistant_mode == "general" else "agriculture"
            ),
            "follow_up_questions": ai_resp.follow_up_questions or [],
            "confidence_note": ai_resp.confidence_note or "",
            "provider_used": ai_resp.provider_used or "rule_based_agronomy",
            "data_classification": ai_resp.data_classification or "VERIFIED OFFLINE KNOWLEDGE",
            "sources": ai_resp.sources or [],
            "is_live_ai": ai_resp.is_live_ai,
            "created_at": created_at,
        }

    async def summarize_conversation(
        self,
        db: Session,
        user: Optional[User],
        session_id: Optional[str] = None,
        language_code: str = "en",
    ) -> dict[str, Any]:
        lang = get_language_spec(language_code).code
        rows: list[ConversationMessage] = []
        if user is not None:
            query = db.query(ConversationMessage).filter(ConversationMessage.user_id == user.id)
            if session_id:
                query = query.filter(ConversationMessage.session_id == session_id)
            rows = list(reversed(query.order_by(ConversationMessage.created_at.desc()).limit(30).all()))

        if not rows:
            empty_msg = {
                "te": "ఇంకా సంభాషణ చరిత్ర లేదు. మీరు అడిగిన ప్రశ్నల ఆధారంగా సారాంశం ఇక్కడ కనిపిస్తుంది.",
                "hi": "अभी कोई बातचीत इतिहास नहीं है। आपके सवालों के बाद यहाँ संक्षिप्त सार दिखेगा।",
                "en": "No saved conversation messages in this session yet. Ask a few questions first and I can summarize them cleanly.",
            }[lang]
            return {
                "summary": empty_msg,
                "message_count": 0,
                "language_code": lang,
                "provider_used": "extractive_summary",
            }

        user_qs = [r.message_text.strip() for r in rows if r.role == "user"]
        bot_as = [r.message_text.strip() for r in rows if r.role == "assistant"]
        latest_followups = []
        for r in reversed(rows):
            if r.role == "assistant" and r.follow_up_questions:
                latest_followups = list(r.follow_up_questions)[:2]
                break

        topics = ", ".join(dict.fromkeys([q[:65] for q in user_qs[-4:]]))
        last_takeaway = bot_as[-1][:220] if bot_as else ""
        if lang == "te":
            summary = (
                f"మొత్తం సందేశాలు: {len(rows)}. ప్రధాన అంశాలు: {topics}. "
                f"తాజా సూచన: {last_takeaway}"
            )
            if latest_followups:
                summary += f" తదుపరి ప్రశ్న: {latest_followups[0]}"
        elif lang == "hi":
            summary = (
                f"कुल संदेश: {len(rows)}। मुख्य विषय: {topics}। "
                f"ताज़ा सलाह: {last_takeaway}"
            )
            if latest_followups:
                summary += f" अगला कदम: {latest_followups[0]}"
        else:
            summary = (
                f"Session summary ({len(rows)} messages). Topics covered: {topics}. "
                f"Latest guidance: {last_takeaway}"
            )
            if latest_followups:
                summary += f" Suggested next step: {latest_followups[0]}"

        return {
            "summary": summary,
            "message_count": len(rows),
            "language_code": lang,
            "provider_used": "extractive_summary",
        }

    @staticmethod
    def get_history(
        db: Session, user_id: int, session_id: Optional[str] = None, limit: int = 100
    ) -> list[ConversationMessage]:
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
        return deleted
