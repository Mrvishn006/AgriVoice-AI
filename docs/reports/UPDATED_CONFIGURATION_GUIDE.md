# AgriVoice AI – Updated Configuration Guide (`UPDATED_CONFIGURATION_GUIDE.md`)

## 1. Backend Environment Variables (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` and configure secrets **strictly on the backend server** (never inside the Android app):

| Variable | Required? | Default / Example | Notes |
|---|---|---|---|
| `SECRET_KEY` | **Yes (Prod)** | 64-char random hex | Signs HS256 JWT tokens (`/auth/register`, `/auth/login`, `/auth/refresh`). |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Optional | `10080` (7 days) | Token lifetime; Android refreshes tokens on startup via `/api/v1/auth/refresh`. |
| `DATABASE_URL` | **Yes** | `mysql+pymysql://user:pass@localhost:3306/agrivoice_db?charset=utf8mb4` | Uses MySQL 8.0 in production; defaults to `sqlite:///./agrivoice_dev.db` for local dev/testing. |
| `AI_PROVIDER` | Optional | `auto` | `auto`, `gemini`, `openai`, `sarvam`, or `rule_based`. When no key is set, falls back transparently to multi-turn `rule_based_agronomy` (`is_live_ai: false`). |
| `GEMINI_API_KEY` | Optional | `""` | Enables Gemini text assistant and Crop Doctor multimodal image analysis. |
| `OPENAI_API_KEY` | Optional | `""` | Enables OpenAI GPT Q&A, Vision image analysis, and Whisper STT fallback. |
| `SARVAM_API_KEY` | Optional | `""` | Enables Sarvam AI Indian-language LLM and cloud STT fallback. |
| `SPEECH_PROVIDER` | Optional | `auto` | `auto`, `sarvam`, `openai`, `none` for `POST /api/v1/voice/transcribe`. |
| `DATA_GOV_API_KEY` | Optional | `""` | Register at `https://data.gov.in` for live Agmarknet mandi prices. Without it, `/api/v1/mandi/prices` serves clearly labeled `is_demo: true` reference data. |
| `WEATHER_CACHE_TTL_MINUTES` | Optional | `30` | Live weather uses **Open-Meteo** (no API key required) with DB caching. |
| `MAX_IMAGE_SIZE_MB` | Optional | `10` | Upload limit for Crop Doctor images. |

---

## 2. Backend Startup (Windows / Linux / macOS)

```bash
cd backend
cp .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- Verify health: `GET http://localhost:8000/health`
- Interactive Swagger docs: `http://localhost:8000/docs`

---

## 3. MySQL 8.0 Setup

```sql
CREATE DATABASE agrivoice_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'agrivoice_user'@'localhost' IDENTIFIED BY 'replace_with_strong_password';
GRANT ALL PRIVILEGES ON agrivoice_db.* TO 'agrivoice_user'@'localhost';
FLUSH PRIVILEGES;
```
Apply schema:
```bash
mysql -u agrivoice_user -p agrivoice_db < backend/schema.sql
```
Set `DATABASE_URL` in `backend/.env`:
```env
DATABASE_URL="mysql+pymysql://agrivoice_user:replace_with_strong_password@localhost:3306/agrivoice_db?charset=utf8mb4"
```

---

## 4. Android Build & Device Connection

- **JDK**: JDK 17 or JDK 21 (verified with `jbr-21.0.11`).
- **Build Debug APK**:
  ```powershell
  cd android
  $env:JAVA_HOME = "C:\Users\vishn\.jdks\jbr-21.0.11"
  .\gradlew.bat assembleDebug
  ```
- **Install on Device / Emulator**:
  ```bash
  adb install -r android/app/build/outputs/apk/debug/app-debug.apk
  ```
- **Server URL**:
  - Android Emulator: `http://10.0.2.2:8000/` (default)
  - Physical Phone on same Wi-Fi: Update in **Profile & Settings -> Backend Server Connection** to `http://<PC_LAN_IP>:8000/`.
- **Device TTS Voice Packs**:
  - Ensure Google Speech Recognition & Synthesis is installed and Telugu (`te-IN`) / Hindi (`hi-IN`) voice data is downloaded under Android **Settings -> Accessibility / System -> Text-to-Speech output**.
