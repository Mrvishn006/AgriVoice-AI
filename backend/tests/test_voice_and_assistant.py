from app.core.rate_limiter import ai_rate_limiter


def test_multiturn_cotton_yellow_leaves_conversation_flow(client, auth_headers):
    ai_rate_limiter.reset()

    # Turn 1: Initial question -> asks stage
    r1 = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "My cotton leaves are turning yellow.",
            "language_code": "en",
            "input_mode": "voice",
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["intent"] == "crop_health"
    assert d1["is_live_ai"] is False
    assert "stage" in d1["answer_text"].lower() or "age" in d1["answer_text"].lower()
    sid = d1["session_id"]

    # Turn 2: Stage -> asks lower vs entire plant
    r2 = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "Around 45 days.",
            "language_code": "en",
            "session_id": sid,
            "input_mode": "voice",
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert "lower" in d2["answer_text"].lower()

    # Turn 3: Leaf pattern -> asks watering/soil wetness
    r3 = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "Mostly lower leaves.",
            "language_code": "en",
            "session_id": sid,
            "input_mode": "voice",
        },
    )
    assert r3.status_code == 200
    d3 = r3.json()
    assert "watering" in d3["answer_text"].lower() or "wet" in d3["answer_text"].lower()

    # Turn 4: Moisture -> qualified explanation
    r4 = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "Soil stays wet after rain.",
            "language_code": "en",
            "session_id": sid,
            "input_mode": "voice",
        },
    )
    assert r4.status_code == 200
    d4 = r4.json()
    assert "drainage" in d4["answer_text"].lower()
    assert "kvk" in d4["answer_text"].lower()

    # History & clear
    r_hist = client.get("/api/v1/assistant/history", headers=auth_headers)
    assert r_hist.status_code == 200
    assert len(r_hist.json()) == 8

    r_clear = client.delete("/api/v1/assistant/history", headers=auth_headers)
    assert r_clear.status_code == 200
    assert r_clear.json()["deleted_messages"] == 8


def test_telugu_and_hindi_voice_responses_preserve_language(client, auth_headers):
    ai_rate_limiter.reset()

    r_te = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "నా పత్తి ఆకులు పసుపుగా మారుతున్నాయి",
            "language_code": "te",
            "input_mode": "voice",
        },
    )
    assert r_te.status_code == 200
    assert r_te.json()["language_code"] == "te"
    assert r_te.json()["bcp47_locale"] == "te-IN"
    assert "పత్తి" in r_te.json()["answer_text"]

    r_hi = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "मेरी कपास की पत्तियां पीली हो रही हैं",
            "language_code": "hi",
            "input_mode": "voice",
        },
    )
    assert r_hi.status_code == 200
    assert r_hi.json()["language_code"] == "hi"
    assert r_hi.json()["bcp47_locale"] == "hi-IN"
    assert "कपास" in r_hi.json()["answer_text"]


def test_voice_transcribe_honest_unconfigured_fallback(client, auth_headers):
    r_empty = client.post(
        "/api/v1/voice/transcribe",
        headers=auth_headers,
        files={"audio": ("empty.wav", b"", "audio/wav")},
        data={"language_code": "te"},
    )
    assert r_empty.status_code == 400

    r_valid = client.post(
        "/api/v1/voice/transcribe",
        headers=auth_headers,
        files={"audio": ("sample.wav", b"RIFF0000WAVEfmt ", "audio/wav")},
        data={"language_code": "te"},
    )
    assert r_valid.status_code == 200
    body = r_valid.json()
    assert body["is_available"] is False
    assert body["provider_used"] == "on_device_recommended"


def test_assistant_greetings_paddy_water_empty_and_crop_context(client, auth_headers):
    ai_rate_limiter.reset()
    for greeting in ("Hi", "Hello"):
        r_greet = client.post(
            "/api/v1/assistant/ask",
            headers=auth_headers,
            json={"question": greeting, "language_code": "en"},
        )
        assert r_greet.status_code == 200
        greet_body = r_greet.json()
        assert greet_body["answer_text"]
        assert greet_body["intent"] == "general"

    r_weather = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={"question": "What is the weather today?", "language_code": "en"},
    )
    assert r_weather.status_code == 200
    assert r_weather.json()["intent"] == "weather"

    r_paddy = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={"question": "How much water does paddy need?", "language_code": "en"},
    )
    assert r_paddy.status_code == 200
    paddy_body = r_paddy.json()
    assert paddy_body["intent"] == "irrigation"
    assert "paddy" in paddy_body["answer_text"].lower() or "flooding" in paddy_body["answer_text"].lower()

    r_empty = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={"question": "", "language_code": "en"},
    )
    assert r_empty.status_code == 422

    r_crop = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={
            "question": "How do I treat this issue safely?",
            "language_code": "en",
            "crop_context": {
                "crop_type": "Tomato",
                "confidence_level": "medium",
                "possible_causes": [{"name": "Leaf Spot Risk"}],
                "safe_next_steps": ["Remove infected lower leaves and keep field drainage clear."],
            },
        },
    )
    assert r_crop.status_code == 200
    crop_body = r_crop.json()
    assert "tomato" in crop_body["answer_text"].lower() or "drainage" in crop_body["answer_text"].lower()


def test_ai_providers_diagnostics_failover_and_voice_synthesize(client, auth_headers, monkeypatch):
    r_diag = client.get("/api/v1/assistant/providers", headers=auth_headers)
    assert r_diag.status_code == 200
    diag = r_diag.json()
    assert "active_text_provider" in diag
    assert "any_live_ai_configured" in diag

    r_tts_unconf = client.post(
        "/api/v1/voice/synthesize",
        headers=auth_headers,
        json={"text": "Namaskaram farmer", "language_code": "te"},
    )
    assert r_tts_unconf.status_code == 200
    tts_body = r_tts_unconf.json()
    assert tts_body["is_available"] is False
    assert tts_body["provider_used"] == "on_device_recommended"

    # Simulate multi-provider failover: Gemini fails -> OpenAI succeeds
    from app.core.config import get_settings
    from app.providers.ai_provider import ConfigurableAIProvider

    settings = get_settings()
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "fake-gemini-key")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "fake-openai-key")
    monkeypatch.setattr(settings, "AI_PROVIDER", "auto")

    async def fail_gemini(self, system_prompt, user_prompt, fallback_intent="general"):
        raise RuntimeError("Simulated Gemini outage")

    async def ok_openai(self, system_prompt, user_prompt, fallback_intent="general"):
        return {
            "answer_text": "OpenAI failover answered your paddy query.",
            "intent": "irrigation",
            "follow_up_questions": ["What stage is the paddy?"],
            "confidence_note": "Failover live response.",
        }

    monkeypatch.setattr(ConfigurableAIProvider, "_call_gemini_text", fail_gemini)
    monkeypatch.setattr(ConfigurableAIProvider, "_call_openai_text", ok_openai)
    ai_rate_limiter.reset()
    r_failover = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={"question": "How much water does paddy need?", "language_code": "en"},
    )
    assert r_failover.status_code == 200
    fb = r_failover.json()
    assert fb["is_live_ai"] is True
    assert fb["provider_used"] == "openai"
    assert "failover" in fb["answer_text"].lower()

