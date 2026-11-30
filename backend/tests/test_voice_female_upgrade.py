import base64
import json
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.rate_limiter import ai_rate_limiter


def test_list_curated_female_voice_profiles(client):
    r = client.get("/api/v1/voice/voices")
    assert r.status_code == 200
    voices = r.json()
    assert len(voices) >= 3
    ids = {v["voice_id"] for v in voices}
    assert {"vani_warm_te", "kavya_clear_en", "ananya_hi"}.issubset(ids)
    assert all(v["gender"] == "female" for v in voices)


def test_voice_synthesize_honest_fallback_and_mocked_female_sarvam(client, monkeypatch):
    ai_rate_limiter.reset()

    # Honest unconfigured fallback
    r_unconf = client.post(
        "/api/v1/voice/synthesize",
        json={
            "text": "Hi! Let us check your paddy crop step by step.",
            "language_code": "en",
            "voice_id": "kavya_clear_en",
            "speaking_rate": 0.96,
        },
    )
    assert r_unconf.status_code == 200
    d0 = r_unconf.json()
    assert d0["is_available"] is False
    assert d0["provider_used"] == "on_device_recommended"
    assert d0["voice_id"] == "kavya_clear_en"

    # Mocked Sarvam female neural TTS ("anushka")
    from app.api.v1 import voice as voice_api

    monkeypatch.setattr(voice_api.speech_provider.settings, "SARVAM_API_KEY", "test-sarvam-key")
    monkeypatch.setattr(voice_api.speech_provider.settings, "SARVAM_TTS_SPEAKER", "anushka")

    fake_audio = base64.b64encode(b"RIFF....WAVEfmt ").decode("ascii")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"audios": [fake_audio]}

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.post = AsyncMock(return_value=mock_resp)

    with patch("app.providers.speech_provider.httpx.AsyncClient", return_value=mock_client):
        r_live = client.post(
            "/api/v1/voice/synthesize",
            json={
                "text": "నమస్కారం! ఈరోజు మీ పంట ఎలా ఉంది?",
                "language_code": "te",
                "voice_id": "vani_warm_te",
                "speaking_rate": 0.94,
            },
        )
    assert r_live.status_code == 200
    d1 = r_live.json()
    assert d1["is_available"] is True
    assert d1["provider_used"] == "sarvam_tts"
    assert d1["audio_base64"] == fake_audio
    assert d1["voice_id"] == "vani_warm_te"
    assert "vani" in d1["message"].lower() or "sarvam" in d1["message"].lower()


def test_auto_language_and_code_switching_detection(client):
    ai_rate_limiter.reset()

    r_te = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "నా వరి పంటకు ఆకులు పసుపు రంగులోకి మారుతున్నాయి",
            "language_code": "auto",
            "input_mode": "voice",
        },
    )
    assert r_te.status_code == 200
    d_te = r_te.json()
    assert d_te["detected_language"] == "te"
    assert d_te["bcp47_locale"] == "te-IN"

    r_tenglish = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "Eroju naku cotton crop lo leaf spot problem vachindi, what should I check?",
            "language_code": "auto",
            "input_mode": "voice",
        },
    )
    assert r_tenglish.status_code == 200
    d_ten = r_tenglish.json()
    assert d_ten["detected_language"] == "te"
    assert d_ten["code_switched"] is True


def test_multiturn_paddy_yellowing_followup_and_summarize(client, auth_headers):
    ai_rate_limiter.reset()

    # Turn 1
    r1 = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "My paddy leaves are turning yellow.",
            "language_code": "en",
            "input_mode": "voice",
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    sid = d1["session_id"]
    assert "older" in d1["answer_text"].lower() or "lower" in d1["answer_text"].lower()

    # Turn 2: Older leaves
    r2 = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "Older leaves are turning yellow first.",
            "language_code": "en",
            "session_id": sid,
            "input_mode": "voice",
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert "water" in d2["answer_text"].lower() or "drainage" in d2["answer_text"].lower()

    # Summarize conversation
    r_sum = client.post(
        "/api/v1/assistant/summarize",
        headers=auth_headers,
        json={"session_id": sid, "language_code": "en"},
    )
    assert r_sum.status_code == 200
    d_sum = r_sum.json()
    assert d_sum["message_count"] >= 4
    assert "paddy" in d_sum["summary"].lower() or "older leaves" in d_sum["summary"].lower()


def test_general_companion_knowledge_and_streaming_endpoint(client):
    ai_rate_limiter.reset()

    # Machine learning
    r_ml = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "Can you explain machine learning simply?",
            "language_code": "en",
            "assistant_mode": "general",
            "response_style": "short",
        },
    )
    assert r_ml.status_code == 200
    d_ml = r_ml.json()
    assert d_ml["assistant_mode_used"] == "general"
    assert "data" in d_ml["answer_text"].lower() or "patterns" in d_ml["answer_text"].lower()

    # Cybersecurity & Wi-Fi & Python
    for q in [
        "How can I stay safe from phishing links?",
        "How to troubleshoot slow Wi-Fi on my phone?",
        "Explain what a Python dictionary does.",
    ]:
        r = client.post(
            "/api/v1/assistant/ask",
            json={"question": q, "language_code": "en", "assistant_mode": "auto"},
        )
        assert r.status_code == 200
        assert len(r.json()["answer_text"]) > 40

    # SSE streaming endpoint
    r_stream = client.post(
        "/api/v1/assistant/ask/stream",
        json={
            "question": "Explain machine learning in simple Telugu",
            "language_code": "te",
            "assistant_mode": "auto",
        },
    )
    assert r_stream.status_code == 200
    assert "text/event-stream" in r_stream.headers.get("content-type", "")
    events = []
    for line in r_stream.text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    assert any(e.get("type") == "chunk" for e in events)
    meta_events = [e for e in events if e.get("type") == "meta"]
    assert len(meta_events) == 1
    assert meta_events[0]["payload"]["language_code"] == "te"


def test_tenglish_mandi_and_weather_assistant_queries(client):
    ai_rate_limiter.reset()

    r_mandi = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "Eroju cotton dhara entha Warangal mandi lo?",
            "language_code": "auto",
            "input_mode": "voice",
        },
    )
    assert r_mandi.status_code == 200
    dm = r_mandi.json()
    assert dm["detected_language"] == "te"
    assert dm["intent"] == "market_price"
    assert dm["data_classification"] in {"LIVE API DATA", "CACHED HISTORICAL DATA", "UNAVAILABLE"}


def test_core_voice_journey_7_edge_cases(client, monkeypatch):
    """Verify Telugu, Hindi, English, unclear input, govt API unavailable, and unknown crop/market."""
    ai_rate_limiter.reset()

    # 1. Telugu query: "వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"
    r_te = client.post(
        "/api/v1/assistant/ask",
        json={"question": "వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?", "language_code": "te", "input_mode": "voice"},
    )
    assert r_te.status_code == 200
    d_te = r_te.json()
    assert d_te["language_code"] == "te"
    assert d_te["bcp47_locale"] == "te-IN"
    assert d_te["intent"] == "market_price"
    assert d_te["mandi_meta"] is not None

    # 2. Hindi query: "वारंगल मंडी में कपास का भाव क्या है?"
    r_hi = client.post(
        "/api/v1/assistant/ask",
        json={"question": "वारंगल मंडी में कपास का भाव क्या है?", "language_code": "hi", "input_mode": "voice"},
    )
    assert r_hi.status_code == 200
    d_hi = r_hi.json()
    assert d_hi["language_code"] == "hi"
    assert d_hi["bcp47_locale"] == "hi-IN"
    assert d_hi["intent"] == "market_price"

    # 3. English query: "What is the cotton price in Warangal market?"
    r_en = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What is the cotton price in Warangal market?", "language_code": "en", "input_mode": "voice"},
    )
    assert r_en.status_code == 200
    d_en = r_en.json()
    assert d_en["language_code"] == "en"
    assert d_en["intent"] == "market_price"
    assert d_en["data_classification"] != "DEMONSTRATION DATA"

    # 4. Invalid or unclear speech
    r_unclear = client.post(
        "/api/v1/assistant/ask",
        json={"question": "???", "language_code": "te", "input_mode": "voice"},
    )
    assert r_unclear.status_code == 200
    assert r_unclear.json()["intent"] == "unclear_input"

    # 5. Unknown market or crop
    r_unknown = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What is the price of dragonfruit in Atlantis market?", "language_code": "en", "input_mode": "voice"},
    )
    assert r_unknown.status_code == 200
    d_unk = r_unknown.json()
    assert d_unk["intent"] == "market_price"
    assert d_unk["data_classification"] == "UNAVAILABLE"
    assert d_unk["mandi_results"] == []

    # 6. Government API unavailable (simulated upstream failure)
    from app.services.mandi.cache import get_mandi_service

    async def fail_fetch(*args, **kwargs):
        raise RuntimeError("Simulated AGMARKNET outage")

    monkeypatch.setattr(get_mandi_service(), "fetch_prices", fail_fetch)
    r_outage = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What is the cotton price in Warangal market?", "language_code": "en", "input_mode": "voice"},
    )
    assert r_outage.status_code == 200
    d_out = r_outage.json()
    assert d_out["data_classification"] == "UNAVAILABLE"
    assert "never invent" in d_out["answer_text"].lower() or "could not find" in d_out["answer_text"].lower()


