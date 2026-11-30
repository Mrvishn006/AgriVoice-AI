# AgriVoice AI — Live Website Deployment & Demo Access Status

**Status:** `BLOCKED` (Public cloud hosting unavailable locally; **Local Production Web PWA + FastAPI Stack VERIFIED**)

---

## 1. Live Public URL Status

- **Public Hosted URL:** *Not deployed yet — `BLOCKED` by missing external cloud credentials, hosting CLI (`vercel`, `railway`, `fly`, `wrangler`), Docker daemon (`docker` CLI absent), and custom TLS domain.*
- **Integrity Note:** Zero placeholder or fabricated URLs are listed here.

---

## 2. Verified Local Production Run (Used for Playwright E2E & Screenshots)

The compiled Next.js production server (`npm run start`) + FastAPI backend (`uvicorn`) passed all `8/8` Playwright Chromium tests locally across mobile (`360px`) through desktop (`1920px`):

- **Web PWA Local Production URL:** `http://127.0.0.1:3000`
- **Backend FastAPI Local URL:** `http://127.0.0.1:8000` (Health checks: `/health/live`, `/health/ready`)
- **Same-Origin Rewrites:** Configured in `web/next.config.ts` so `/api/*` and `/health/*` proxy cleanly from `:3000` to FastAPI when hosted behind a single reverse proxy or tunnel.

---

## 3. Existing Production Deployment Artifacts Audited

| File | Purpose | Status |
|---|---|---|
| `deploy/docker-compose.yml` | Orchestrates `mysql:8.0`, daily `mysql-backup`, FastAPI `backend`, `health-monitor`, `nginx`, and `web` (`profiles: ["web", "full"]`) | Audited & ready |
| `deploy/Dockerfile` | Containerizes FastAPI backend (`uvicorn`, `onnxruntime`, `schema.sql`) | Present |
| `deploy/Dockerfile.web` | Multi-stage Next.js `15.5` Web PWA production container (`NEXT_PUBLIC_API_BASE_URL` build arg) | Present |
| `deploy/nginx.conf` | TLS 1.2/1.3 reverse proxy (`HSTS`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `client_max_body_size 10M`) | Audited & ready |
| `deploy/.env.production.example` | Production secrets template (domain, MySQL, JWT `SECRET_KEY`, optional Gemini/OpenAI/Sarvam/HF/Resend/data.gov keys) | Audited (no real secrets stored) |

---

## 4. CORS, Persistence & Secret Verification

- **Secret Protection:** `.gitignore` excludes `.env`, `backend/.env`, `deploy/.env`, `deploy/.env.*`, `*.db`, `*.keystore`, `*.jks`, `*.pem`, and `*.key`. `backend/.env` keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `SARVAM_API_KEY`, `RESEND_API_KEY`, `OPENWEATHER_API_KEY`, `DATA_GOV_API_KEY`) are empty in local workspace and remain server-side only.
- **CORS:** Configured via `CORS_ORIGINS` env variable (`deploy/.env.production.example` sets explicit `https://your-real-domain.com,https://api.your-real-domain.com` instead of wildcard `*`).
- **Database Persistence:** MySQL `8.0` DDL (`backend/schema.sql`) + Docker named volume (`mysql_data`) + daily automated `mysql-backup` with 14-day retention; SQLite fallback verified locally with pooled sessions (`pool_size=20, max_overflow=40`).

---

## 5. Exact Manual Steps to Publish Live URL

1. Provision an Ubuntu VPS (or Docker-enabled PaaS) with a DNS record pointing to your server.
2. Copy `deploy/.env.production.example` -> `deploy/.env` and `backend/.env.example` -> `backend/.env`, generating a real `SECRET_KEY` (`openssl rand -hex 32`) and MySQL passwords.
3. Update `server_name` in `deploy/nginx.conf` and mount Let's Encrypt TLS certs at `deploy/certs/`.
4. Launch the full stack:
   ```bash
   cd deploy
   docker compose --profile web up -d --build
   ```
5. Verify HTTPS health and voice assistant end-to-end:
   - `curl -fsS https://api.your-real-domain.com/health/ready`
   - Open Web PWA over HTTPS (required by browsers for Web Speech API `SpeechRecognition` outside `localhost`), select **తెలుగు**, and ask `"వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"`.
