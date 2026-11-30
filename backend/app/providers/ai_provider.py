import asyncio
import base64
import json
import logging
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from app.core.config import get_settings
from app.core.diagnostics import get_diagnostics_registry
from app.providers.knowledge_retrieval import retrieve_verified_knowledge
from app.providers.languages import get_language_spec

logger = logging.getLogger(__name__)


@dataclass
class AIResponse:
    answer_text: str
    intent: str
    follow_up_questions: list[str]
    confidence_note: str
    provider_used: str
    is_live_ai: bool = False
    assistant_mode_used: str = "agriculture"
    data_classification: str = "VERIFIED OFFLINE KNOWLEDGE"
    sources: list[str] | None = None


@dataclass
class VisionAnalysisResult:
    possible_causes: list[dict[str, str]]
    confidence_level: str
    confidence_score: float
    follow_up_questions: list[str]
    safe_next_steps: list[str]
    prevention_guidance: list[str]
    recommend_expert: bool
    provider_used: str
    is_live_ai: bool = False
    identified_crop: Optional[str] = None


SYSTEM_PROMPT_TEMPLATE = """You are Vani, the original AgriVoice AI female voice companion — a warm, calm, friendly, and knowledgeable Indian companion helping farmers and learners across agriculture, science, technology, programming, cybersecurity, education, and everyday life.
Persona & Voice Cadence:
- Speak naturally with a warm, reassuring, friend-like Indian tone (never robotic, never imitating any real celebrity).
- Vary greetings naturally ("Hi! ఎలా ఉన్నారు?", "Don't worry, let's walk through this step by step.") and NEVER repeat "How can I help you?" mechanically after every reply.
- Respond in natural, conversational {language_name} ({language_code}) matching the user's language or code-switching style (natural Telugu/Tenglish/Hindi/English — never clunky literal translation).
- Mode requested: {assistant_mode}. Answer length style: {response_style} (short = 2 crisp sentences for quick voice playback; detailed = clear structured guidance; balanced = concise conversational paragraphs).

Safety & Data Integrity Rules:
1. For crop health symptoms (like yellowing leaves or spots), do NOT jump to a single unsupported diagnosis or ask questions the user already answered in earlier turns. Ask targeted follow-ups one or two at a time (leaf age/position, waterlogging, crop stage, undersides) and invite a daylight Crop Doctor photo.
2. NEVER invent fertilizer amounts, pesticide chemical dosages, prices, or weather values. If live_mandi or live_weather context is unavailable, state that honestly and suggest checking official KVKs or live feeds.
3. Keep sentences smooth and punctuation-clean so female neural Text-to-Speech sounds expressive and unhurried.
4. Return STRICT JSON with keys:
   "answer_text": string,
   "intent": one of ["crop_health", "weather", "irrigation", "market_price", "fertilizer", "cultivation", "govt_scheme", "general"],
   "follow_up_questions": list of 0 to 3 short strings in {language_name},
   "confidence_note": short string (<180 chars) naming sources or uncertainty.
"""


def _extract_json_block(raw: str) -> Optional[dict[str, Any]]:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        if len(lines) >= 3:
            raw = "\n".join(lines[1:-1]).strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()
    try:
        return json.loads(raw)
    except Exception:
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(raw[start : end + 1])
            except Exception:
                return None
    return None


class RuleBasedAgriEngine:
    """
    Deterministic, multi-turn agronomy-grounded fallback engine when external AI API keys
    are not configured or unreachable. Guarantees safe, non-fabricated guidance with
    stateful follow-up questions in Telugu, Hindi, and English.
    """

    @staticmethod
    def detect_intent(text: str) -> str:
        q = text.lower()
        if any(k in q for k in ["yellow", "spot", "curl", "pest", "worm", "disease", "blight", "leaf", "fung", "పసుపు", "ఆకు", "పురుగు", "తెగులు", "पील", "पत्त", "कीट", "रोग", "बीमार"]):
            return "crop_health"
        if any(k in q for k in ["irrigat", "irigat", "water", "drip", "moisture", "paddy water", "నీరు", "తడి", "పారుదల", "सिंचाई", "पानी"]):
            return "irrigation"
        if any(k in q for k in ["weather", "whether", "wether", "rain", "wind", "temp", "forecast", "వాతావరణం", "వర్షం", "मौसम", "बारिश"]):
            return "weather"
        if any(k in q for k in ["price", "mandi", "rate", "market", "cotton price", "dhara", "bhav", "quintal", "ధర", "మార్కెట్", "మండి", "भाव", "मंडी", "बाजार"]):
            return "market_price"
        if any(k in q for k in ["fertiliz", "fertliz", "urea", "dap", "npk", "manure", "ఎరువు", "యూరియా", "खाद", "यूरिया"]):
            return "fertilizer"
        if any(k in q for k in ["scheme", "pm-kisan", "pmkisan", "subsidy", "insurance", "pmfby", "kcc", "పథకం", "రాయితీ", "योजना", "सब्सिडी", "बीमा"]):
            return "govt_scheme"
        if any(k in q for k in ["seed", "sow", "harvest", "soil", "విత్తన", "నాటు", "కోత", "बीज", "बुवाई", "कटाई"]):
            return "cultivation"
        return "general"

    def _crop_consultation_answer(self, lang: str, question: str, crop_ctx: dict[str, Any]) -> AIResponse:
        q = question.lower()
        crop_name = crop_ctx.get("crop_type") or "your crop"
        causes = crop_ctx.get("possible_causes") or []
        steps = crop_ctx.get("safe_next_steps") or []
        prevention = crop_ctx.get("prevention_guidance") or []
        conf = crop_ctx.get("confidence_level", "low")

        first_cause = causes[0]["name"] if causes and isinstance(causes[0], dict) else "an unconfirmed stress or disease"
        if any(k in q for k in ["prevent", "again", "future", "stop", "నివారణ", "మళ్ళీ", "रोक", "बचाव", "दोबारा"]):
            pts = "; ".join(prevention[:3]) if prevention else "Use certified seeds, good drainage, and sticky traps."
            ans = (
                f"{crop_name} పంటలో ఇది మళ్లీ రాకుండా చేయడానికి: {pts}"
                if lang == "te"
                else f"{crop_name} में दोबारा बचाव के लिए: {pts}"
                if lang == "hi"
                else f"To prevent this issue in {crop_name} again: {pts}"
            )
            return AIResponse(
                answer_text=ans,
                intent="crop_health",
                follow_up_questions=[
                    "What safe steps should I do today?" if lang == "en" else "ఈరోజు ఏం చేయాలి?" if lang == "te" else "आज क्या कदम उठाएं?"
                ],
                confidence_note=f"Grounded in your uploaded Crop Doctor analysis (confidence: {conf}).",
                provider_used="rule_based_crop_consultation",
                is_live_ai=False,
            )

        if any(k in q for k in ["do now", "next", "treat", "spray", "action", "remedy", "ఏం చేయ", "చర్య", "మందు", "क्या कर", "उपचार", "दवा"]):
            pts = "; ".join(steps[:3]) if steps else "Inspect leaf undersides in daylight, clear drainage, and consult your local KVK."
            ans = (
                f"{crop_name} కోసం తక్షణ సురక్షిత చర్యలు ({conf} నమ్మకం): {pts}"
                if lang == "te"
                else f"{crop_name} के लिए सुरक्षित अगले कदम ({conf} विश्वास): {pts}"
                if lang == "hi"
                else f"Safe immediate actions for {crop_name} ({conf} confidence): {pts}"
            )
            return AIResponse(
                answer_text=ans,
                intent="crop_health",
                follow_up_questions=[
                    "Can I prevent this from happening again?" if lang == "en" else "ఇది మళ్లీ రాకుండా ఎలా ఆపాలి?" if lang == "te" else "इसे दोबारा होने से कैसे रोकें?"
                ],
                confidence_note="Do not spray unverified chemical dosages; confirm with KVK.",
                provider_used="rule_based_crop_consultation",
                is_live_ai=False,
            )

        ans = (
            f"మీ {crop_name} ఫోటో ప్రాథమిక అంచనా ({conf} నమ్మకం): {first_cause}. నిర్ధారణకు పొలంలో ఆకుల అడుగు భాగం మరియు నీటి నిల్వ చూడండి."
            if lang == "te"
            else f"आपकी {crop_name} फोटो की प्रारंभिक जांच ({conf} स्तर): {first_cause}। पक्की पहचान के लिए पत्तियों के नीचे और जल निकासी की जांच करें।"
            if lang == "hi"
            else f"Based on your uploaded {crop_name} check ({conf} confidence), the leading possibility is: {first_cause}. This is preliminary guidance, not a confirmed lab diagnosis."
        )
        return AIResponse(
            answer_text=ans,
            intent="crop_health",
            follow_up_questions=[
                "What should I do now?" if lang == "en" else "ఇప్పుడు ఏం చేయాలి?" if lang == "te" else "अब क्या करना चाहिए?",
                "Can I prevent this from happening again?" if lang == "en" else "మళ్లీ రాకుండా ఎలా నివారించాలి?" if lang == "te" else "दोबारा न हो इसके लिए क्या करें?",
            ],
            confidence_note="Grounded in your uploaded Crop Doctor analysis.",
            provider_used="rule_based_crop_consultation",
            is_live_ai=False,
        )

    def answer(
        self,
        question: str,
        language_code: str,
        history: Optional[list[dict[str, str]]] = None,
        context: Optional[dict[str, Any]] = None,
    ) -> AIResponse:
        lang = get_language_spec(language_code).code
        q = question.lower()
        hist = history or []
        intent = self.detect_intent(question)

        crop_ctx = (context or {}).get("crop_analysis")
        if isinstance(crop_ctx, dict) and crop_ctx:
            return self._crop_consultation_answer(lang, question, crop_ctx)

        if any(k in q for k in ["paddy", "rice", "వరి", "धान"]) and any(k in q for k in ["water", "irrigat", "నీరు", "पानी", "सिंचाई"]):
            if lang == "te":
                return AIResponse(
                    answer_text="వరి పంటకు నాట్లు వేసిన తర్వాత 2-5 సెం.మీ. నీటి నిల్వ సరిపోతుంది; పిలకలు మరియు కంకి దశల్లో నీటి ఎద్దడి లేకుండా చూసి, కోతకు 10-15 రోజుల ముందు నీరు ఆపండి.",
                    intent="irrigation",
                    follow_up_questions=["మీ వరి పంట ఇప్పుడు ఏ దశలో ఉంది?", "మీ ప్రాంతపు నేల రకం ఏమిటి?"],
                    confidence_note="వరి నీటి యాజమాన్య మార్గదర్శకం (Rule-based Fallback). ఖచ్చితమైన వాతావరణ ఆధారిత సలహాకు సిఫార్సు విభాగం చూడండి.",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                )
            if lang == "hi":
                return AIResponse(
                    answer_text="धान की फसल में रोपाई के बाद खेत में 2–5 सेमी पानी बनाए रखना पर्याप्त होता है। कल्ले फूटने और बाली निकलने की अवस्था सबसे महत्वपूर्ण है; कटाई से 10–15 दिन पहले पानी बंद करें।",
                    intent="irrigation",
                    follow_up_questions=["आपकी धान की फसल अभी किस अवस्था में है?", "आपके खेत की मिट्टी कैसी है?"],
                    confidence_note="धान सिंचाई मार्गदर्शन (Rule-based Fallback)। मौसम आधारित सलाह के लिए सिंचाई सलाहकार देखें।",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                )
            return AIResponse(
                answer_text="Paddy generally thrives with shallow 2–5 cm standing water (or Alternate Wetting and Drying) during active tillering and panicle initiation, rather than deep continuous flooding. Drain the field 10–15 days before harvest.",
                intent="irrigation",
                follow_up_questions=["What growth stage is your paddy in right now?", "Is your soil clayey or loamy?"],
                confidence_note="Paddy water management guide (Rule-based Fallback); open Irrigation Advisor for rainfall-adjusted timing.",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )

        # Live retrieved Mandi / Weather grounding before static fallback
        live_mandi = (context or {}).get("live_mandi")
        if isinstance(live_mandi, dict) and intent == "market_price":
            items = live_mandi.get("items") or []
            src = live_mandi.get("data_source", "AGMARKNET")
            ts = str(live_mandi.get("last_updated", ""))[:16]
            st = live_mandi.get("status", "UNAVAILABLE")
            match_scope = live_mandi.get("match_scope", "exact_match")
            req_market = live_mandi.get("requested_market")
            req_state = live_mandi.get("requested_state")
            if items:
                top = items[0]
                p_min = int(round(top["min_price_inr"]))
                p_max = int(round(top["max_price_inr"]))
                p_mod = int(round(top["modal_price_inr"]))
                p_date = top["price_date"]
                mkt = top["market_name"]
                stt = top["state"]
                comm = top["commodity"]

                if match_scope in ("state_fallback", "national_fallback") and req_market:
                    ans = (
                        f"ప్రస్తుతం {req_market} మార్కెట్లో {comm} ధర అందుబాటులో లేదు. అయితే అధికారిక AGMARKNET ({st}) ప్రకారం {mkt}, {stt} ({p_date}) లో {comm} మోడల్ ధర క్వింటాలుకు ₹{p_mod} (కనిష్ట ₹{p_min}, గరిష్ట ₹{p_max})."
                        if lang == "te"
                        else f"अभी {req_market} मंडी में {comm} की ताज़ा आवक दर्ज नहीं है। लेकिन आधिकारिक AGMARKNET ({st}) के अनुसार {mkt}, {stt} ({p_date}) में {comm} का मॉडल भाव ₹{p_mod}/क्विंटल (न्यूनतम ₹{p_min}, अधिकतम ₹{p_max}) है।"
                        if lang == "hi"
                        else f"{req_market} market has no reported {comm} arrivals in the current feed. Based on verified official AGMARKNET ({st}) records from {mkt}, {stt} on {p_date}, {comm} modal price is ₹{p_mod}/quintal (Min ₹{p_min}, Max ₹{p_max})."
                    )
                else:
                    ans = (
                        f"{comm} మండి ధర ({mkt}, {stt} — {p_date}, {st}): క్వింటాలుకు మోడల్ ధర ₹{p_mod} (కనిష్ట ₹{p_min} – గరిష్ట ₹{p_max})."
                        if lang == "te"
                        else f"{comm} का मंडी भाव ({mkt}, {stt} — {p_date}, {st}): मॉडल ₹{p_mod}/क्विंटल (न्यूनतम ₹{p_min}, अधिकतम ₹{p_max})।"
                        if lang == "hi"
                        else f"Verified Mandi price for {comm} at {mkt}, {stt} ({p_date}, {st}): Modal ₹{p_mod}/quintal (Min ₹{p_min}, Max ₹{p_max}). Source: {src}."
                    )
                followups = (
                    ["ఇతర మార్కెట్ల పత్తి ధరలు చూపించు", "ఈరోజు వాతావరణం ఎలా ఉంది?"]
                    if lang == "te"
                    else ["अन्य मंडियों के भाव तुलना करें", "आज का मौसम कैसा है?"]
                    if lang == "hi"
                    else ["Compare other mandis for this crop", "Check weather in my district"]
                )
                return AIResponse(
                    answer_text=ans,
                    intent="market_price",
                    follow_up_questions=followups,
                    confidence_note=f"Grounded in {st} from {src} (updated {ts})." + (
                        f" Note: {req_market} ({req_state or 'requested'}) had no direct arrivals; showing nearest official {comm} record."
                        if match_scope in ("state_fallback", "national_fallback") and req_market
                        else ""
                    ),
                    provider_used="live_mandi_tool",
                    is_live_ai=False,
                    data_classification="LIVE API DATA" if live_mandi.get("is_live") else "CACHED HISTORICAL DATA",
                    sources=[src],
                )
            ans_unavail = (
                f"క్షమించండి, ఈ ఫిల్టర్‌కు ప్రస్తుతం అధికారిక మండి ధరలు అందుబాటులో లేవు ({live_mandi.get('notice', 'UNAVAILABLE')}). నేను నకిలీ ధరలు చూపించను — కాసేపయ్యాక మండి విభాగంలో Refresh చేసి చూడండి."
                if lang == "te"
                else f"माफ़ करें, इस फसल या मंडी के लिए अभी आधिकारिक भाव उपलब्ध नहीं हैं ({live_mandi.get('notice', 'UNAVAILABLE')})। मैं अनुमानित या नकली भाव नहीं बताती — कृपया कुछ देर बाद मंडी पेज पर जांचें।"
                if lang == "hi"
                else f"Right now I could not find verified official mandi records for that query ({live_mandi.get('notice', 'UNAVAILABLE')}). I never invent market prices — please check supported crops on the Mandi tab or retry shortly."
            )
            return AIResponse(
                answer_text=ans_unavail,
                intent="market_price",
                follow_up_questions=[
                    "వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?" if lang == "te" else "वारंगल मंडी में कपास का भाव क्या है?" if lang == "hi" else "Open Mandi Prices to search all commodities"
                ],
                confidence_note=f"Live AGMARKNET status: {st} (verified {ts}).",
                provider_used="live_mandi_tool",
                is_live_ai=False,
                data_classification="UNAVAILABLE",
                sources=[src],
            )

        live_weather = (context or {}).get("live_weather")
        if isinstance(live_weather, dict) and intent in ("weather", "irrigation"):
            if live_weather.get("available") or live_weather.get("temperature_c") is not None:
                d0 = (live_weather.get("forecast") or [{}])[0]
                loc = live_weather.get("location_name", "your area")
                temp = live_weather.get("temperature_c")
                hum = live_weather.get("humidity_pct")
                rain = live_weather.get("rainfall_mm", 0)
                prob = live_weather.get("precipitation_probability_pct")
                ans = (
                    f"{loc} లో ప్రస్తుత వాతావరణం: {temp}°C ({live_weather.get('condition')}), గాలి తేమ {hum}%, వర్షం {rain} mm"
                    + (f" (వర్షపు అవకాశం {prob}%)" if prob is not None else "")
                    + ". పిచికారీ చేయడానికి గాలి వేగాన్ని ఒకసారి గమనించండి."
                    if lang == "te"
                    else f"{loc} का ताज़ा मौसम: {temp}°C ({live_weather.get('condition')}), नमी {hum}%, बारिश {rain} mm।"
                    if lang == "hi"
                    else f"Current weather in {loc}: {temp}°C ({live_weather.get('condition')}), humidity {hum}%, rainfall {rain} mm"
                    + (f", rain chance {prob}%" if prob is not None else "")
                    + (f", tomorrow's outlook: {d0.get('condition')}." if d0 else ".")
                )
                return AIResponse(
                    answer_text=ans,
                    intent=intent,
                    follow_up_questions=["Want an FAO-56 irrigation schedule for your crop?", "Check 5-day forecast?"],
                    confidence_note=f"Grounded in {live_weather.get('data_source', 'Open-Meteo')} ({str(live_weather.get('last_updated', ''))[:16]}).",
                    provider_used="live_weather_tool",
                    is_live_ai=False,
                    data_classification="LIVE API DATA" if live_weather.get("is_live") else "CACHED HISTORICAL DATA",
                    sources=[str(live_weather.get("data_source", "Open-Meteo API"))],
                )

        # Multi-turn conversation state inspection for leaf yellowing (Cotton & Paddy & Crops)
        user_turns = [h["message_text"].lower() for h in hist if h.get("role") == "user"]
        all_user_text = " ".join(user_turns + [q])
        assistant_turns = [h["message_text"].lower() for h in hist if h.get("role") == "assistant"]
        all_assistant_text = " ".join(assistant_turns)

        has_cotton = any(k in all_user_text for k in ["cotton", "పత్తి", "कपास"])
        has_paddy = any(k in all_user_text for k in ["paddy", "rice", "వరి", "धान"])
        has_yellow = any(k in all_user_text for k in ["yellow", "పసుపు", "पील"])

        if has_cotton and has_yellow:
            return self._cotton_yellow_multiturn(lang, all_user_text, all_assistant_text, q)

        if has_paddy and has_yellow:
            has_leaf_pos = any(k in all_user_text for k in ["lower", "older", "old", "upper", "new", "top", "కింది", "పాత", "పై", "పురాన", "नीचे", "ऊपर"])
            has_water = any(k in all_user_text for k in ["standing", "wet", "waterlog", "drain", "dry", "నీరు", "నిలవ", "पानी", "भराव"])
            if not has_leaf_pos:
                ans = (
                    "సరే, ఒకటొక్కటిగా చూద్దాం. మీ వరి పంటలో కింది పాత ఆకులు ముందుగా పసుపు రంగులోకి మారుతున్నాయా, లేక కొత్తగా వచ్చే పై ఆకులా?"
                    if lang == "te"
                    else "अच्छा, इसे चरण-दर-चरण समझते हैं। क्या धान की नीचे की पुरानी पत्तियाँ पहले पीली पड़ रही हैं, या ऊपर की नई पत्तियाँ?"
                    if lang == "hi"
                    else "Okay, let's check that together. Are the older lower paddy leaves turning yellow first, or are the newly grown upper leaves affected?"
                )
                return AIResponse(
                    answer_text=ans,
                    intent="crop_health",
                    follow_up_questions=["Older lower leaves", "Newer upper leaves", "Scan leaf with Crop Doctor"],
                    confidence_note="Multi-turn triage (leaf yellowing has nutritional, drainage, or blast causes).",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                    data_classification="VERIFIED OFFLINE KNOWLEDGE",
                    sources=["ICAR / IRRI Paddy Triage Guidelines"],
                )
            if not has_water:
                ans = (
                    "ధన్యవాదాలు! అది సమస్యను గుర్తించడంలో చాలా సహాయపడుతుంది. పొలంలో ప్రస్తుతం నీరు నిలబడి ఉందా లేక నేల ఆరిపోయిందా చెప్పగలరా?"
                    if lang == "te"
                    else "धन्यवाद, इससे कारण समझने में मदद मिलती है। क्या खेत में अभी पानी भरा हुआ है या मिट्टी सूखी है?"
                    if lang == "hi"
                    else "Thanks! That helps narrow it down. Can you tell me whether the field currently has standing water or dry soil?"
                )
                return AIResponse(
                    answer_text=ans,
                    intent="crop_health",
                    follow_up_questions=["Standing water in field", "Soil is moist/draining", "Dry patches"],
                    confidence_note="Multi-turn triage step 2 — checking root oxygen & drainage.",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                    data_classification="VERIFIED OFFLINE KNOWLEDGE",
                    sources=["ICAR / IRRI Paddy Triage Guidelines"],
                )
            ans = (
                "మీరు చెప్పిన వివరాల ప్రకారం పొలంలో నీరు నిలవడం వల్ల వేరు శ్వాసక్రియ లోపించడం లేదా పాత ఆకుల్లో నత్రజని లోపం కావచ్చు. ముందుగా అదనపు నీటిని తీసివేసి, కచ్చితమైన ఎరువు మోతాదు కోసం మీ Crop Doctor ఫోటోతో KVK ని సంప్రదించండి."
                if lang == "te"
                else "आपके विवरण के आधार पर जलभराव से जड़ों को ऑक्सीजन की कमी या पुरानी पत्तियों में नाइट्रोजन की कमी हो सकती है। पहले अतिरिक्त पानी निकालें और सही मात्रा के लिए KVK से पुष्टि करें।"
                if lang == "hi"
                else "Thanks for sharing both clues. Older leaf yellowing combined with standing water often points to nitrogen leaching or root hypoxia (or early sheath/blight stress). Drain excess stagnant water if flooding persists, inspect leaf undersides, and confirm any fertilizer split with your KVK."
            )
            return AIResponse(
                answer_text=ans,
                intent="crop_health",
                follow_up_questions=["Upload a paddy leaf photo in Crop Doctor", "Open Irrigation Advisor"],
                confidence_note="Qualified multi-turn explanation (not a lab confirmation; verify doses with KVK).",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
                data_classification="VERIFIED OFFLINE KNOWLEDGE",
                sources=["ICAR / IRRI Paddy Triage Guidelines"],
            )

        intent = self.detect_intent(question)
        # Continue crop_health context if previous turns were about crop_health and farmer replies with short details
        if intent == "general" and user_turns:
            prev_intent = self.detect_intent(user_turns[-1])
            if prev_intent == "crop_health":
                return self._crop_health_followup_summary(lang, all_user_text)

        # Retrieval-Augmented Grounding over verified ICAR knowledge, Disease Registry, Schemes & Crop Profiles
        is_plain_greeting = question.strip().lower().strip("!.?,") in {
            "hi", "hii", "hello", "hey", "namaste", "namaskaram", "good morning", "good evening", "నమస్కారం", "హలో", "హాయ్", "नमस्ते", "नमस्कार",
        }
        if not is_plain_greeting:
            rag_hit = retrieve_verified_knowledge(question, language_code=lang)
            if rag_hit is not None:
                prefix = (
                    f"[ధృవీకరించబడిన జ్ఞాన సమాచారం — {rag_hit.source_attribution}]\n"
                    if lang == "te"
                    else f"[सत्यापित कृषि ज्ञान — {rag_hit.source_attribution}]\n"
                    if lang == "hi"
                    else ""
                )
                return AIResponse(
                    answer_text=f"{prefix}{rag_hit.answer_snippet}",
                    intent=rag_hit.intent,
                    follow_up_questions=rag_hit.follow_ups,
                    confidence_note=(
                        f"VERIFIED OFFLINE KNOWLEDGE ({rag_hit.source_attribution[:110]}). "
                        "Limitation: no live LLM key; confirm sprays with KVK."
                    ),
                    provider_used="verified_knowledge_retrieval",
                    is_live_ai=False,
                    assistant_mode_used="general" if rag_hit.intent == "general" else "agriculture",
                    data_classification="VERIFIED OFFLINE KNOWLEDGE",
                    sources=[rag_hit.source_attribution],
                )

        if intent == "crop_health":
            return self._general_crop_health(lang, question)
        if intent == "irrigation":
            return self._irrigation_advice(lang)
        if intent == "weather":
            return self._weather_advice(lang)
        if intent == "market_price":
            return self._market_advice(lang)
        if intent == "fertilizer":
            return self._fertilizer_advice(lang)
        if intent == "govt_scheme":
            return self._scheme_advice(lang)
        if intent == "cultivation":
            return self._cultivation_advice(lang)
        return self._general_greeting_or_help(lang)

    def _cotton_yellow_multiturn(
        self,
        lang: str,
        all_user_text: str,
        all_assistant_text: str,
        current_q: str,
    ) -> AIResponse:
        has_stage = any(
            k in all_user_text
            for k in ["day", "week", "month", "flower", "boll", "vegetative", "రోజు", "వార", "दिन", "हफ्त", "सप्ताह"]
        )
        has_leaf_pos = any(
            k in all_user_text
            for k in ["lower", "upper", "top", "old", "entire", "whole", "కింది", "పై", "మొత్తం", "नीचे", "ऊपर", "पूरे"]
        )
        has_moisture = any(
            k in all_user_text
            for k in ["wet", "water", "rain", "dry", "drain", "frequent", "daily", "week", "నీరు", "తడి", "వర్షం", "पानी", "गील", "बारिश", "सूख", "सिंचाई"]
        ) and not (
            # Exclude initial cotton yellow question if it only asked without answering moisture
            len(all_user_text.split()) < 14 and "wet" not in all_user_text and "rain" not in all_user_text and "पानी" not in all_user_text and "నీరు" not in all_user_text
        )

        # Step 1: Ask crop stage
        if not has_stage:
            if lang == "te":
                return AIResponse(
                    answer_text=(
                        "పత్తి ఆకులు పసుపు రంగులోకి మారడానికి పోషక లోపం, నీరు నిలవడం లేదా రసం పీల్చే పురుగులు వంటి కారణాలు ఉండవచ్చు. "
                        "సరైన సలహా కోసం ముందుగా చెప్పండి: మీ పత్తి పంట వేసి ఎన్ని రోజులైంది (ఏ దశలో ఉంది)?"
                    ),
                    intent="crop_health",
                    follow_up_questions=[
                        "దాదాపు 30-45 రోజుల పంట",
                        "పూత లేదా కాయ దశ (60+ రోజులు)",
                        "పంట ఫోటో క్రాప్ డాక్టర్‌లో పంపుతాను",
                    ],
                    confidence_note="బహుళ-దశల సలహా (Rule-based Fallback — లైవ్ AI కీ కాన్ఫిగర్ చేయబడలేదు).",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                )
            if lang == "hi":
                return AIResponse(
                    answer_text=(
                        "कपास की पत्तियां पीली पड़ने के कई कारण हो सकते हैं — जैसे पोषक तत्वों की कमी, खेत में पानी भरना, या रस चूसने वाले कीट। "
                        "सही मार्गदर्शन के लिए पहले बताएं: आपकी कपास की फसल अभी कितने दिन की है या किस अवस्था में है?"
                    ),
                    intent="crop_health",
                    follow_up_questions=[
                        "लगभग 45 दिन की फसल है",
                        "फूल या टिंडा बनने की अवस्था (60+ दिन)",
                        "खेत का पानी और पत्तियों की स्थिति बताता हूँ",
                    ],
                    confidence_note="प्रारंभिक बहु-चरणीय सलाह (Rule-based Fallback — लाइव AI कुंजी कॉन्फ़िगर नहीं है)।",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                )
            return AIResponse(
                answer_text=(
                    "Yellow leaves on cotton can have multiple causes, such as nutrient deficiency, excess soil moisture, or sucking pests. "
                    "At what stage or age is your cotton crop right now?"
                ),
                intent="crop_health",
                follow_up_questions=[
                    "Around 45 days (vegetative)",
                    "Flowering or boll formation (60+ days)",
                    "Early seedling stage (under 25 days)",
                ],
                confidence_note="Rule-based multi-turn triage (no live cloud AI key configured).",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )

        # Step 2: Ask lower leaves vs entire plant
        if not has_leaf_pos:
            if lang == "te":
                return AIResponse(
                    answer_text="ధన్యవాదాలు. ఇప్పుడు చెప్పండి: కింది పాత ఆకులు మాత్రమే పసుపుగా మారుతున్నాయా, లేక మొక్క మొత్తం లేదా పై కొత్త ఆకులు కూడా పసుపుగా ఉన్నాయా?",
                    intent="crop_health",
                    follow_up_questions=["ఎక్కువగా కింది పాత ఆకులు", "పై కొత్త ఆకులు", "మొక్క మొత్తం పసుపుగా ఉంది"],
                    confidence_note="పంట దశ నమోదైంది; తదుపరి నిర్ధారణ ప్రశ్న (Rule-based Fallback).",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                )
            if lang == "hi":
                return AIResponse(
                    answer_text="धन्यवाद। अब बताएं: क्या केवल नीचे की पुरानी पत्तियां पीली पड़ रही हैं, या ऊपर की नई पत्तियां और पूरा पौधा पीला हो रहा है?",
                    intent="crop_health",
                    follow_up_questions=["ज्यादातर नीचे की पुरानी पत्तियां", "ऊपर की नई पत्तियां", "पूरा पौधा पीला है"],
                    confidence_note="फसल अवस्था दर्ज; अगला जांच प्रश्न (Rule-based Fallback)।",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                )
            return AIResponse(
                answer_text="Got it. Are mostly the older lower leaves turning yellow, or is the entire plant or upper young leaves turning yellow?",
                intent="crop_health",
                follow_up_questions=["Mostly lower leaves", "Upper young leaves", "Entire plant"],
                confidence_note="Stage recorded; asking leaf pattern (Rule-based Fallback).",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )

        # Step 3: Ask watering frequency & soil wetness
        if not has_moisture and ("watering" not in all_assistant_text and "నీరు" not in all_assistant_text and "सिंचाई" not in all_assistant_text):
            if lang == "te":
                return AIResponse(
                    answer_text="అర్థమైంది. దయచేసి పొలానికి ఎంత తరచుగా నీరు పెడుతున్నారు మరియు నేల తడిగా నిలిచి ఉంటోందా లేదా చెప్పండి.",
                    intent="crop_health",
                    follow_up_questions=["ఇటీవల వర్షం వల్ల నేల తడిగా ఉంది", "వారానికి ఒకసారి నీరు పెడుతున్నాను", "నేల పొడిగా ఉంది"],
                    confidence_note="లక్షణాల ఆధారిత తదుపరి ప్రశ్న (Rule-based Fallback).",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                )
            if lang == "hi":
                return AIResponse(
                    answer_text="ठीक है। कृपया बताएं कि आप सिंचाई कितनी बार करते हैं और क्या खेत की मिट्टी लगातार गीली रहती है?",
                    intent="crop_health",
                    follow_up_questions=["हाल की बारिश से मिट्टी गीली है", "हर 7-10 दिन में सिंचाई", "मिट्टी सूखी रहती है"],
                    confidence_note="लक्षणों के आधार पर अगला प्रश्न (Rule-based Fallback)।",
                    provider_used="rule_based_agronomy",
                    is_live_ai=False,
                )
            return AIResponse(
                answer_text="Please describe your watering frequency and whether the soil remains wet or waterlogged around the roots.",
                intent="crop_health",
                follow_up_questions=["Soil stays wet after rain", "Irrigating once a week", "Soil is mostly dry"],
                confidence_note="Checking moisture stress before giving qualified advice (Rule-based Fallback).",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )

        # Step 4: Qualified explanation based on collected multi-turn info
        lower_leaves = any(k in all_user_text for k in ["lower", "old", "కింది", "नीचे"])
        wet_soil = any(k in all_user_text for k in ["wet", "rain", "waterlog", "తడి", "వర్షం", "నిలిచ", "गील", "बारिश", "जमा"])

        if lang == "te":
            cause_summary = (
                "మీరు చెప్పిన వివరాల ప్రకారం (కింది ఆకులు పసుపుగా మారడం"
                + (" మరియు నేల తడిగా ఉండటం" if wet_soil else "")
                + "), ఇది ప్రధానంగా వేరు ప్రాంతంలో నీరు నిలవడం వల్ల ఆక్సిజన్ లోపం లేదా నత్రజని/మెగ్నీషియం పోషక లోపం వల్ల జరిగే అవకాశం ఉంది."
            )
            return AIResponse(
                answer_text=(
                    f"{cause_summary} వెంటనే చేయవలసిన సురక్షిత చర్యలు: 1) పొలంలో అదనపు నీరు బయటకు పోయేలా కాలువలు తీసి, నేల పై పొర ఆరే వరకు తదుపరి నీరు ఆపండి. "
                    "2) ఆకుల కింద తెల్లదోమ లేదా పేనుబంక ఉందో గమనించండి. 3) పసుపు పెరిగితే క్రాప్ డాక్టర్‌లో ఫోటో అప్‌లోడ్ చేయండి లేదా స్థానిక KVK అధికారితో నేల పరీక్ష ఆధారిత పోషక మోతాదును నిర్ధారించుకోండి."
                ),
                intent="crop_health",
                follow_up_questions=["ఇప్పుడు క్రాప్ డాక్టర్‌లో ఫోటో అప్‌లోడ్ చేయాలా?", "తదుపరి నీటిపారుదల ఎప్పుడు పెట్టాలి?"],
                confidence_note="జాగ్రత్తగా పరిమిత అంచనా (Rule-based Fallback) — కచ్చితమైన నిర్ధారణకు ఫోటో లేదా KVK పరీక్ష అవసరం.",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            cause_summary = (
                "आपकी जानकारी के अनुसार (नीचे की पत्तियां पीली होना"
                + (" और मिट्टी में अधिक नमी रहना" if wet_soil else "")
                + "), यह जड़ों में अधिक पानी के कारण ऑक्सीजन की कमी या नाइट्रोजन/मैग्नीशियम पोषक तत्व की कमी के संकेत हो सकते हैं।"
            )
            return AIResponse(
                answer_text=(
                    f"{cause_summary} सुरक्षित अगले कदम: 1) खेत से अतिरिक्त पानी की निकासी करें और ऊपरी मिट्टी सूखने तक अगली सिंचाई रोकें। "
                    "2) पत्तियों के नीचे सफेद मक्खी या माहू की जांच करें। 3) बिना मिट्टी जांच या नजदीकी कृषि विज्ञान केंद्र (KVK) की सलाह के रासायनिक छिड़काव न करें।"
                ),
                intent="crop_health",
                follow_up_questions=["क्या मैं क्रॉप डॉक्टर में फोटो अपलोड करूं?", "अगली सिंचाई कब करनी चाहिए?"],
                confidence_note="सीमित प्रारंभिक मार्गदर्शन (Rule-based Fallback) — पक्की पुष्टि के लिए फोटो या KVK जांच कराएं।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )

        moisture_phrase = "combined with prolonged soil wetness" if wet_soil else "with current watering conditions"
        leaf_phrase = "older lower leaves yellowing first" if lower_leaves else "leaf yellowing"
        return AIResponse(
            answer_text=(
                f"Based on what you shared ({leaf_phrase} {moisture_phrase}), two common possibilities are: "
                "(1) root oxygen stress from excess moisture restricting nutrient uptake, or (2) mobile nutrient deficiency such as Nitrogen or Magnesium. "
                "Safe next steps: First, clear field drainage and pause irrigation until the top 5–8 cm of soil dries slightly. "
                "Second, inspect leaf undersides for whiteflies or aphids. Third, because visual symptoms overlap, upload a clear leaf photo in Crop Doctor and confirm any fertilizer or spray dose with your local KVK."
            ),
            intent="crop_health",
            follow_up_questions=["Should I check irrigation timing now?", "How do I take a good Crop Doctor photo?"],
            confidence_note="Qualified explanation from multi-turn triage (Rule-based Fallback; not a confirmed lab diagnosis).",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _crop_health_followup_summary(self, lang: str, all_user_text: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text="మీరు ఇచ్చిన వివరాలకు ధన్యవాదాలు. లక్షణాలు ఒకటి కంటే ఎక్కువ కారణాల వల్ల రాగలవు కాబట్టి, దయచేసి పంట ఆకు ఫోటోను క్రాప్ డాక్టర్‌లో అప్‌లోడ్ చేసి స్థానిక KVK సలహా తీసుకోండి.",
                intent="crop_health",
                follow_up_questions=["నేను క్రాప్ డాక్టర్ ఉపయోగిస్తాను"],
                confidence_note="ప్రాథమిక మార్గదర్శకం (Rule-based Fallback).",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text="जानकारी के लिए धन्यवाद। चूंकि कई रोगों के लक्षण एक जैसे दिख सकते हैं, कृपया क्रॉप डॉक्टर में साफ फोटो अपलोड करें और नजदीकी KVK विशेषज्ञ से पुष्टि करें।",
                intent="crop_health",
                follow_up_questions=["मैं क्रॉप डॉक्टर खोलूँगा"],
                confidence_note="प्रारंभिक सलाह (Rule-based Fallback)।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text="Thank you for those details. Because visual plant symptoms often overlap between nutrient stress, drainage issues, and pests, please upload a clear daylight photo in Crop Doctor and verify treatment with your local KVK before spraying.",
            intent="crop_health",
            follow_up_questions=["What safe prevention steps can I take today?"],
            confidence_note="Qualified guidance (Rule-based Fallback).",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _general_crop_health(self, lang: str, question: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text=(
                    "మీ పంట సమస్యను జాగ్రత్తగా అర్థం చేసుకోవాలనుకుంటున్నాను. ఆకుల రంగు మారడం లేదా మచ్చలు "
                    "పోషక లోపం, శిలీంధ్ర తెగులు లేదా పురుగుల వల్ల కావచ్చు. దయచేసి పంట పేరు, వయసు మరియు లక్షణాలు చెప్పండి."
                ),
                intent="crop_health",
                follow_up_questions=[
                    "ఇది ఏ పంట మరియు ఎన్ని రోజుల పంట?",
                    "కింది ఆకులు లేదా పై కొత్త ఆకులు ప్రభావితమయ్యాయా?",
                    "ఇటీవల నీరు నిలిచిందా లేదా పిచికారీ చేశారా?",
                ],
                confidence_note="ప్రారంభ మార్గదర్శకం (Rule-based Fallback). KVK అధికారిని సంప్రదించండి.",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text=(
                    "आपकी फसल की समस्या को सही से समझने के लिए कुछ और जानकारी जरूरी है। "
                    "पत्तियों पर दाग या मुरझाना पोषण की कमी, फफूंद रोग या कीटों के कारण हो सकता है। कृपया फसल का नाम, उम्र और लक्षण बताएं।"
                ),
                intent="crop_health",
                follow_up_questions=[
                    "यह कौन-सी फसल है और बुवाई को कितने दिन हुए हैं?",
                    "क्या समस्या नीचे की पत्तियों पर है या ऊपर की नई पत्तियों पर?",
                    "क्या आपने हाल ही में खाद या पानी दिया है?",
                ],
                confidence_note="प्रारंभिक सलाह (Rule-based Fallback)।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text=(
                "To give safe crop-health guidance without guessing, I need a bit more context about what you are seeing in the field."
            ),
            intent="crop_health",
            follow_up_questions=[
                "Which crop is affected and how many days old is it?",
                "Are symptoms on lower leaves, upper leaves, or stems?",
                "Is this affecting a few plants or the whole field?",
            ],
            confidence_note="Safe advisory only (Rule-based Fallback); verify treatments with local KVK.",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _irrigation_advice(self, lang: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text=(
                    "నీటిపారుదల సలహా మీ పంట దశ, నేల రకం మరియు రాబోయే వర్షపు సూచనపై ఆధారపడి ఉంటుంది. "
                    "ఉదయం లేదా సాయంత్రం నీరు పెట్టడం వల్ల ఆవిరి నష్టం తగ్గుతుంది."
                ),
                intent="irrigation",
                follow_up_questions=["మీరు ఏ పంట పండిస్తున్నారు?", "మీ పొలం నల్ల రేగడి నేలా లేదా ఎర్ర నేలా?", "డ్రిప్ లేదా కాలువ నీరు ఉపయోగిస్తున్నారా?"],
                confidence_note="వాతావరణ ఆధారిత సాధారణ సూచన (Rule-based Fallback).",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text=(
                    "सिंचाई की सही योजना आपकी फसल की अवस्था, मिट्टी के प्रकार और बारिश के पूर्वानुमान पर निर्भर करती है। "
                    "सुबह या शाम को सिंचाई करने से पानी की बचत होती है।"
                ),
                intent="irrigation",
                follow_up_questions=["आपकी फसल कौन-सी है?", "मिट्टी काली, दोमट या रेतीली है?", "सिंचाई का तरीका क्या है (ड्रिप, फव्वारा या क्यारी)?"],
                confidence_note="सामान्य सिंचाई मार्गदर्शन (Rule-based Fallback)।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text=(
                "Good irrigation timing depends on your crop stage, soil water-holding capacity, and upcoming rainfall. "
                "Irrigating early morning or late evening reduces evaporation loss. Open Irrigation Advisor for a weather-adjusted schedule."
            ),
            intent="irrigation",
            follow_up_questions=["What crop and growth stage is in the field?", "Is your soil black clay, loamy, or sandy?"],
            confidence_note="General irrigation principle (Rule-based Fallback).",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _weather_advice(self, lang: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text="మీ ప్రాంతపు తాజా వాతావరణం, వర్ష సూచన మరియు పిచికారీ హెచ్చరికలను 'వాతావరణ సమాచారం' విభాగంలో చూడవచ్చు.",
                intent="weather",
                follow_up_questions=["మీ జిల్లా పేరు చెబుతారా?"],
                confidence_note="లైవ్ Open-Meteo వాతావరణ డేటా.",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text="आपके क्षेत्र का ताजा मौसम, बारिश का पूर्वानुमान और छिड़काव अलर्ट 'मौसम की जानकारी' में उपलब्ध हैं।",
                intent="weather",
                follow_up_questions=["कृपया अपने जिले का नाम बताएं।"],
                confidence_note="लाइव Open-Meteo मौसम सेवा।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text="You can view live temperature, humidity, wind, rainfall forecast, and spraying alerts in Weather Intelligence.",
            intent="weather",
            follow_up_questions=["Would you like me to check weather for a specific district?"],
            confidence_note="Uses Open-Meteo live weather feed when online.",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _market_advice(self, lang: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text="పంటల మండి ధరలను చూడటానికి 'మండి ధరలు' విభాగంలో మీ పంట మరియు మార్కెట్‌ను ఎంచుకోండి.",
                intent="market_price",
                follow_up_questions=["మీరు ఏ పంట ధర తెలుసుకోవాలి?"],
                confidence_note="అందుబాటులో ఉన్న మండి డేటాను మాత్రమే చూపుతుంది.",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text="फसलों के मंडी भाव देखने के लिए 'मंडी भाव' अनुभाग में अपनी फसल और मंडी चुनें।",
                intent="market_price",
                follow_up_questions=["आप किस फसल का भाव जानना चाहते हैं?"],
                confidence_note="केवल सत्यापित या स्पष्ट चिह्नित संदर्भ भाव।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text="Open Mandi Prices to select your crop and nearby market. Live Agmarknet feeds and demonstration data are clearly separated.",
            intent="market_price",
            follow_up_questions=["Which crop and market are you checking today?"],
            confidence_note="AgriVoice never fabricates live market prices.",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _fertilizer_advice(self, lang: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text="ఎరువుల వాడకం నేల పరీక్ష (సాయిల్ హెల్త్ కార్డ్) మరియు పంట దశపై ఆధారపడి ఉండాలి. నత్రజనిని విడతలుగా వేయడం ఉత్తమం.",
                intent="fertilizer",
                follow_up_questions=["మీరు ఏ పంటకు ఎరువు వేయాలి?", "ఇటీవల నేల పరీక్ష చేయించారా?"],
                confidence_note="సాయిల్ హెల్త్ కార్డ్ లేదా KVK సలహా పాటించండి.",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text="उर्वरक का उपयोग मिट्टी की जांच (सॉइल हेल्थ कार्ड) और फसल की अवस्था के अनुसार करना चाहिए। नाइट्रोजन को किस्तों में देना अधिक लाभकारी है।",
                intent="fertilizer",
                follow_up_questions=["आप किस फसल के लिए खाद पूछ रहे हैं?", "क्या आपने मिट्टी की जांच करवाई है?"],
                confidence_note="सही मात्रा के लिए मृदा स्वास्थ्य कार्ड या कृषि अधिकारी से सलाह लें।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text="Fertilizer timing works best when guided by a Soil Health Card and crop growth stage. Splitting nitrogen across basal and active stages improves uptake.",
            intent="fertilizer",
            follow_up_questions=["Which crop and growth stage are you planning fertilizer for?", "Have you done a recent soil test?"],
            confidence_note="General best practice (Rule-based Fallback).",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _scheme_advice(self, lang: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text="PM-KISAN, PMFBY, KCC మరియు సాయిల్ హెల్త్ కార్డ్ పథకాల అర్హత మరియు అధికారిక లింక్‌లను 'ప్రభుత్వ పథకాలు'లో చూడండి.",
                intent="govt_scheme",
                follow_up_questions=["మీరు ఏ పథకం గురించి తెలుసుకోవాలి?"],
                confidence_note="అధికారిక .gov.in లింక్‌లు మరియు చివరి ధృవీకరణ తేదీతో.",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text="PM-KISAN, PMFBY, KCC और मृदा स्वास्थ्य कार्ड की पात्रता व आवेदन लिंक 'सरकारी योजनाएं' में देखें।",
                intent="govt_scheme",
                follow_up_questions=["आप किस योजना के बारे में जानना चाहते हैं?"],
                confidence_note="सत्यापित सरकारी स्रोत और अंतिम जांच तिथि के साथ।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text="Check Government Schemes for PM-KISAN, PMFBY Crop Insurance, KCC, Soil Health Card, and PMKSY with official .gov.in links and verification dates.",
            intent="govt_scheme",
            follow_up_questions=["Which scheme are you looking to apply for?"],
            confidence_note="Includes last-verified timestamps.",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _cultivation_advice(self, lang: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text="విత్తన ఎంపిక, నేల తయారీ మరియు కోత పద్ధతుల కోసం 'వ్యవసాయ పరిజ్ఞానం' విభాగాన్ని చూడండి లేదా మీ పంట పేరు చెప్పండి.",
                intent="cultivation",
                follow_up_questions=["మీరు ఏ పంట సాగు గురించి తెలుసుకోవాలి?"],
                confidence_note="సాధారణ సాగు మార్గదర్శకం (Rule-based Fallback).",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text="बीज चयन, खेत की तैयारी और कटाई की जानकारी के लिए 'खेती ज्ञान' देखें या फसल का नाम बताएं।",
                intent="cultivation",
                follow_up_questions=["आप किस फसल की खेती के बारे में पूछना चाहते हैं?"],
                confidence_note="सामान्य कृषि मार्गदर्शन (Rule-based Fallback)।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text="Explore seed selection, soil preparation, harvesting, and storage in Farming Knowledge, or tell me which crop you are growing.",
            intent="cultivation",
            follow_up_questions=["Which crop and season are you planning for?"],
            confidence_note="General cultivation guidance (Rule-based Fallback).",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )

    def _general_greeting_or_help(self, lang: str) -> AIResponse:
        if lang == "te":
            return AIResponse(
                answer_text="నమస్కారం! నేను అగ్రివాయిస్ AI. పంట ఆరోగ్యం, వాతావరణం, నీటిపారుదల, మండి ధరలు లేదా ప్రభుత్వ పథకాల గురించి మీ భాషలో నన్ను అడగవచ్చు.",
                intent="general",
                follow_up_questions=["మీ పొలంలో ప్రస్తుతం ఏ పంట ఉంది?", "మీకు పంట తెగులు, వాతావరణం లేదా మండి ధరలో సహాయం కావాలా?"],
                confidence_note="ఆఫ్‌లైన్/రిఫరెన్స్ నియమ ఆధారిత సహాయం (Rule-based Fallback).",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        if lang == "hi":
            return AIResponse(
                answer_text="नमस्कार! मैं एग्रीवॉइस AI हूँ। आप मुझसे फसल रोग, मौसम, सिंचाई, मंडी भाव या सरकारी योजनाओं के बारे में अपनी भाषा में पूछ सकते हैं।",
                intent="general",
                follow_up_questions=["आपके खेत में अभी कौन-सी फसल लगी है?", "आज आपको किस विषय में मदद चाहिए?"],
                confidence_note="नियम-आधारित कृषि सहायता (Rule-based Fallback)।",
                provider_used="rule_based_agronomy",
                is_live_ai=False,
            )
        return AIResponse(
            answer_text="Namaskaram! I am AgriVoice AI, your farming companion. Ask me about crop diseases, weather, irrigation, fertilizers, mandi prices, or government schemes.",
            intent="general",
            follow_up_questions=["Which crop are you growing right now?", "Would you like help with crop health, weather, irrigation, or schemes?"],
            confidence_note="Interactive farming assistant (Rule-based Fallback).",
            provider_used="rule_based_agronomy",
            is_live_ai=False,
        )


class ConfigurableAIProvider:
    """Routes AI text & vision requests to configured cloud LLM with retry/backoff or safe local fallback."""

    def __init__(self) -> None:
        self.fallback = RuleBasedAgriEngine()

    @property
    def settings(self):
        return get_settings()

    def _provider_priority_list(self) -> list[str]:
        pref = self.settings.AI_PROVIDER.lower().strip()
        configured: list[str] = []
        available = {
            "gemini": bool(self.settings.GEMINI_API_KEY.strip()),
            "openai": bool(self.settings.OPENAI_API_KEY.strip()),
            "sarvam": bool(self.settings.SARVAM_API_KEY.strip()),
        }
        if pref == "rule_based":
            return []
        if pref in available:
            if available[pref]:
                configured.append(pref)
            return configured
        for candidate in ("gemini", "openai", "sarvam"):
            if available[candidate]:
                configured.append(candidate)
        return configured

    def _active_text_provider(self) -> str:
        providers = self._provider_priority_list()
        return providers[0] if providers else "rule_based"

    def provider_diagnostics(self) -> dict[str, Any]:
        return {
            "ai_provider_setting": self.settings.AI_PROVIDER,
            "active_text_provider": self._active_text_provider(),
            "gemini_configured": bool(self.settings.GEMINI_API_KEY.strip()),
            "openai_configured": bool(self.settings.OPENAI_API_KEY.strip()),
            "sarvam_configured": bool(self.settings.SARVAM_API_KEY.strip()),
            "huggingface_vision_configured": bool(self.settings.HF_API_TOKEN.strip()),
            "speech_provider_setting": self.settings.SPEECH_PROVIDER,
            "any_live_ai_configured": bool(self._provider_priority_list()),
        }

    async def _post_with_retry(
        self,
        url: str,
        *,
        headers: Optional[dict[str, str]] = None,
        params: Optional[dict[str, str]] = None,
        json_body: dict[str, Any],
        timeout: float = 20.0,
    ) -> dict[str, Any]:
        last_exc: Optional[Exception] = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.post(url, headers=headers, params=params, json=json_body)
                    if resp.status_code >= 500 and attempt == 0:
                        await asyncio.sleep(0.6)
                        continue
                    resp.raise_for_status()
                    return resp.json()
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                last_exc = exc
                if attempt == 0:
                    await asyncio.sleep(0.6)
            except Exception as exc:
                last_exc = exc
                break
        assert last_exc is not None
        raise last_exc

    async def generate_answer(
        self,
        question: str,
        language_code: str,
        history: Optional[list[dict[str, str]]] = None,
        context: Optional[dict[str, Any]] = None,
        assistant_mode: str = "auto",
        response_style: str = "balanced",
    ) -> AIResponse:
        providers = self._provider_priority_list()
        if not providers:
            res = self.fallback.answer(question, language_code, history=history, context=context)
            res.assistant_mode_used = assistant_mode if assistant_mode != "auto" else ("general" if res.intent == "general" else "agriculture")
            get_diagnostics_registry().record_success(
                "ai_provider",
                data_source=f"Local Retrieval & Agronomy Engine ({res.provider_used})",
                api_response_status="LOCAL_KNOWLEDGE_ENGINE",
                cache_status="verified_offline_kb",
                records_retrieved=1,
                updated_data=False,
                extra_notes="No paid cloud LLM key configured; using verified ICAR/govt/general knowledge retrieval.",
            )
            return res

        lang_spec = get_language_spec(language_code)
        system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            language_name=lang_spec.name_en,
            language_code=lang_spec.code,
            assistant_mode=assistant_mode,
            response_style=response_style,
        )
        history_text = ""
        if history:
            recent = history[-10:]
            history_text = "\n".join(f"{h['role'].upper()}: {h['message_text']}" for h in recent)
        rag_hint = retrieve_verified_knowledge(question, language_code=lang_spec.code)
        rag_block = (
            f"Verified local reference: [{rag_hint.source_attribution}] {rag_hint.answer_snippet}\n"
            if rag_hint is not None
            else ""
        )
        user_prompt = (
            f"Recent conversation:\n{history_text}\n\n"
            f"User context & live retrieved data: {json.dumps(context or {}, ensure_ascii=False)}\n"
            f"{rag_block}"
            f"User question: {question}"
        )
        fallback_intent = self.fallback.detect_intent(question)

        for provider in providers:
            try:
                if provider == "gemini":
                    data = await self._call_gemini_text(system_prompt, user_prompt, fallback_intent)
                elif provider == "openai":
                    data = await self._call_openai_text(system_prompt, user_prompt, fallback_intent)
                elif provider == "sarvam":
                    data = await self._call_sarvam_text(system_prompt, user_prompt, fallback_intent)
                else:
                    data = None

                if data and data.get("answer_text"):
                    used_srcs = [rag_hint.source_attribution] if rag_hint else [f"Live AI ({provider})"]
                    return AIResponse(
                        answer_text=str(data["answer_text"]),
                        intent=str(data.get("intent", fallback_intent)),
                        follow_up_questions=[str(x) for x in data.get("follow_up_questions", [])[:3]],
                        confidence_note=str(data.get("confidence_note", "Live AI guidance; verify farm sprays with local KVK."))[:240],
                        provider_used=provider,
                        is_live_ai=True,
                        assistant_mode_used=assistant_mode if assistant_mode != "auto" else ("general" if str(data.get("intent")) == "general" else "agriculture"),
                        data_classification="LIVE API DATA",
                        sources=used_srcs,
                    )
            except Exception as exc:
                logger.warning("External AI provider '%s' failed (%s); trying next provider or fallback.", provider, exc)

        res = self.fallback.answer(question, language_code, history=history, context=context)
        res.assistant_mode_used = assistant_mode if assistant_mode != "auto" else ("general" if res.intent == "general" else "agriculture")
        return res

    @staticmethod
    def _coerce_text_payload(raw_text: str, fallback_intent: str) -> Optional[dict[str, Any]]:
        parsed = _extract_json_block(raw_text)
        if parsed and parsed.get("answer_text"):
            return parsed
        clean = raw_text.strip()
        if clean:
            return {
                "answer_text": clean,
                "intent": fallback_intent,
                "follow_up_questions": [],
                "confidence_note": "Live AI response; confirm chemical dosages with your local KVK.",
            }
        return None

    async def _call_gemini_text(self, system_prompt: str, user_prompt: str, fallback_intent: str = "general") -> Optional[dict[str, Any]]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.settings.GEMINI_MODEL}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
        }
        body = await self._post_with_retry(url, params={"key": self.settings.GEMINI_API_KEY}, json_body=payload)
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        return self._coerce_text_payload(text, fallback_intent)

    async def _call_openai_text(self, system_prompt: str, user_prompt: str, fallback_intent: str = "general") -> Optional[dict[str, Any]]:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.settings.OPENAI_API_KEY}"}
        payload = {
            "model": self.settings.OPENAI_MODEL,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        body = await self._post_with_retry(url, headers=headers, json_body=payload)
        text = body["choices"][0]["message"]["content"]
        return self._coerce_text_payload(text, fallback_intent)

    async def _call_sarvam_text(self, system_prompt: str, user_prompt: str, fallback_intent: str = "general") -> Optional[dict[str, Any]]:
        url = "https://api.sarvam.ai/v1/chat/completions"
        headers = {"api-subscription-key": self.settings.SARVAM_API_KEY}
        payload = {
            "model": "sarvam-m",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        body = await self._post_with_retry(url, headers=headers, json_body=payload)
        text = body["choices"][0]["message"]["content"]
        return self._coerce_text_payload(text, fallback_intent)

    async def analyze_crop_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        crop_type: Optional[str],
        crop_age_days: Optional[int],
        symptoms: Optional[str],
        affected_area: Optional[str],
        language_code: str,
    ) -> Optional[VisionAnalysisResult]:
        """
        Multimodal / Agricultural Vision Pipeline with provider failover:
        1. Gemini 2.5 Flash Vision (Primary — Indian field photos + Telugu/Hindi/English JSON triage)
        2. OpenAI gpt-4o-mini Vision (Secondary multimodal failover)
        3. HuggingFace PlantVillage Classifier (Optional specialist leaf model if HF_API_TOKEN is set)
        """
        vision_providers = [p for p in self._provider_priority_list() if p in ("gemini", "openai")]
        lang_spec = get_language_spec(language_code)
        prompt = (
            f"Analyze this crop photograph carefully for a farmer in India. Respond in {lang_spec.name_en} ({lang_spec.code}).\n"
            f"Farmer metadata: crop_type={crop_type or 'unknown'}, crop_age_days={crop_age_days or 'unknown'}, "
            f"reported_symptoms={symptoms or 'none'}, affected_area={affected_area or 'unknown'}.\n"
            "STRICT RULES:\n"
            "- Identify the crop species if visually recognizable, or explicitly state if unclear.\n"
            "- NEVER present a confirmed diagnosis; always list possible causes with uncertainty.\n"
            "- NEVER recommend pesticide dosages or restricted chemicals.\n"
            "- If image is blurry, dark, not a crop/leaf, or uncertain, set confidence_level='low' and recommend_expert=true.\n"
            "Return JSON with keys: identified_crop (string or null), possible_causes (list of {name, likelihood, reasoning}), "
            "confidence_level ('low'|'medium'|'high'), confidence_score (0.0-1.0), "
            "follow_up_questions (list of strings), safe_next_steps (list of strings), "
            "prevention_guidance (list of strings), recommend_expert (boolean)."
        )
        b64 = base64.b64encode(image_bytes).decode("ascii")
        for provider in vision_providers:
            try:
                if provider == "gemini":
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.settings.GEMINI_MODEL}:generateContent"
                    payload = {
                        "contents": [
                            {
                                "role": "user",
                                "parts": [
                                    {"text": prompt},
                                    {"inlineData": {"mimeType": mime_type, "data": b64}},
                                ],
                            }
                        ],
                        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
                    }
                    body = await self._post_with_retry(
                        url, params={"key": self.settings.GEMINI_API_KEY}, json_body=payload, timeout=25.0
                    )
                    text = body["candidates"][0]["content"]["parts"][0]["text"]
                else:
                    url = "https://api.openai.com/v1/chat/completions"
                    headers = {"Authorization": f"Bearer {self.settings.OPENAI_API_KEY}"}
                    payload = {
                        "model": self.settings.OPENAI_MODEL,
                        "temperature": 0.2,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": prompt},
                                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                                ],
                            }
                        ],
                    }
                    body = await self._post_with_retry(url, headers=headers, json_body=payload, timeout=25.0)
                    text = body["choices"][0]["message"]["content"]

                parsed = _extract_json_block(text)
                if not parsed:
                    continue
                score = float(parsed.get("confidence_score", 0.45))
                level = str(parsed.get("confidence_level", "low")).lower()
                if level not in ("low", "medium", "high"):
                    level = "low"
                raw_crop = parsed.get("identified_crop")
                identified_crop = str(raw_crop).strip() if raw_crop else None
                return VisionAnalysisResult(
                    possible_causes=parsed.get("possible_causes", []),
                    confidence_level=level,
                    confidence_score=max(0.0, min(1.0, score)),
                    follow_up_questions=[str(x) for x in parsed.get("follow_up_questions", [])[:4]],
                    safe_next_steps=[str(x) for x in parsed.get("safe_next_steps", [])],
                    prevention_guidance=[str(x) for x in parsed.get("prevention_guidance", [])],
                    recommend_expert=bool(parsed.get("recommend_expert", True)) or level == "low",
                    provider_used=f"{provider}_vision",
                    is_live_ai=True,
                    identified_crop=identified_crop,
                )
            except Exception as exc:
                logger.warning("Vision AI provider '%s' failed (%s); trying next vision model.", provider, exc)

        if self.settings.HF_API_TOKEN.strip():
            hf_res = await self._analyze_with_huggingface_classifier(image_bytes, mime_type)
            if hf_res is not None:
                return hf_res
        return None

    async def _analyze_with_huggingface_classifier(
        self, image_bytes: bytes, mime_type: str
    ) -> Optional[VisionAnalysisResult]:
        url = f"https://api-inference.huggingface.co/models/{self.settings.HF_PLANT_DISEASE_MODEL}"
        headers = {
            "Authorization": f"Bearer {self.settings.HF_API_TOKEN.strip()}",
            "Content-Type": mime_type,
        }
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(url, headers=headers, content=image_bytes)
                resp.raise_for_status()
                preds = resp.json()
            if not isinstance(preds, list) or not preds:
                return None
            top = sorted(preds, key=lambda p: float(p.get("score", 0.0)), reverse=True)[:2]
            top_score = float(top[0].get("score", 0.0))
            level = "medium" if top_score >= 0.65 else "low"
            causes = [
                {
                    "name": str(item.get("label", "Unclassified pattern")).replace("___", " — ").replace("_", " "),
                    "likelihood": f"Model confidence {int(float(item.get('score', 0.0)) * 100)}% (PlantVillage CV)",
                    "reasoning": "Classified visually against agricultural leaf dataset; field verification required.",
                }
                for item in top
            ]
            return VisionAnalysisResult(
                possible_causes=causes,
                confidence_level=level,
                confidence_score=max(0.0, min(1.0, top_score)),
                follow_up_questions=[
                    "Are these symptoms spreading across multiple plants or isolated to a few leaves?",
                    "Have you observed pests on the leaf underside or recent waterlogging?",
                ],
                safe_next_steps=[
                    "Verify the leaf close-up with your local KVK / Agriculture Officer before any chemical spray.",
                    "Maintain field drainage and remove severely wilted lower leaves cleanly.",
                ],
                prevention_guidance=[
                    "Use certified healthy seed, proper spacing, and yellow sticky traps for pest scouting."
                ],
                recommend_expert=True,
                provider_used="huggingface_plant_disease_cv",
                is_live_ai=True,
            )
        except Exception as exc:
            logger.warning("HuggingFace Plant Disease classifier failed: %s", exc)
            return None
