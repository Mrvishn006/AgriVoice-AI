# SECURITY AUDIT — AGRIVOICE AI

## 1. Secret Management & Key Isolation
- Audited Android codebase (`android/app/`) and `BuildConfig` fields: zero AI, email, or data portal secrets (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `SARVAM_API_KEY`, `RESEND_API_KEY`, `DATA_GOV_API_KEY`) exist in the APK.
- Backend secrets live exclusively in environment variables / `backend/.env` (excluded from Git via `.gitignore`; `backend/.env.example` holds empty placeholders).
- `deploy/docker-compose.yml` enforces non-default credential injection via `${MYSQL_PASSWORD:?MYSQL_PASSWORD must be set}` and `${MYSQL_ROOT_PASSWORD:?MYSQL_ROOT_PASSWORD must be set}`.

## 2. Authentication, OTP & Password Reset Security
- JWT HS256 bearer authentication (`backend/app/core/security.py`), password/PIN hashing with strong work factors.
- Email OTP verification, OTP login, and PIN reset store only cryptographic hashes (`hash_otp`), never plaintext OTPs.
- Rate-limiting / attempt caps enforced on OTP generation, resend cooldown, and verification attempts; OTPs are invalidated upon reissue or verification and never logged or echoed in HTTP responses.

## 3. Input Validation & Safe Diagnostics
- Coordinate inputs on `GET /api/v1/weather` validate `lat` in `[-90, 90]`, `lon` in `[-180, 180]` via FastAPI `Query` (`422`) plus `NaN` and `(0.0, 0.0)` guards in `weather_provider.py` (`400`).
- Crop Doctor (`POST /api/v1/crop-doctor/analyze`) validates uploaded image MIME/content type (`400` on non-image payloads verified in `test_crop_doctor_rejects_non_image`).
- `GET /health/ready` reports subsystem states (`ok`, `unconfigured`, `unreachable`, `fallback_rule_based`, `demo_reference_only`) without exposing `SECRET_KEY`, API tokens, DSNs, or database credentials (verified in `test_health_check`).

## 4. Transport & Production Edge Hardening
- `deploy/nginx.conf` terminates TLSv1.2/TLSv1.3, redirects HTTP -> HTTPS (`301`), sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security`, and caps request bodies at `10M`.
- `deploy/Dockerfile` runs Uvicorn as non-root `appuser`.
- Note: Android Debug builds allow cleartext HTTP to `10.0.2.2` / local dev servers (`ProfileSettingsScreen` warns when dev URLs are configured); production APK builds should point `AGRIVOICE_PROD_BASE_URL` at an HTTPS origin and disable cleartext traffic in release manifests if self-hosted HTTP is not required.
