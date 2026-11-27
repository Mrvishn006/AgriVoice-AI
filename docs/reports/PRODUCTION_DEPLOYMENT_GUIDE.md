# PRODUCTION DEPLOYMENT GUIDE — AGRIVOICE AI

## 1. Repository Deployment Artifacts
- [`deploy/Dockerfile`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/Dockerfile): Python 3.12-slim multi-worker Uvicorn container (`--workers 2`), non-root `appuser`, persistent `/app/uploads`, and `/health/live` Docker healthcheck.
- [`deploy/docker-compose.yml`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/docker-compose.yml): Orchestrates MySQL 8.0 (initialized with `backend/schema.sql`), FastAPI backend, and Nginx TLS reverse proxy.
- [`deploy/nginx.conf`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/nginx.conf): HTTP -> HTTPS redirect, TLSv1.2/1.3, security headers, 10 MB crop-photo upload ceiling, and `proxy_read_timeout 45s`.

## 2. Environment Preparation (`backend/.env`)
Configure the following required variables before starting containers (see `backend/.env.example`):
- `SECRET_KEY`: High-entropy random JWT signing secret (>= 32 chars).
- `ENVIRONMENT=production`
- `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`
- Optional external service keys (leave unset for documented fallback behavior):
  - `RESEND_API_KEY`, `EMAIL_FROM`, `APP_URL`
  - `AI_PROVIDER` (`gemini` / `openai` / `sarvam`) + corresponding API key
  - `DATA_GOV_API_KEY` (for live Agmarknet mandi feed; otherwise demo flag remains `is_demo=true`)

## 3. Bringing Up the Stack
From `deploy/`:
1. Place TLS certificates (`fullchain.pem`, `privkey.pem`) in `deploy/certs/` and update `server_name` in `deploy/nginx.conf`.
2. Start services:
   ```bash
   docker compose up -d --build
   ```
3. Verify readiness:
   ```bash
   curl -fsS https://your-domain.example.com/health/live
   curl -i https://your-domain.example.com/health/ready
   ```

## 4. Building Release Android APK
Build the Android app pointing `AGRIVOICE_PROD_BASE_URL` at your HTTPS deployment URL:
```bash
cd android
./gradlew assembleRelease bundleRelease -PAGRIVOICE_PROD_BASE_URL="https://api.your-real-domain.com/"
```
Release builds **fail intentionally** if `AGRIVOICE_PROD_BASE_URL` is omitted, uses plain HTTP, or points at a placeholder domain (`example.com`, `localhost`, `127.0.0.1`, `10.0.2.2`). Pass `-PAGRIVOICE_ALLOW_PLACEHOLDER_RELEASE=true` **only** when performing local release-signing verification without a live public server.

## 5. Verification Status Note
- `deploy/Dockerfile`, `deploy/docker-compose.yml`, [`deploy/.env.production.example`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/.env.production.example), and `deploy/nginx.conf` prepare the containerized MySQL + FastAPI + Nginx TLS stack.
- Real MySQL 8.0.46 persistence and API acceptance were verified locally against `mysqld.exe 8.0.46`, while public cloud VM hosting, DNS records, and Let's Encrypt TLS issuance still require your target server environment.
