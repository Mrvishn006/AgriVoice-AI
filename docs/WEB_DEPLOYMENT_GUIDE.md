# AgriVoice AI — Web PWA Deployment Guide

The **AgriVoice AI Web App** (`web/`) is a mobile-first, installable Next.js (`15.x`) + TypeScript + Tailwind CSS Progressive Web App backed by the existing FastAPI backend (`backend/`) and MySQL `8.0` (or SQLite for local dev).

---

## 1. Local Development Setup

### Start the FastAPI Backend
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Start the Next.js Web PWA
```powershell
cd web
copy .env.example .env.local
# Default in web/.env.example: NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
npm install
npm run dev
```

Open `http://127.0.0.1:3000` (using `localhost` / `127.0.0.1` allows Service Worker registration, IndexedDB, Camera/Mic permissions, and in-browser ONNX WASM loading cleanly).

---

## 2. Production Build Verification

```bash
cd web
npm run typecheck
npm run lint
npm run test
npm run build
```

> **Note:** `npm install` and `npm run build` automatically run `web/scripts/copy-ort-wasm.mjs`, which copies ONNX Runtime Web `.wasm`/`.mjs` binaries into `web/public/ort/` and the 35-class `MobileNetV3-Small` ONNX files (`crop_doctor_model.onnx`, `crop_doctor_labels.json`, `disease_knowledge_registry.json`) from `backend/ml/` into `web/public/ml/`. Zero external CDN access is needed for browser ONNX Crop Doctor inference.

---

## 3. Containerized Deployment (Docker Compose)

The repository includes `deploy/Dockerfile.web` and an optional `web` service profile inside `deploy/docker-compose.yml`:

```bash
cd deploy
# Configure backend/.env with production SECRET_KEY, MYSQL_*, and strict CORS_ORIGINS
# Example CORS_ORIGINS for browser access:
#   CORS_ORIGINS="https://app.yourdomain.com"
NEXT_PUBLIC_API_BASE_URL="https://api.yourdomain.com" docker compose --profile web up -d --build
```

---

## 4. Recommended Split Production Hosting (Vercel + Cloud FastAPI)

1. **Deploy FastAPI + MySQL (`backend/` + `deploy/Dockerfile`)** to Cloud Run, Railway, Render, EC2/VPS + Nginx TLS (`deploy/nginx.conf`), with:
   - `APP_ENV=production`
   - Strong random `SECRET_KEY` (`>= 32` chars)
   - `CORS_ORIGINS=https://your-web-domain.com` (never `*` in production)
   - Optional API keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `SARVAM_API_KEY`, `DATA_GOV_API_KEY`, `RESEND_API_KEY`) strictly on the backend environment — never in `NEXT_PUBLIC_*`.
2. **Deploy Next.js PWA (`web/`)** to Vercel or Node container:
   - Root Directory: `web` (ensure `web/public/ml/` contains the synced `.onnx`/`.json` assets, or run a prebuild copy if deploying outside monorepo context)
   - Environment Variable: `NEXT_PUBLIC_API_BASE_URL=https://api.your-domain.com`
3. **HTTPS Requirement:**
   - **Mandatory in production:** Service Workers (`/sw.js`), PWA Home Screen installation, `navigator.geolocation` (GPS), `getUserMedia` (Camera), and `SpeechRecognition` require HTTPS origins in mobile Chrome and iOS Safari.
