# DEPLOYMENT VERIFICATION REPORT — AGRIVOICE AI

**Date:** 2026-11-27  
**Deployment Status:** **DEPLOYABLE MANIFESTS READY; PUBLIC DOMAIN DEPLOYMENT NOT EXECUTED LOCALLY**

---

## 1. Deployment Architecture Prepared (`deploy/`)
| File | Responsibility | Verification Status |
|---|---|---|
| [`deploy/Dockerfile`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/Dockerfile) | Python 3.12-slim image, non-root `appuser`, persistent `/app/uploads`, Uvicorn (`--workers 2`), `/health/live` healthcheck | **CONFIGURED** (`docker` not installed locally to build image) |
| [`deploy/docker-compose.yml`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/docker-compose.yml) | Orchestrates `mysql:8.0`, `mysql-backup` daily cron, `backend` (`mysql+pymysql`, `charset=utf8mb4`), `health-monitor`, and `nginx:1.27-alpine` with persistent volumes (`mysql_data`, `mysql_backups`, `upload_data`, `certbot_webroot`) | **CONFIGURED** (`docker` not installed locally) |
| [`deploy/backup-mysql.sh`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/backup-mysql.sh) | Daily `mysqldump --single-transaction --routines --triggers | gzip -9`, non-empty check, 14-day retention | **CONFIGURED** |
| [`deploy/health-monitor.sh`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/health-monitor.sh) | Polls `/health/ready` every `60s` and logs HTTP 200 vs degraded alerts | **CONFIGURED** |
| [`deploy/nginx.conf`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/nginx.conf) | HTTP->HTTPS `301` redirect, TLSv1.2/TLSv1.3, HSTS, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `10M` body ceiling | **CONFIGURED** (needs user domain + TLS certs in `deploy/certs/`) |
| [`deploy/run-firebase-test-lab.ps1`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/run-firebase-test-lab.ps1) | Launches Firebase Test Lab instrumentation tests across API 26, 30, 34 | **CONFIGURED** (requires `gcloud` CLI & GCP project) |

---

## 2. Local Backend Verification Evidence
1. **Ruff Static Analysis (`backend/app`)**: `All checks passed!`
2. **Pytest on SQLite**: `25 passed, 1 warning in 14.99s` (`backend/tests/`)
3. **Pytest on Real MySQL `8.0.46` (`mysqld.exe Ver 8.0.46`, port `3307`)**:
   - `backend/schema.sql` executed cleanly creating **12 tables**.
   - Full `pytest -v` executed directly on MySQL `8.0.46`: **`25 passed in 59.40s`**.
   - Multi-process Uvicorn restart persistence test verified `register`, `profile update`, Telugu `assistant/ask`, process stop -> process start, persisted state verification, `delete` -> `401`, and `0` rows remaining in MySQL.
4. **Live Endpoints Verified on `127.0.0.1` HTTP (`uvicorn`)**:
   - `GET /health/live` -> `200`, `GET /health/ready` -> `200` (`weather_provider="reachable"`), `GET /api/v1/weather` (Warangal, Ludhiana live Open-Meteo), `GET /api/v1/weather/geocode`, `POST /api/v1/crop-doctor/analyze`, `POST /api/v1/assistant/ask` (`en`, `te`, `hi`), `GET /api/v1/mandi/prices` (`is_demo=True`), `POST /api/v1/irrigation/advise`, `GET /api/v1/knowledge`, `GET /api/v1/schemes`, `GET /api/v1/email/status`, `DELETE /api/v1/profile/me`.
5. **Public HTTPS Domain Verification**: **NOT EXECUTED** (`https://api.agrivoice.example.com/` is an unprovisioned placeholder; no public VPS/domain/TLS cert exists on this workstation).
