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
    "कापूस": "Cotton",
    "paddy": "Paddy",
    "వరి": "Paddy",
    "vari": "Paddy",
    "rice": "Rice",
    "బియ్యం": "Rice",
    "धान": "Paddy",
    "चावल": "Rice",
    "tomato": "Tomato",
    "టమోటా": "Tomato",
    "టమాట": "Tomato",
    "టమాటా": "Tomato",
    "टमाटर": "Tomato",
    "chilli": "Dry Chillies",
    "mirchi": "Dry Chillies",
    "మిర్చి": "Dry Chillies",
    "మిరప": "Dry Chillies",
    "मिर्च": "Dry Chillies",
    "maize": "Maize",
    "మొక్కజొన్న": "Maize",
    "makka": "Maize",
    "मक्का": "Maize",
    "onion": "Onion",
    "ఉల్లిపాయ": "Onion",
    "ఉల్లి": "Onion",
    "pyaz": "Onion",
    "प्याज": "Onion",
    "groundnut": "Groundnut",
    "వేరుశనగ": "Groundnut",
    "मूंगफली": "Groundnut",
    "soyabean": "Soyabean",
    "soybean": "Soyabean",
    "सोयाबीन": "Soyabean",
    "turmeric": "Turmeric",
    "పసుపు": "Turmeric",
    "हल्दी": "Turmeric",
    "wheat": "Wheat",
    "గోధుమ": "Wheat",
    "गेहूं": "Wheat",
    "गेहूँ": "Wheat",
    "potato": "Potato",
    "ఆలుగడ్డ": "Potato",
    "आलू": "Potato",
    "bengal gram": "Bengal Gram",
    "red gram": "Arhar (Tur/Red Gram)",
    "arhar": "Arhar (Tur/Red Gram)",
    "banana": "Banana",
}

_KNOWN_MANDI_LOCATIONS: dict[str, tuple[str, Optional[str]]] = {
    "warangal": ("Warangal", "Telangana"),
    "వరంగల్": ("Warangal", "Telangana"),
    "वारंगल": ("Warangal", "Telangana"),
    "karimnagar": ("Karimnagar", "Telangana"),
    "కరీంనగర్": ("Karimnagar", "Telangana"),
    "करीमनगर": ("Karimnagar", "Telangana"),
    "nizamabad": ("Nizamabad", "Telangana"),
    "నిజామాబాద్": ("Nizamabad", "Telangana"),
    "निजामाबाद": ("Nizamabad", "Telangana"),
    "khammam": ("Khammam", "Telangana"),
    "ఖమ్మం": ("Khammam", "Telangana"),
    "खम्मम": ("Khammam", "Telangana"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "హైదరాబాద్": ("Hyderabad", "Telangana"),
    "हैदराबाद": ("Hyderabad", "Telangana"),
    "nalgonda": ("Nalgonda", "Telangana"),
    "adilabad": ("Adilabad", "Telangana"),
    "siddipet": ("Siddipet", "Telangana"),
    "suryapet": ("Suryapet", "Telangana"),
    "mahabubnagar": ("Mahabubnagar", "Telangana"),
    "guntur": ("Guntur", "Andhra Pradesh"),
    "గుంటూరు": ("Guntur", "Andhra Pradesh"),
    "गुंटूर": ("Guntur", "Andhra Pradesh"),
    "vijayawada": ("Vijayawada", "Andhra Pradesh"),
    "విజయవాడ": ("Vijayawada", "Andhra Pradesh"),
    "kurnool": ("Kurnool", "Andhra Pradesh"),
    "anantapur": ("Anantapur", "Andhra Pradesh"),
    "kadapa": ("Kadapa", "Andhra Pradesh"),
    "nashik": ("Nashik", "Maharashtra"),
    "indore": ("Indore", "Madhya Pradesh"),
    "इंदौर": ("Indore", "Madhya Pradesh"),
    "ludhiana": ("Ludhiana", "Punjab"),
    "लुधियाना": ("Ludhiana", "Punjab"),
    "telangana": ("", "Telangana"),
    "తెలంగాణ": ("", "Telangana"),
    "तेलंगाना": ("", "Telangana"),
    "andhra pradesh": ("", "Andhra Pradesh"),
    "ఆంధ్రప్రదేశ్": ("", "Andhra Pradesh"),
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
    "రేటు",
    "రేట్",
    "भाव",
    "मंडी",
    "बाजार",
    "दाम",
    "कीमत",
    "रेट",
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


def _contains_term(q_low: str, term: str) -> bool:
    if term.isascii():
        return bool(re.search(rf"\b{re.escape(term)}\b", q_low))
    return term in q_low


def _extract_mandi_filters(question: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    q_low = question.lower()
    commodity: Optional[str] = None
    for alias, canonical in _COMMODITY_ALIASES.items():
        if _contains_term(q_low, alias):
            commodity = canonical
            break

    market: Optional[str] = None
    state: Optional[str] = None
    for loc_key, (loc_market, loc_state) in _KNOWN_MANDI_LOCATIONS.items():
        if _contains_term(q_low, loc_key):
            if loc_market:
                market = loc_market
            if loc_state:
                state = loc_state
            break

    return commodity, market, state


def _extract_weather_location(question: str) -> Optional[str]:
    q_low = question.lower()
    for loc_key, (loc_market, _) in _KNOWN_MANDI_LOCATIONS.items():
        if loc_market and _contains_term(q_low, loc_key):
            return loc_market

    m = re.search(r"\b(?:in|at|for|near)\s+([A-Z][a-zA-Z]{2,24}(?:\s+[A-Z][a-zA-Z]{2,20})?)", question)
    if m:
        candidate = m.group(1).strip()
        if candidate.lower() not in {"india", "farm", "field", "today", "tomorrow", "telangana", "andhra"}:
            return candidate
    return None


_GENERIC_MANDI_WORDS = {
    "today", "latest", "current", "show", "tell", "give", "what", "are", "the", "is",
    "in", "at", "for", "of", "and", "lo", "entha", "cheppandi", "eroju", "eeroju",
    "kya", "hai", "aaj", "batao", "bataiye", "me", "mein", "ka", "ki", "ke",
    "price", "prices", "mandi", "market", "markets", "rate", "rates", "quintal",
    "dhara", "bhav", "ధర", "ధరలు", "మండి", "మార్కెట్", "లో", "ఎంత", "ఈరోజు", "చెప్పండి",
    "भाव", "मंडी", "बाजार", "दाम", "कीमत", "रेट", "आज", "क्या", "है", "बताइए", "में",
}


def _is_unclear_input(text: str) -> bool:
    clean = (text or "").strip()
    if len(clean) < 2:
        return True
    alnum = re.findall(r"[\w\u0900-\u097F\u0C00-\u0C7F]", clean)
    if len(alnum) < 2:
        return True
    # Repeated single character or symbol noise like "aaaa" / "hmm" / "..."
    unique_chars = set(c.lower() for c in alnum)
    if len(alnum) >= 4 and len(unique_chars) == 1:
        return True
    return False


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

        if _is_unclear_input(clean_q):
            clarify = {
                "te": "క్షమించండి, మీ మాట స్పష్టంగా వినిపించలేదు. దయచేసి మళ్లీ నెమ్మదిగా చెప్పండి — ఉదాహరణకు 'వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?' అని అడగండి.",
                "hi": "माफ़ करें, आपकी बात साफ़ सुनाई नहीं दी। कृपया फिर से स्पष्ट बोलें — जैसे 'वारंगल मंडी में कपास का भाव क्या है?'",
                "en": "Sorry, I did not catch that clearly. Please tap the microphone and speak clearly — for example, 'What is the cotton price in Warangal market?'",
            }.get(lang_spec.code, "Sorry, I did not catch that clearly. Please speak again.")
            return {
                "session_id": sid,
                "language_code": lang_spec.code,
                "detected_language": lang_det.language_code,
                "code_switched": False,
                "bcp47_locale": lang_spec.bcp47_locale,
                "answer_text": clarify,
                "intent": "unclear_input",
                "assistant_mode_used": "agriculture",
                "follow_up_questions": [
                    "వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?" if lang_spec.code == "te" else "What is the cotton price in Warangal market?"
                ],
                "confidence_note": "Unclear or very short speech input detected; asking for clarification.",
                "provider_used": "input_validation_guard",
                "data_classification": "VERIFIED OFFLINE KNOWLEDGE",
                "sources": [],
                "mandi_results": [],
                "mandi_meta": None,
                "is_live_ai": False,
                "created_at": datetime.now(timezone.utc),
            }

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
        mandi_results_out: list[dict[str, Any]] = []
        mandi_meta_out: Optional[dict[str, Any]] = None
        if assistant_mode != "general":
            if any(tok in q_low for tok in _MANDI_TRIGGER_TOKENS):
                try:
                    commodity, market, state = _extract_mandi_filters(clean_q)
                    q_tokens = set(re.findall(r"[\w\u0900-\u097F\u0C00-\u0C7F]+", q_low))
                    unknown_terms = [t for t in q_tokens if t not in _GENERIC_MANDI_WORDS and len(t) >= 3]
                    if commodity is None and market is None and state is None and unknown_terms:
                        mandi_res = {
                            "items": [],
                            "is_live": False,
                            "is_demo": False,
                            "status": "UNAVAILABLE",
                            "data_source": "AGMARKNET / data.gov.in",
                            "notice": f"No verified AGMARKNET crop or market matched '{' '.join(unknown_terms[:3])}'.",
                            "last_updated": datetime.now(timezone.utc).isoformat(),
                            "match_scope": "unknown_filter",
                        }
                    else:
                        mandi_svc = get_mandi_service()
                        eff_state = state or (user.state if user and not market else None)
                        mandi_res = await mandi_svc.fetch_prices(
                            db,
                            commodity=commodity,
                            market=market,
                            state=eff_state,
                            page=1,
                            page_size=5,
                        )
                        match_scope = "exact_match"
                        if (not mandi_res.get("items") or mandi_res.get("is_demo")) and commodity and (market or eff_state):
                            # Check DB cache first for state or national fallback before hitting external API again
                            if market and eff_state:
                                st_rows, st_total = mandi_svc._query_cached_db(
                                    db, commodity=commodity, state=eff_state, include_demo=False, limit=5
                                )
                                if st_rows:
                                    mandi_res = {
                                        "items": [mandi_svc._serialize_row(r) for r in st_rows],
                                        "is_live": False,
                                        "is_demo": False,
                                        "status": "CACHED",
                                        "data_source": f"{st_rows[0].data_source} (Cached)",
                                        "notice": f"Showing cached official {commodity} prices in {eff_state}.",
                                        "last_updated": st_rows[0].price_date.isoformat(),
                                        "total": st_total,
                                    }
                                    match_scope = "state_fallback"
                                elif not mandi_svc.last_sync_error:
                                    state_res = await mandi_svc.fetch_prices(
                                        db, commodity=commodity, state=eff_state, page=1, page_size=5
                                    )
                                    if state_res.get("items") and not state_res.get("is_demo"):
                                        mandi_res = state_res
                                        match_scope = "state_fallback"
                            if not mandi_res.get("items") or mandi_res.get("is_demo"):
                                nat_rows, nat_total = mandi_svc._query_cached_db(
                                    db, commodity=commodity, include_demo=False, limit=5
                                )
                                if nat_rows:
                                    mandi_res = {
                                        "items": [mandi_svc._serialize_row(r) for r in nat_rows],
                                        "is_live": False,
                                        "is_demo": False,
                                        "status": "CACHED",
                                        "data_source": f"{nat_rows[0].data_source} (Cached)",
                                        "notice": f"Showing cached official {commodity} prices from AGMARKNET.",
                                        "last_updated": nat_rows[0].price_date.isoformat(),
                                        "total": nat_total,
                                    }
                                    match_scope = "national_fallback"
                                elif not mandi_svc.last_sync_error:
                                    nat_res = await mandi_svc.fetch_prices(
                                        db, commodity=commodity, page=1, page_size=5
                                    )
                                    if nat_res.get("items") and not nat_res.get("is_demo"):
                                        mandi_res = nat_res
                                        match_scope = "national_fallback"
                        mandi_res["match_scope"] = match_scope

                    # Strictly filter out demonstration prices from assistant voice responses
                    if mandi_res.get("is_demo"):
                        context["live_mandi"] = {
                            "items": [],
                            "is_live": False,
                            "status": "UNAVAILABLE",
                            "data_source": "AGMARKNET / data.gov.in",
                            "notice": "Live AGMARKNET feed is currently unreachable; demonstration rows are excluded.",
                            "last_updated": mandi_res.get("last_updated", ""),
                            "match_scope": "unavailable",
                            "requested_commodity": commodity,
                            "requested_market": market,
                            "requested_state": state,
                        }
                        mandi_meta_out = {
                            "requested_commodity": commodity,
                            "requested_market": market,
                            "requested_state": state,
                            "match_scope": "unavailable",
                            "status": "UNAVAILABLE",
                            "data_source": "AGMARKNET / data.gov.in",
                            "notice": "Live AGMARKNET feed is currently unreachable; demonstration rows are excluded.",
                            "last_updated": mandi_res.get("last_updated", ""),
                        }
                    else:
                        mandi_res["requested_commodity"] = commodity
                        mandi_res["requested_market"] = market
                        mandi_res["requested_state"] = state
                        context["live_mandi"] = mandi_res
                        mandi_results_out = list(mandi_res.get("items") or [])[:3]
                        mandi_meta_out = {
                            "requested_commodity": commodity,
                            "requested_market": market,
                            "requested_state": state,
                            "match_scope": mandi_res.get("match_scope", "exact_match"),
                            "status": mandi_res.get("status", "UNAVAILABLE"),
                            "data_source": mandi_res.get("data_source", "AGMARKNET / data.gov.in"),
                            "notice": mandi_res.get("notice", ""),
                            "last_updated": mandi_res.get("last_updated", ""),
                        }
                except Exception as exc:
                    context["live_mandi"] = {
                        "items": [],
                        "is_live": False,
                        "status": "UNAVAILABLE",
                        "data_source": "AGMARKNET / data.gov.in",
                        "notice": f"Mandi lookup failed: {exc}",
                        "last_updated": datetime.now(timezone.utc).isoformat(),
                        "match_scope": "error",
                    }
                    mandi_meta_out = {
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
            "mandi_results": mandi_results_out,
            "mandi_meta": mandi_meta_out,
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
