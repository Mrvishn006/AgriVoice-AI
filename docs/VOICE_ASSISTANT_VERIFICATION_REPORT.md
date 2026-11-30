# AgriVoice AI — Next-Generation Female Voice Assistant Verification Report

**Environment Audited:** Live Local FastAPI (`http://127.0.0.1:8000`) + MySQL 8.0.46 (`agrivoice_db`) + Next.js 15 Production Server (`http://127.0.0.1:3000`) + Cloudflare Quick Tunnel  
**Cloud API Key Status during Verification:** No paid TTS, STT, or LLM API keys configured in `backend/.env`; live external weather uses keyless Open-Meteo APIs, live Mandi uses keyless data.gov.in / AGMARKNET fallback rules (demo rows strictly excluded from assistant replies), and browser speech uses `Web SpeechSynthesis` female Indian voice selection + `SpeechRecognition` / `MediaRecorder` fallback.

---

## 1. Architecture Summary

| Layer | File(s) | Implemented Capability |
|---|---|---|
| Language & Code-Switching Detector | `backend/app/providers/language_detector.py` | Detects Telugu Unicode, Hindi Devanagari, Romanized Tenglish (`eroju`, `entha`, `patti`, `vari`, `dhara`, etc.), Hinglish, and English with code-switching flag. |
| Curated Female Neural TTS Adapter | `backend/app/providers/speech_provider.py`, `backend/app/api/v1/voice.py` | Curated Indian female profiles (`vani_warm_te`, `kavya_clear_en`, `ananya_hi`) across Sarvam AI (`anushka`/`manisha`/`vidya`), Azure Neural (`te-IN-ShrutiNeural`/`en-IN-NeerjaNeural`/`hi-IN-SwaraNeural`), Google Cloud TTS, OpenAI TTS (`nova`/`shimmer`), ElevenLabs, plus honest `on_device_recommended` fallback. |
| AI Companion Brain + Live Tool Grounding | `backend/app/providers/ai_provider.py`, `backend/app/providers/knowledge_retrieval.py`, `backend/app/services/assistant_service.py`, `backend/app/api/v1/assistant.py` | Persona **"Vani"** (original female voice personality), multi-turn **Cotton** & **Paddy** yellowing dialogue without repeating answered questions, live Open-Meteo weather grounding (`live_weather_tool`), live AGMARKNET mandi grounding (`live_mandi_tool` — rejects demonstration data), verified companion knowledge (`Machine Learning`, `Cybersecurity`, `Mobile Wi-Fi Troubleshooting`, `Programming / Python`, `Organic Farming`, `Livestock`), SSE sentence streaming (`POST /api/v1/assistant/ask/stream`), and conversation summarization (`POST /api/v1/assistant/summarize`). |
| Frontend Speech Engine & 6-State Orb UI | `web/src/lib/speech.ts`, `web/src/lib/api-client.ts`, `web/src/lib/offline-engine.ts`, `web/src/app/assistant/page.tsx`, `web/src/app/profile/page.tsx` | Animated 6-state Voice Orb (`IDLE`, `LISTENING`, `PROCESSING`, `SPEAKING`, `INTERRUPTED`, `ERROR`), barge-in interruption, pause/resume/stop playback, speed/volume controls, female voice ranking (`Shruti`, `Neerja`, `Heera`, `Swara`, Google female voices), punctuation chunking, `MediaRecorder` clip fallback, and full offline engine parity. |

---

## 2. Automated Test Suite Results

- **Backend Pytest (`backend/`):** **45 / 45 passed** (`31.72s`) covering Auth/Profile, Crop Doctor ONNX/OOD, Email/OTP, Integrity/FAO-56/RAG, Irrigation/Knowledge/Schemes, Mandi Adapters, Weather/AGMARKNET, and `test_voice_female_upgrade.py` (female voice catalog, mocked Sarvam `anushka` TTS & unconfigured fallback, Tenglish code-switching, multi-turn Paddy yellowing, ML/Cybersecurity/Wi-Fi/Python, `/ask/stream` SSE, and `/summarize`).
- **Frontend Static & Unit Checks (`web/`):**
  - `npm run typecheck` (`tsc --noEmit`): **0 errors**
  - `npx eslint . --max-warnings=0`: **0 errors, 0 warnings**
  - `npx vitest run`: **9 / 9 passed** across 3 files (`voice-companion.test.ts`, `offline-and-onnx.test.ts`, `ui-components.test.tsx`)
  - `npm run build`: **14 / 14 static pages compiled cleanly**
- **Playwright End-to-End (`web/tests/e2e/agrivoice.spec.ts`):** **7 / 7 passed** including Voice Companion Orb state `IDLE`, Voice Settings drawer & `Test Voice`, multi-turn Paddy yellowing follow-up, Machine Learning response, and Conversation Summary.

---

## 3. Live Measured Latency & Classification Verification

| Scenario | Classification / Provider Used | Observed HTTP Latency | Behavior Verified |
|---|---|---|---|
| Telugu Paddy Leaf Yellowing (`"నా వరి ఆకులు పసుపు రంగులోకి మారుతున్నాయి"`) | `VERIFIED OFFLINE KNOWLEDGE` / `rule_based_agronomy` | **82.1 ms** | Auto-detected `lang=te`, calm Telugu reply asking older vs young leaves first. |
| Tenglish Code-Switch Mandi (`"Eroju cotton dhara entha Warangal mandi lo?"`) | `UNAVAILABLE` / `live_mandi_tool` | **10,741.3 ms** (live AGMARKNET attempt) | Auto-detected `lang=te`, `code_switched=True`, `intent=market_price`; refused to invent demo prices when live market feed was empty/unreachable. |
| Live Weather Query (`"What is the weather in Warangal right now?"`) | `LIVE API DATA` / `live_weather_tool` | **1,843.7 ms** | Geocoded Warangal + retrieved live Open-Meteo weather (`22.1°C, Overcast, humidity 57.0%`). |
| General Knowledge: Machine Learning (`short`) | `VERIFIED OFFLINE KNOWLEDGE` / `verified_knowledge_retrieval` | **9.6 ms** | Routed to `assistant_mode_used=general`, clear educational summary. |
| General Knowledge: Cybersecurity / Phishing | `VERIFIED OFFLINE KNOWLEDGE` / `verified_knowledge_retrieval` | **8.2 ms** | Actionable digital safety guidance (OTP/link safety & 2FA). |
| General Knowledge: Python Dictionaries | `VERIFIED OFFLINE KNOWLEDGE` / `verified_knowledge_retrieval` | **9.4 ms** | Key-value coding explanation cleanly structured. |
| General Knowledge: Mobile Wi-Fi | `VERIFIED OFFLINE KNOWLEDGE` / `verified_knowledge_retrieval` | **7.0 ms** | Step-by-step phone Wi-Fi troubleshooting checklist. |
| Streaming Endpoint (`POST /api/v1/assistant/ask/stream`) | SSE `text/event-stream` | **19.0 ms** | Emits chunked sentence frames followed by structured `meta` JSON frame. |
| Server TTS (`POST /api/v1/voice/synthesize`, unconfigured) | `on_device_recommended` | **7.4 ms** | Returns `is_available: false` cleanly with female persona `kavya_clear_en` so browser fallback speaks seamlessly. |

---

## 4. Honest Hardware & Environment Limitations

1. **Cloud TTS / STT / LLM APIs:** Neither `SARVAM_API_KEY`, `AZURE_SPEECH_KEY`, `GOOGLE_TTS_API_KEY`, `ELEVENLABS_API_KEY`, `GEMINI_API_KEY`, nor `OPENAI_API_KEY` is configured in `backend/.env`. Real cloud adapters are implemented server-side (`SpeechProvider` & `ConfigurableAIProvider`), verified in mocked unit tests, and fall back honestly to on-device browser Speech APIs + verified local retrieval when absent.
2. **OS Telugu Voice Availability:** On devices/browsers without a local `te-IN` female OS voice (e.g., `Microsoft Shruti` or `Google తెలుగు`), the Assistant UI warns transparently in **Voice Settings** and suggests configuring `SARVAM_API_KEY` / `AZURE_SPEECH_KEY` for native Telugu neural playback.
3. **Browser Live Microphone Recognition:** Headless Chromium / Firefox environments may lack `SpeechRecognition` or physical microphone input; the UI surfaces clear permission/hardware error states (`ERROR`) and exposes `Record Voice Clip (Fallback)` + keyboard input cleanly.
