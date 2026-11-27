# BACKEND RELIABILITY REPORT — AGRIVOICE AI

**Date:** 2026-11-27  
**Backend Entrypoint:** [`backend/app/main.py`](file:///c:/Users/vishn/Desktop/Hackthon/backend/app/main.py) (`APP_VERSION = "1.0.0"`)

---

## 1. Reliability & Scalability Controls Implemented
1. **MySQL 8.0 Connection Pooling ([`database.py`](file:///c:/Users/vishn/Desktop/Hackthon/backend/app/db/database.py))**:
   - Configured SQLAlchemy engine for MySQL with `pool_size=10`, `max_overflow=20`, `pool_recycle=1800` (prevents stale connection drops), `pool_pre_ping=True`, and proper SQLite fallback handling (`check_same_thread=False`).
2. **External Weather Circuit Breaker ([`weather_provider.py`](file:///c:/Users/vishn/Desktop/Hackthon/backend/app/providers/weather_provider.py))**:
   - `_WeatherCircuitBreaker(failure_threshold=3, cooldown_seconds=45.0)` opens automatically after 3 consecutive Open-Meteo failures, serving stale DB cache (`is_live=False`) or failing fast (`503`) without queuing timeouts, then transitions half-open after cooldown.
3. **Sliding-Window API Rate Limiting & CORS ([`main.py`](file:///c:/Users/vishn/Desktop/Hackthon/backend/app/main.py), [`config.py`](file:///c:/Users/vishn/Desktop/Hackthon/backend/app/core/config.py))**:
   - `sliding_window_rate_limit` middleware tracks per-IP 60s request windows on `/api/v1/*` (`RATE_LIMIT_PER_MINUTE`, default `180/min`), returning HTTP `429` with `Retry-After` header.
   - Env-configurable `CORS_ORIGINS` disables wildcard `*` with `allow_credentials=True`.
4. **Health & Readiness Endpoints ([`main.py`](file:///c:/Users/vishn/Desktop/Hackthon/backend/app/main.py))**:
   - `GET /health/live` (process liveness) and `GET /health/ready` (DB `SELECT 1`, upload dir write probe, AI status, 6.0s Open-Meteo probe, Mandi & Resend config status; zero secret leakage).
5. **Database Migrations & Transactions ([`migrations.py`](file:///c:/Users/vishn/Desktop/Hackthon/backend/app/db/migrations.py))**:
   - Idempotent column & index migrations verified across SQLite and MySQL `8.0.46`.

---

## 2. Backend Reliability & Integration Test Matrix

| # | Test Area | Verification Scope & Command | Status | Observed Evidence / Logs | Remaining Gap / Requirement |
|---|---|---|---|---|---|
| 1 | **Static Lint (`ruff`)** | `python -m ruff check backend/app --select E,F,W --ignore E501` | **PASSED** | `All checks passed!` (exit code `0`) | None |
| 2 | **Full Regression Suite (SQLite)** | `python -m pytest -v` (`25` tests: auth, OTP email mocks, crop doctor, weather, circuit breaker, rate limiter, voice, irrigation, knowledge, schemes) | **PASSED** | **`25 passed, 1 Starlette deprecation warning in 14.99s`** | None |
| 3 | **Full Regression Suite (Real MySQL `8.0.46`)** | `python "...\scratch\mysql_e2e.py"` (`mysqld.exe Ver 8.0.46`, `schema.sql` 12 tables + `pytest -v` against `mysql+pymysql://root@127.0.0.1:3307/agrivoice_db`) | **PASSED** | `schema.sql created 12 tables`; **`25 passed in 59.40s`** | Production MySQL host requires non-root user + backup cron schedule |
| 4 | **Backend Restart Persistence on MySQL `8.0.46`** | Uvicorn Process 1 register/update/ask Telugu -> `terminate()` -> Process 2 login/fetch/delete -> `SELECT COUNT(*)` | **PASSED** | `PERSISTED_AFTER_RESTART: name=Venkatesh Rao, district=Warangal, crops=['Cotton', 'Chilli'], history_msgs=2`; `MYSQL_POST_DELETE_COUNT: 0` | None |
| 5 | **Weather Outage Circuit Breaker & Error Handling** | Simulated HTTP 429, HTTP 500, `ReadTimeout`, malformed JSON, 3 consecutive `ConnectTimeout` -> circuit opens | **PASSED** | `test_weather_circuit_breaker_trips_after_three_failures`: 5 requests produced only `calls["count"] == 3` upstream HTTP calls (`4th`/`5th` short-circuited `503`) | None |
| 6 | **Concurrency & Rate Limiting (`429` + `Retry-After`)** | 12 concurrent `/health/live` calls (`ThreadPoolExecutor(max_workers=6)`) + rate-limit threshold `3/min` | **PASSED** | All 12 concurrent health probes returned `200`; 4th API request returned `429` with `Retry-After >= 1` | Sustained high-QPS load testing (e.g. Locust/k6) against MySQL pool in staging not executed |
| 7 | **Live Open-Meteo Weather & Geocoding** | Live `uvicorn` HTTP calls for `Warangal`, `Ludhiana`, `Khammam` & `/health/ready` | **PASSED** | `Warangal` `28.3°C`, `Ludhiana` `21.8°C`, `/health/ready` `weather_provider="reachable"` | None |
| 8 | **Live Cloud AI Providers (Gemini / OpenAI / Sarvam)** | Checked `backend/.env` keys & `/api/v1/assistant/ask`, `/crop-doctor/analyze` | **BLOCKED** *(Fallback **PASSED**)* | Keys `EMPTY`; `rule_based_agronomy` / `safe_triage_no_vision_key` active (`is_live_ai=False`) | Supply `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `SARVAM_API_KEY` |
| 9 | **Live Mandi Prices (`data.gov.in`) & Resend Email** | Checked `backend/.env` keys & `/api/v1/mandi/prices`, `/api/v1/email/status` | **BLOCKED** *(Demo & Mock Tests **PASSED**)* | `DATA_GOV_API_KEY = EMPTY` (`is_demo=True`), `RESEND_API_KEY = EMPTY` (`provider_configured=False`) | Supply `DATA_GOV_API_KEY`, `RESEND_API_KEY`, verified sender domain `EMAIL_FROM` |
| 10 | **Public HTTPS Hosting, TLS & Docker Runtime** | [`deploy/Dockerfile`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/Dockerfile), [`deploy/docker-compose.yml`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/docker-compose.yml), [`deploy/nginx.conf`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/nginx.conf) | **NOT EXECUTED / BLOCKED** | `docker`, `cloudflared`, `ngrok` not installed; no public domain or TLS certs provisioned locally | Deploy `deploy/` to cloud VM/PaaS with DNS + TLS certificates and verify `https://<domain>/health/ready` |
