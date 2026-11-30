# 🌾 AgriVoice AI

**Empowering Every Farmer Through the Power of Voice and AI.**

AgriVoice AI is a multilingual, voice-first **Android application and installable Progressive Web App (PWA)** paired with a Python FastAPI backend and MySQL `8.0` database. It is built for Indian farmers with varying digital literacy, allowing them to ask farming questions by voice, scan crop leaf symptoms (including offline on-device/in-browser 35-class ONNX inference), check GPS-grounded live weather forecasts, explore AGMARKNET mandi prices, plan irrigation, browse ICAR farming guides, and discover government schemes in Telugu, Hindi, English, and extensible Indian languages.

---

## 📱 Application Preview (Verified Live Web PWA + FastAPI Screenshots)

Every screenshot below was captured directly from the running **Next.js 15 PWA + FastAPI** backend (no mockups or fabricated screens).

| Voice-First Home (Mobile 390px) | Telugu Mandi Voice Reply (Mobile 390px) | Structured Price Card (Desktop) |
|---|---|---|
| ![Voice-First Home Mobile](submission/screenshots/01_home_voice_first_mobile.png) | ![Telugu Mandi Voice Reply](submission/screenshots/03_assistant_telugu_mandi_mobile.png) | ![Structured Price Card Desktop](submission/screenshots/04_assistant_mandi_desktop.png) |

| AGMARKNET Live Mandi Explorer | Crop Doctor ONNX WASM | Weather & FAO-56 ET0 | Diagnostics Live Monitor |
|---|---|---|---|
| ![Mandi Prices](submission/screenshots/05_mandi_live_prices.png) | ![Crop Doctor ONNX](submission/screenshots/06_crop_doctor_onnx.png) | ![Weather](submission/screenshots/07_weather_intelligence.png) | ![Diagnostics](submission/screenshots/08_diagnostics_live_monitor.png) |

> **Android Physical Device Screenshots Pending:** No physical Android handset or AVD emulator was connected via `adb`, so Android physical screenshots remain uncaptured and are not fabricated. The Android project builds cleanly (`lintDebug`, `testDebugUnitTest`, `assembleDebug`) and preserves all 14 Compose screens; see [`docs/screenshots/README.md`](docs/screenshots/README.md) for ADB capture steps.

### 🏆 Hackathon Submission Deliverables (`LIVELIHOODS AND SMALL BUSINESS`)
- **Pitch Deck:** [`submission/AgriVoice_AI_Pitch_Deck.pptx`](submission/AgriVoice_AI_Pitch_Deck.pptx) & [`submission/AgriVoice_AI_Pitch_Deck.pdf`](submission/AgriVoice_AI_Pitch_Deck.pdf) (10 slides)
- **3-Minute Demo Kit:** [`submission/demo/AgriVoice_AI_Demo_Script.md`](submission/demo/AgriVoice_AI_Demo_Script.md), [`AgriVoice_AI_Recording_Checklist.md`](submission/demo/AgriVoice_AI_Recording_Checklist.md), [`AgriVoice_AI_Scene_Plan.md`](submission/demo/AgriVoice_AI_Scene_Plan.md)
- **Verification & Submission Docs:** [`submission/FINAL_VERIFICATION_REPORT.md`](submission/FINAL_VERIFICATION_REPORT.md), [`submission/README_SUBMISSION.md`](submission/README_SUBMISSION.md), [`submission/LIVE_DEMO_LINK.md`](submission/LIVE_DEMO_LINK.md)

---

## 🧩 Problem Statement

Indian farmers frequently encounter practical barriers when seeking timely agricultural guidance:
- **Language barriers:** Most digital agriculture portals assume English proficiency or heavy typing.
- **Limited access to agronomy experts:** Delay in spotting nutrient deficiencies, fungal diseases, or pest outbreaks harms yield.
- **Uncertainty about local weather and irrigation timing:** Generic regional broadcasts miss hyper-local rainfall and wind spray windows.
- **Fragmented mandi market discovery:** Price transparency varies across districts and states.
- **Low awareness of government schemes:** Eligibility criteria, documents, and official portals are hard to locate quickly.

---

## 💡 Our Solution & Core Voice-First Journey

AgriVoice AI combines a **mobile-first Next.js 15 PWA** (primary demonstration platform — zero-install voice interaction in any desktop/mobile browser) and a **native Jetpack Compose Android app** backed by a stateless, modular FastAPI server:

### End-to-End 10-Step Farmer Voice Journey
1. **Open Voice-First Home:** Farmers land directly on a large tap-to-speak **Vani Voice Orb** with zero mandatory login.
2. **Select Language in 1 Tap:** Choose **తెలుగు (Telugu)**, **हिन्दी (Hindi)**, or **English** directly from hero/assistant pills (or let `Auto Detect` classify code-switched Tenglish/Hinglish).
3. **Tap Mic & Speak Naturally:** e.g., *"వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"* ("What is the cotton price in Warangal market?").
4. **Speech Capture (STT):** Browser Web Speech API (and Android `SpeechRecognizer` + `AudioClipRecorder` fallback) transcribes speech cleanly, with clear feedback on mic denial, no-speech, or unsupported browsers.
5. **Multilingual Entity & Intent NLU:** Extracts crop (`Cotton` from `పత్తి` / `कपास` / `patti`), market (`Warangal`), state (`Telangana`), and `market_price` intent without substring false positives.
6. **Genuine AGMARKNET Lookup:** Queries `api.data.gov.in` official OGD feeds with fast-fail 429/timeout handling and strict DB cache fallback (`sqlite` / `mysql` validated `min <= modal <= max`).
7. **Structured Mandi Price Card:** Renders **Crop**, **Market**, **Min / Modal / Max Price (₹/Quintal)**, **Data Date**, **Source**, and honest status badge (`LIVE OFFICIAL DATA`, `PUBLIC DATA`, `CACHED`, `HISTORICAL`, or `UNAVAILABLE`), plus explicit regional fallback notices when an exact mandi has no arrivals.
8. **Natural Regional Response:** Generates clear agronomy/market guidance in Telugu, Hindi, or English grounded strictly in fetched or cached records (never fabricates prices).
9. **Spoken Text-to-Speech (TTS):** Reads the answer aloud via Web `SpeechSynthesis` / Android `TextToSpeech` (with optional server Sarvam/OpenAI TTS) and supports instant voice barge-in.
10. **Continuous Follow-Ups & Edge-Case Safety:** Supports follow-up questions across crops, weather, and leaf symptoms, and handles offline mode (IndexedDB / Room `CACHED` lookup), unclear speech (`"???"`), unknown crops/markets, and API outages honestly.

![Core Voice-First Farmer Journey](submission/architecture/voice_first_journey.png)

- **Device GPS + Open-Meteo** provides real coordinate-based forecasts (`apparent_temperature`, cardinal wind direction, 12-hour forecast, 5-day forecast) and Open-Meteo village/town/PIN search without hardcoded default locations.
- **IndexedDB + `/sw.js` (Web PWA)** and **Room local cache + WorkManager `SyncWorker` (Android)** keep conversations, weather, mandi lookups, farming knowledge, and schemes usable offline.
- **Zero-paid-API-key architecture:** Mandi prices connect directly to Government of India OGD (`data.gov.in`) public datasets without mandatory paid keys, weather uses keyless Open-Meteo APIs, and Crop Doctor runs an open-licensed `MobileNetV3-Small` ONNX model (`5.94 MB`, `35` classes across `15` crops) both in-browser (`onnxruntime-web` WASM) and on Android (`onnxruntime-android`) / FastAPI (`onnxruntime`). Optional paid keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `SARVAM_API_KEY`, `RESEND_API_KEY`) only enhance assistant Q&A / email OTP when provided; every fallback is explicitly flagged.

---

## ✨ Key Features

| Feature | Current Implementation Status |
|---|---|
| 🎙️ **Voice Assistant (`en`, `te`, `hi` + 20 extensible languages)** | Working UI, `SpeechRecognizer` + `AudioClipRecorder` + `TextToSpeech`, race-guarded ViewModel & double-speak guard. Uses `rule_based_agronomy` fallback until `GEMINI_API_KEY`/`OPENAI_API_KEY`/`SARVAM_API_KEY` is configured in `backend/.env`. |
| 🌐 **Multilingual Indian Language Registry** | Supports English + all 22 Scheduled Indian Languages (`LanguageRegistry.kt` & `/api/v1/profile/languages`), with prioritized `en-IN`, `te-IN`, `hi-IN` flows. |
| 🌱 **Crop Doctor Image Analysis (Online + On-Device Offline ONNX)** | CameraX / Photo Picker + client JPEG downscaling + EXIF privacy stripping + `MobileNetV3-Small` ONNX model (`35` classes across `15` crops, trained on Rice Leaf, Chilli Leaf `CC-BY-4.0`, and PlantDoc `CC-BY-4.0`; `63.53%` held-out test accuracy on wild field photos, `13.41 ms` CPU latency) running both on FastAPI (`onnxruntime`) and offline inside Android (`onnxruntime-android`), with top-3 candidates, OOD/dark rejection, unsupported-crop ICAR/KVK guardrails, and TTS output. |
| 🌦️ **GPS & Live Weather Intelligence** | **Live Open-Meteo Forecast & Geocoding API verified** (keyless), Fused/LocationManager GPS (`Precise`, `Approximate`, `Denied`, `GPS Disabled`, coordinate fallback), manual search, 30-min DB cache, circuit breaker, and Room cache. |
| 💰 **Agricultural Market (Mandi) Prices (Zero-Key Public OGD)** | Multi-source adapter engine (`ogd_agmarknet_daily_json`, `data_gov_csv`, `ogd_agmarknet_variety_hist`, `ceda_agmarknet`, `enam_public`): fetches live OGD `data.gov.in` AGMARKNET prices using the public catalog key when no personal `DATA_GOV_API_KEY` is supplied, validates min <= modal <= max & dates, deduplicates hashes, caches in DB, compares markets (`/compare`), parses Telugu/Hindi voice queries (`"Warangal lo patti dhara entha?"`), and surfaces honest status (`LIVE OFFICIAL DATA`, `PUBLIC DATA`, `HISTORICAL`, `CACHED`, `DEMO`). |
| 💧 **Irrigation Guidance** | Combines crop, soil type, irrigation method, growth stage, and weather forecast rainfall to explain watering schedules. |
| 📚 **Farming Knowledge & 🏛️ Government Schemes** | Offline-cached Room + seeded multilingual agronomy guides (`en`, `te`, `hi`) and government schemes with `.gov.in` links and `last_verified` timestamps. |
| 👤 **Auth, Email OTP & Profile Management** | Phone + PIN auth (JWT HS256), Resend email OTP verification / OTP login / PIN reset (verified via mocked tests; requires `RESEND_API_KEY` + verified sender domain for live email delivery), full account deletion. |
| 📡 **Offline Sync & Diagnostics** | Connectivity monitoring, exponential backoff with `Retry-After` support, WorkManager `SyncWorker`, privacy-safe `CrashMonitor`, and `DiagnosticsScreen` (`/health/live`, `/health/ready`). |

---

## 🛠️ Technology Stack

| Layer | Technology |
|---|---|
| **Web PWA UI & State** | Next.js `15.5`, TypeScript, Tailwind CSS v4, Lucide Icons, Light & Dark Mode |
| **Web Offline & Browser AI** | IndexedDB (`idb`), Custom Service Worker (`/sw.js`), `onnxruntime-web` WASM (35-class MobileNetV3 in-browser), Web Speech API |
| **Android Language & UI** | Kotlin `2.0.20`, Jetpack Compose (BOM `2024.09.02`), Material 3 (Light & Dark Mode) |
| **Android Architecture** | MVVM, Coroutines & StateFlow, Navigation Compose |
| **Android Local Storage & Sync** | Room `2.6.1`, DataStore Preferences `1.1.1`, WorkManager `2.9.1` |
| **Android Networking & Media** | Retrofit `2.11.0`, OkHttp `4.12.0`, CameraX `1.3.4`, `onnxruntime-android`, `SpeechRecognizer`, `TextToSpeech` |
| **Backend API** | Python 3, FastAPI, Pydantic Settings, SQLAlchemy 2.0 ORM, Pillow, `onnxruntime` |
| **Database** | MySQL `8.0` (`PyMySQL`, `utf8mb4` schema) with SQLite zero-config local dev fallback |
| **Weather & External Integrations** | Open-Meteo Forecast & Geocoding APIs (live), AGMARKNET `data.gov.in` OGD adapters; optional Gemini / OpenAI / Sarvam AI & Resend |
| **Deployment** | Docker, Docker Compose (`deploy/Dockerfile`, `deploy/Dockerfile.web`), Nginx TLS reverse proxy, MySQL backup & health monitor scripts |

---

## 🏗️ System Architecture

![AgriVoice AI End-to-End System Architecture](submission/architecture/system_architecture.png)

```mermaid
flowchart LR
    Farmer(["Farmer (Voice / Camera / Touch)"]) --> Web["Web PWA (Primary Demo)<br/>Next.js 15 + IndexedDB + ONNX WASM"]
    Farmer --> Android["Native Android App<br/>Kotlin + Jetpack Compose + Room"]
    Web -->|"Web Speech API / HTTPS REST + SSE"| FastAPI
    Android -->|"HTTPS REST + Multipart + JWT Bearer"| Nginx["Nginx TLS Reverse Proxy"]
    Nginx --> FastAPI["FastAPI Backend (/api/v1)<br/>Rate Limit + Auth + NLU + Services"]
    FastAPI --> DB[("MySQL 8.0 (Production)<br/>SQLite (Local Dev Fallback)")]
    FastAPI --> OpenMeteo["Open-Meteo Live Weather & Geocoding"]
    FastAPI -.->|"Public OGD / Optional Key"| Mandi["AGMARKNET (data.gov.in)"]
    FastAPI -.->|"Optional Env Keys"| AI["Gemini / OpenAI / Sarvam AI"]
    FastAPI -.->|"Optional Env Key"| Resend["Resend Email API"]
```

For endpoint schemas and design details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md), and [docs/CONFIGURATION_GUIDE.md](docs/CONFIGURATION_GUIDE.md).

---

## 📁 Project Structure

```text
AgriVoice-AI/
├── android/                     # Native Android Studio Gradle project (minSdk 24, targetSdk 34)
│   ├── app/src/main/assets/     # Bundled MobileNetV3-Small ONNX model, labels & ICAR registry
│   ├── app/src/main/            # Kotlin source, Compose screens, ViewModels, Room, Retrofit, Voice, ONNX ML
│   ├── app/src/test/            # 28 JVM unit tests across 9 suites
│   └── app/src/androidTest/     # Instrumentation smoke test (MainActivitySmokeTest)
├── backend/                     # Python FastAPI REST backend
│   ├── app/                     # Routers (/api/v1/*), Mandi adapters, services, SQLAlchemy models, migrations
│   ├── ml/                      # Public dataset pipeline, MobileNetV3 training, ONNX export, evaluation, model card
│   ├── tests/                   # 46 pytest tests (SQLite & MySQL 8.0 compatible)
│   ├── schema.sql               # MySQL 8.0 utf8mb4 DDL (12 tables)
│   ├── requirements.txt         # Backend Python dependencies
│   └── .env.example             # Safe backend environment template
├── web/                         # Mobile-first Next.js 15 TypeScript + Tailwind PWA (Primary Hackathon Demo)
│   ├── src/app/                 # 11 App Router screens (Home, Assistant, Crop Doctor, Mandi, Weather, Irrigation, Knowledge, Schemes, Diagnostics, Profile, Offline)
│   ├── src/lib/                 # IndexedDB persistence, API client, ONNX WASM engine, offline agronomy, Speech wrapper
│   ├── public/                  # manifest.webmanifest, sw.js service worker, SVG icons, synced ONNX model
│   └── tests/                   # 10 Vitest unit/component tests + 8 Playwright Chromium E2E tests
├── deploy/                      # Production Docker Compose stack, Dockerfile.web, Nginx TLS, backups, health monitor
├── docs/                        # Architecture, API, config docs, screenshot guide, technical reports
│   ├── reports/                 # Audit, compatibility, MySQL, reliability & readiness reports
│   └── screenshots/             # Physical Android screenshot directory + ADB capture guide
├── submission/                  # Complete Hackathon submission package (Pitch Deck, Demo kit, Screenshots, Logs, Reports)
├── .env.example                 # Root environment variable template
├── .gitignore                   # Excludes .env, keystores, builds, caches, DBs, uploads, dist/
├── start_backend.bat / .ps1     # Local FastAPI launch helpers
├── verify_all.ps1               # Local backend + Android verification helper
└── README.md
```

---

## 🚀 Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/Mrvishn006/AgriVoice-AI.git
cd AgriVoice-AI
```

### 2. Backend Setup (Python + FastAPI)
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- Swagger UI: `http://localhost:8000/docs`
- Health & Readiness: `http://localhost:8000/health/live` and `http://localhost:8000/health/ready`

### 3. MySQL 8.0 Database Setup (Recommended for Production)
1. Apply [`backend/schema.sql`](backend/schema.sql) to MySQL 8.0 (creates `agrivoice_db` and all 12 `utf8mb4` tables).
2. Update `DATABASE_URL` inside `backend/.env`:
   ```env
   DATABASE_URL="mysql+pymysql://agrivoice_user:strong_password@localhost:3306/agrivoice_db?charset=utf8mb4"
   ```
3. Or run the full containerized stack (`mysql:8.0`, daily `mysql-backup`, FastAPI `backend`, `health-monitor`, `nginx`) from [`deploy/docker-compose.yml`](deploy/docker-compose.yml). See [docs/reports/PRODUCTION_DEPLOYMENT_GUIDE.md](docs/reports/PRODUCTION_DEPLOYMENT_GUIDE.md).

### 4. Web Application Setup (Next.js PWA)
```bash
cd web
cp .env.example .env.local
npm install
npm run dev
```
- Open `http://127.0.0.1:3000` (runs offline IndexedDB cache, PWA Service Worker `/sw.js`, and in-browser `onnxruntime-web` Crop Doctor automatically).
- Run static, unit, build & live E2E checks: `npm run typecheck && npm run lint && npm run test && npm run build`. See [docs/WEB_DEPLOYMENT_GUIDE.md](docs/WEB_DEPLOYMENT_GUIDE.md) and [docs/WEB_E2E_VERIFICATION_REPORT.md](docs/WEB_E2E_VERIFICATION_REPORT.md).

### 5. Android Setup (Android Studio / Gradle CLI)
1. Open the `android/` directory in Android Studio (JDK 17 or 21, Android SDK 34).
2. Configure the backend URL:
   - **Android Emulator (`debug` build default):** `http://10.0.2.2:8000/`
   - **Physical Phone over USB:** run `adb reverse tcp:8000 tcp:8000` and set `http://127.0.0.1:8000/` in **Profile Settings -> Backend Server Connection**.
   - **Production HTTPS (`release` build):** pass `-PAGRIVOICE_PROD_BASE_URL="https://api.yourdomain.com/"` plus your signing keystore properties (`AGRIVOICE_KEYSTORE_PATH`, `AGRIVOICE_KEYSTORE_PASSWORD`, `AGRIVOICE_KEY_ALIAS`, `AGRIVOICE_KEY_PASSWORD`).
3. Build & test via CLI (Windows PowerShell):
   ```powershell
   cd android
   .\gradlew.bat lintDebug testDebugUnitTest assembleDebug --no-daemon
   ```

---

## 🔐 Environment Variables

Copy [`.env.example`](.env.example) to `backend/.env` and populate secrets strictly on the server:

| Variable | Purpose | Required For |
|---|---|---|
| `SECRET_KEY` | JWT HS256 signing key (`>= 32` random chars) | Backend startup |
| `DATABASE_URL` | `mysql+pymysql://...` (or SQLite dev fallback) | Persistence |
| `CORS_ORIGINS` | Comma-separated allowed origins (avoid `*` with credentials) | Production web/API security |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` / `SARVAM_API_KEY` | Live LLM agronomy Q&A & Crop Doctor vision analysis | Live AI (otherwise rule-based/triage fallback) |
| `DATA_GOV_API_KEY` | Live Agmarknet crop prices from `data.gov.in` | Live Mandi prices (otherwise `is_demo=true`) |
| `RESEND_API_KEY`, `EMAIL_FROM` | Transactional welcome/OTP/password-reset emails | Live Resend delivery |

Never commit `.env` files, API keys, or `.jks`/`.keystore` files.

---

## 🧪 Testing & Verification

| Suite / Check | Environment Tested | Result |
|---|---|---|
| **Backend Static Analysis (`ruff`)** | `backend/app` (`E,F,W`, ignore `E501`) — [`backend_ruff.txt`](submission/test-results/backend_ruff.txt) | **PASSED** (`All checks passed!`) |
| **Backend Pytest (SQLite)** | `backend/tests/` (`python -m pytest -v`) — [`backend_pytest.txt`](submission/test-results/backend_pytest.txt) | **PASSED** (`46 passed, 1 warning in 44.16s` — includes auth, mandi adapters, 7-case voice/edge-case journey, weather, ONNX, RAG) |
| **Web TypeScript + ESLint + Vitest** | `web/` (`tsc --noEmit`, `eslint --max-warnings=0`, `vitest run`) | **PASSED** (`0` TS errors, `0` ESLint warnings, **`10/10` Vitest tests passed** across 3 files) |
| **Web Next.js Production Build** | `web/` (`npm run build`) — [`web_build.txt`](submission/test-results/web_build.txt) | **PASSED** (`14/14` static App Router pages compiled cleanly) |
| **Web Playwright E2E Suite** | Real Chromium (`360px`–`1920px`) vs live `uvicorn` + `next start` — [`web_playwright.txt`](submission/test-results/web_playwright.txt) | **PASSED** (**`8/8` E2E tests in `42.7s`**: PWA/SW, viewport overflow, Q&A reload/clear, Browser ONNX WASM + OOD rejection, Mandi/Weather/Irrigation/Knowledge/Schemes, DB Save & Offline, Vani Orb, Telugu/Hindi/English Mandi Journey + Edge Cases) |
| **Android Gradle Build, Lint & Unit Tests** | JDK `21`, `.\gradlew.bat lintDebug testDebugUnitTest assembleDebug` — [`android_gradle.txt`](submission/test-results/android_gradle.txt) | **PASSED** (`BUILD SUCCESSFUL in 56s`, `app-debug.apk` built cleanly) |
| **Prior Verified: MySQL `8.0.46`, Live ONNX Eval & Signed Release** | Real MySQL `8.0.46` restart test, `evaluate_model.py` (`329` images -> `63.53%` Top-1, `13.41 ms` CPU), `assembleRelease` | Recorded from prior verification cycle (`docs/REAL_WORLD_VERIFICATION_REPORT.md`); not re-run in this hackathon cycle |
| **Physical Device / Public Hosting / Video Upload** | Android `adb` instrumentation (`0` devices), Cloud VPS/PaaS deploy, YouTube upload | **BLOCKED / NOT EXECUTED** (no physical handset/`adb`, no cloud hosting credentials or `docker` CLI, no YouTube upload auth) |

Detailed test transcripts and audit reports live in [`submission/FINAL_VERIFICATION_REPORT.md`](submission/FINAL_VERIFICATION_REPORT.md), [`submission/test-results/`](submission/test-results/), [docs/APP_FAILURE_AUDIT.md](docs/APP_FAILURE_AUDIT.md), and [docs/REAL_WORLD_VERIFICATION_REPORT.md](docs/REAL_WORLD_VERIFICATION_REPORT.md).

---

## 🔒 Security & Privacy

- Release Android builds set `android:usesCleartextTraffic="false"` and reject non-HTTPS URLs inside `ApiClientProvider`.
- No AI, email, or market API secrets exist in Android source code or APK resources.
- `OkHttp` logging redacts `Authorization` and `Cookie` headers; `CrashMonitor` scrubs Bearer tokens, email addresses, and 10–13 digit phone numbers before storing local diagnostic breadcrumbs.
- OTP verification tokens and PIN reset tokens are HMAC/cryptographically hashed on the backend, rate-limited, and never returned or logged.
- Users can delete their account and associated records cleanly via `DELETE /api/v1/profile/me`.

---

## ⚠️ Current Limitations

1. **No physical device / emulator run executed yet:** Hardware GPS, Telugu/Hindi/English `SpeechRecognizer`, `TextToSpeech`, CameraX image capture, and Doze/`SyncWorker` transitions remain unexecuted without a physical phone or Firebase Test Lab run.
2. **Optional paid cloud integrations:** `GEMINI_API_KEY`, `OPENAI_API_KEY`, `SARVAM_API_KEY`, personal `DATA_GOV_API_KEY`, and `RESEND_API_KEY` are absent from the repo. Mandi prices & Crop Doctor vision already work without paid keys via OGD public data + local ONNX; cloud LLM vision and Resend email OTP activate when server keys are added.
3. **Not yet deployed to a public HTTPS host:** [`deploy/`](deploy/) manifests await a domain, cloud server, and TLS certificates. Release builds currently default to the placeholder `https://api.agrivoice.example.com/` until rebuilt with `-PAGRIVOICE_PROD_BASE_URL`.

---

## 🔭 Future Improvements

- Execute instrumentation tests on Firebase Test Lab across API 24–34 Samsung, Xiaomi, Vivo, and Pixel devices.
- Add genuine captured screenshots from physical Samsung devices into `docs/screenshots/`.
- Connect live `GEMINI_API_KEY` / `SARVAM_API_KEY`, `DATA_GOV_API_KEY`, and `RESEND_API_KEY` on a public HTTPS deployment.
- Expand verified localized string packs beyond English, Telugu, and Hindi across the remaining 20 Scheduled Indian Languages.

---

## 🤝 Contributing

1. Fork the repository and create a feature branch (`git checkout -b feature/my-improvement`).
2. Never commit `.env` files, keystores, or personal data.
3. Run backend (`cd backend && python -m pytest -v`) and Android checks (`cd android && .\gradlew.bat lintDebug testDebugUnitTest`) before opening a Pull Request.

---

## 👤 Author

**Bandari Vishnu**  
- GitHub: [https://github.com/Mrvishn006](https://github.com/Mrvishn006)  
- LinkedIn: [https://www.linkedin.com/in/vishnu-bandari-459349377/](https://www.linkedin.com/in/vishnu-bandari-459349377/)

---

## 📄 License

No open-source `LICENSE` file has been added to this repository yet. All rights remain reserved by the repository author until an explicit license is chosen and committed.
