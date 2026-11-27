# FINAL RELEASE CHECKLIST — AGRIVOICE AI

**Legend:** `[x]` Verified locally | `[ ]` Requires developer credentials, hosting/domain, Play Console key, or physical device

## A. Code, Tests & Build Hygiene
- [x] Backend Ruff static analysis (`All checks passed!`)
- [x] Backend `pytest` suite (`25 passed` on SQLite)
- [x] Backend `pytest` suite on real **MySQL `8.0.46`** (`25 passed`, `schema.sql` 12 tables, restart persistence verified)
- [x] Live Open-Meteo Weather & Geocoding API calls verified (`200 OK`, `/health/ready` `"weather_provider": "reachable"`)
- [x] Android `lintDebug` and `lintVitalRelease` passed
- [x] Android JVM unit tests (`18 passed, 0 failed, 0 skipped` across 7 suites)
- [x] Android instrumentation APK (`AgriVoiceAI-androidTest.apk`) compiled (`MainActivitySmokeTest`)
- [x] Signed debug APK (`dist/AgriVoiceAI.apk`), signed release APK (`dist/AgriVoiceAI-release.apk`), and signed release AAB (`dist/AgriVoiceAI-release.aab`) generated and signature-verified locally

## B. Production Backend Deployment (Developer Hosting Required)
- [ ] Provision Linux VM / cloud host + DNS domain (`api.<yourdomain>.com`) + valid TLS certificates (`deploy/certs/`)
- [ ] Populate production `backend/.env` (`SECRET_KEY`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`, strict `CORS_ORIGINS`, `APP_URL`)
- [ ] Run `cd deploy && docker compose up -d --build` (starts MySQL 8.0, automated daily `mysql-backup`, FastAPI backend, `health-monitor`, Nginx TLS)
- [ ] Confirm `curl -fsS https://api.<yourdomain>.com/health/ready` returns HTTP `200` with `"database_backend": "mysql"` and `"database": "ok"`

## C. Production API Credentials (Developer Accounts Required)
- [ ] Configure `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `SARVAM_API_KEY` and verify `/health/ready` reports `"ai_provider": "configured:..."`
- [ ] Configure `DATA_GOV_API_KEY` for live Agmarknet prices and verify `"market_provider": "live_agmarknet"`
- [ ] Configure `RESEND_API_KEY` + verified sender `EMAIL_FROM` and test real OTP email delivery

## D. Real-Device Compatibility & Final Play Release (Developer Device & Play Console Required)
- [ ] Connect physical Android phone(s) or run [`deploy/run-firebase-test-lab.ps1`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/run-firebase-test-lab.ps1) across API 24–34, testing GPS, Telugu/Hindi/English mic & TTS, CameraX photo upload, Wi-Fi/4G switching, Dark Mode, small screens, and Airplane-Mode `SyncWorker` recovery
- [ ] Generate/supply permanent Play App Signing upload keystore (outside Git)
- [ ] Rebuild signed APK & AAB targeting the live HTTPS domain:
  ```powershell
  cd android
  .\gradlew.bat assembleRelease bundleRelease `
    "-PAGRIVOICE_PROD_BASE_URL=https://api.<yourdomain>.com/" `
    "-PAGRIVOICE_KEYSTORE_PATH=<path-to-play-keystore.jks>" `
    "-PAGRIVOICE_KEYSTORE_PASSWORD=<store-pass>" `
    "-PAGRIVOICE_KEY_ALIAS=<alias>" `
    "-PAGRIVOICE_KEY_PASSWORD=<key-pass>"
  ```
- [ ] Install that final signed release APK on a physical handset pointed at `https://api.<yourdomain>.com/`, verify complete end-to-end flows with zero Logcat crashes, then upload the `.aab` to Google Play Console (Internal Testing -> Production).
