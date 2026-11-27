# AgriVoice AI – Configuration Guide

## 1. Backend Secrets & Environment Variables

All external credentials live **only on the Python FastAPI backend** via `backend/.env` (copied from `backend/.env.example`). Never place API keys inside the Android APK.

| Variable | Required? | Purpose & Fallback |
|---|---|---|
| `SECRET_KEY` | Yes (prod) | Signs JWT tokens (`HS256`). Generate a 64-char random hex string for production. |
| `DATABASE_URL` | Yes | MySQL 8.0 connection string: `mysql+pymysql://user:pass@localhost:3306/agrivoice_db?charset=utf8mb4`. Defaults to local SQLite (`sqlite:///./agrivoice_dev.db`) for zero-setup testing. |
| `AI_PROVIDER` | Optional | `auto` (default), `gemini`, `openai`, `sarvam`, or `rule_based`. `auto` picks configured API keys in order and falls back cleanly to the built-in agronomy triage engine. |
| `GEMINI_API_KEY` | Optional | Enables Gemini text Q&A and Crop Doctor multimodal image analysis. |
| `OPENAI_API_KEY` | Optional | Enables GPT text Q&A, Vision analysis, and Whisper audio transcription fallback. |
| `SARVAM_API_KEY` | Optional | Enables Sarvam AI Indian-language LLM and cloud STT fallback. |
| `DATA_GOV_API_KEY` | Optional | Register at `https://data.gov.in` for live Agmarknet mandi prices. Without this key, `/api/v1/mandi/prices` serves clearly labeled **Demonstration Reference Data** (`is_demo: true`). |
| `WEATHER_CACHE_TTL_MINUTES` | Optional | Default `30`. Live weather uses **Open-Meteo** (no API key required) and caches in `weather_records`. |

---

## 2. MySQL Database Setup

```sql
CREATE DATABASE agrivoice_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'agrivoice_user'@'localhost' IDENTIFIED BY 'replace_with_strong_password';
GRANT ALL PRIVILEGES ON agrivoice_db.* TO 'agrivoice_user'@'localhost';
FLUSH PRIVILEGES;
```
Apply the schema:
```bash
mysql -u agrivoice_user -p agrivoice_db < backend/schema.sql
```
Update `backend/.env`:
```env
DATABASE_URL="mysql+pymysql://agrivoice_user:replace_with_strong_password@localhost:3306/agrivoice_db?charset=utf8mb4"
```

---

## 3. Android Server URL Configuration

- **Android Emulator**: Default `http://10.0.2.2:8000/` connects directly to `localhost:8000` on your host PC.
- **Physical Android Phone**: Connect phone & PC to the same Wi-Fi, run FastAPI with `--host 0.0.0.0 --port 8000`, and update the URL inside the app at **Profile & Settings -> Backend Server Connection** (e.g., `http://192.168.1.25:8000/`).
