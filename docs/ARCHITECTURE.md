# AgriVoice AI – System Architecture

## High-Level Architecture

```
+-------------------------------------------------------------+
|                 Android App (Kotlin + Compose)              |
|  - 13 Material 3 Screens (te / hi / en UI + 20 ext. langs)  |
|  - Offline Crop Doctor (`onnxruntime-android` + MobileNetV3) |
|  - VoiceInputManager (Android SpeechRecognizer + errors)    |
|  - VoiceOutputManager (Android TextToSpeech)                |
|  - MVVM ViewModels + Room Offline Cache + DataStore Prefs   |
|  - Retrofit + OkHttp JWT Interceptor                        |
+------------------------------+------------------------------+
                               | HTTPS / REST JSON + Multipart
                               v
+-------------------------------------------------------------+
|                Python FastAPI Backend (/api/v1)             |
|  - Auth & Security (PBKDF2-SHA256 + JWT)                    |
|  - AssistantService (Multi-turn Q&A + Follow-up Triage)     |
|  - CropDoctorService (Pillow + MobileNetV3 ONNX + ICAR Reg) |
|  - WeatherProvider (Open-Meteo Live + DB Cache Fallback)    |
|  - MandiService (Multi-Adapter OGD/CSV/CEDA/eNAM + DB Cache)|
|  - IrrigationService (Weather + Soil + Stage Reasoning)     |
|  - KnowledgeService & SchemeService                         |
+------------------------------+------------------------------+
                               | SQLAlchemy 2.0 ORM
                               v
+-------------------------------------------------------------+
|          MySQL 8.0 Database (utf8mb4) / SQLite Dev          |
|  users, user_preferences, conversation_history, crops,      |
|  crop_analysis_records, weather_records,                    |
|  market_price_records, user_alerts                          |
+-------------------------------------------------------------+
```

## Key Safety & Honesty Guarantees
1. **No Fake Diagnoses or Pesticide Dosages**: Crop Doctor runs a calibrated 35-class MobileNetV3-Small ONNX model with low-confidence/OOD rejection (`Unable to identify the disease reliably...`), unsupported-crop advisory guardrails, and escalation to a local KVK / agriculture officer.
2. **No Fabricated Live Prices**: Mandi Intelligence uses official public `data.gov.in` AGMARKNET data without mandatory paid keys, and explicitly labels every response (`LIVE OFFICIAL DATA`, `PUBLIC DATA`, `HISTORICAL`, `CACHED`, or `DEMO`).
3. **Zero Secrets in APK**: All AI and government API keys stay on the backend via `.env`.
4. **Offline Resilience**: Room caches conversations, weather forecasts, mandi lookups, farming knowledge, and schemes locally.
