# REAL-DEVICE ACCEPTANCE & PRODUCTION READINESS REPORT — AGRIVOICE AI

**Date:** 2026-11-27  
**Target Workstation Audited:** Windows host (`c:\Users\vishn\Desktop\Hackthon`)  
**Device Model & Android Version:** **NOT AVAILABLE** — `C:\Users\vishn\AppData\Local\Android\Sdk\platform-tools\adb.exe devices -l` returned 0 attached devices; `%LOCALAPPDATA%\Android\Sdk\system-images` is empty (0 AVDs).

---

## Executive Readiness Verdict: **PARTIALLY VERIFIED — REQUIRES EXTERNAL KEYS, HTTPS HOST & PHYSICAL HANDSET BEFORE PUBLIC LAUNCH**

During this completion pass, **Phase 3 (Real MySQL 8.0.46 Verification)** and **Phase 4 Release Build Hardening (`CORS_ORIGINS`, HTTPS-only release manifest, signed release APK)** were executed end-to-end with verified tool outputs alongside Ruff, SQLite `pytest`, live Open-Meteo calls, and Android Lint/unit tests. Physical Android device testing (Phase 1), paid third-party credentials (Phase 2), and public HTTPS domain deployment (Phase 4) remain cleanly separated below as items requiring your phone, API accounts, and hosting environment.

---

## 1. Deliverable APK Artifacts (Verified via `apksigner.bat`)

| Artifact | Path | Size (Bytes) | Built / Updated | Signing Status | SHA-256 Digest |
|---|---|---|---|---|---|
| **Debug APK (QA / ADB / Local Dev)** | [`dist/AgriVoiceAI-debug.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-debug.apk) | `22,314,246` | `2026-11-27` | Signed debug APK (`DEFAULT_BASE_URL="http://10.0.2.2:8000/"`, `usesCleartextTraffic=true`) | `B72136FFBD1EC9247CE0D75FF02C003D173B002957AB6155B4A825F70EC12C9E` |
| **AndroidTest Instrumentation APK** | [`dist/AgriVoiceAI-debug-androidTest.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-debug-androidTest.apk) | `988,535` | `2026-11-27` | Signed debug instrumentation APK | `2847546AB7991941AB04FAA060FF4114C6072FBC93032B8B42C74492375848A1` |
| **Signed Release APK** | [`dist/AgriVoiceAI-release.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-release.apk) | `14,843,751` | `2026-11-27` | Signed (`CN=AgriVoice AI Release`, V2 signer `9f36b80b...`); release build enforces `AGRIVOICE_PROD_BASE_URL` (built here with explicit `-PAGRIVOICE_ALLOW_PLACEHOLDER_RELEASE=true` for local signing verification only; `IS_PLACEHOLDER_BACKEND=true`) | `1E75CD041BE162C6D1A76CAEDAC5EEAF84DBF75673A6F0E7F005CD863CDE9CEB` |
| **Signed Release AAB** | [`dist/AgriVoiceAI-release.aab`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-release.aab) | `14,204,676` | `2026-11-27` | Verified via `jarsigner -verify` (local RSA-2048 release keystore) | `6399F1494342D0B1CFED79CC7039358195D6E08034DBF870762251DD4FBEF8FF` |

> **Important Note on Release APK**: Signed locally with a newly generated RSA-2048 JKS keystore (`agrivoice-release.jks` kept outside Git) and built with the fallback HTTPS placeholder `https://api.agrivoice.example.com/`. Rebuild with `-PAGRIVOICE_PROD_BASE_URL="https://<your-deployed-domain>/"` and your Google Play upload keystore before distributing to farmers.

---

## 2. Exact Commands Executed & Observed Results

1. **Device / SDK / Infrastructure Discovery**
   - Command: `& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" devices -l`
     - Result: `List of devices attached` (0 devices). `system-images` folder empty (0 AVDs).
   - Command: `& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe" --version`
     - Result: `mysqld.exe Ver 8.0.46 for Win64 on x86_64 (MySQL Community Server - GPL)`. (`pymysql 2.2.8` and `cryptography 46.0.6` installed.)

2. **Phase 3 — Real MySQL 8.0.46 End-to-End & Restart Persistence Verification (`mysql_e2e.py`)**
   - Command: `python "...\scratch\mysql_e2e.py"` (initialized isolated MySQL 8.0.46 datadir on `127.0.0.1:3307`, executed `backend/schema.sql`, ran full `pytest -v` against `mysql+pymysql://root@127.0.0.1:3307/agrivoice_db?charset=utf8mb4`, ran Uvicorn Process 1 -> terminated -> Uvicorn Process 2 persistence verification -> direct MySQL `SELECT COUNT(*)` verification)
   - Observed Results:
     - `schema.sql` created all **12 tables**: `['conversation_history', 'crop_analysis_records', 'crops', 'email_notification_logs', 'email_verification_tokens', 'market_price_records', 'password_reset_tokens', 'user_alerts', 'user_notification_preferences', 'user_preferences', 'users', 'weather_records']`.
     - Full `pytest -v` on **MySQL 8.0.46**: **`29 passed, 1 warning in 52.39s`**.
     - Live `uvicorn` Process 1 on MySQL: `GET /health/ready` -> **`200`**, `"database_backend": "mysql"`, `"checks": {"database": "ok", "storage": "ok", "ai_provider": "fallback_rule_based", "weather_provider": "reachable", "market_provider": "demo_reference_only", "email_provider": "unconfigured"}`.
     - Registered farmer (`9988776655`), updated profile (`district="Warangal"`, `primary_crops=["Cotton", "Chilli"]`), sent Telugu voice query, **terminated Process 1**, started **Process 2** against the same MySQL 8.0.46 DB, logged in, and confirmed **`PERSISTED_AFTER_RESTART: name=Venkatesh Rao, district=Warangal, crops=['Cotton', 'Chilli'], history_msgs=2`**.
     - Deleted account -> old token rejected (`401`) and direct SQL check returned **`MYSQL_POST_DELETE_COUNT: 0`**.

3. **Backend Static Analysis & SQLite Regression**
   - Command: `python -m ruff check backend/app --select E,F,W --ignore E501` -> **`All checks passed!`**
   - Command: `Set-Location backend; python -m pytest -v` (SQLite) -> **`29 passed, 1 warning in 15.32s`**.

4. **Live Backend & Open-Meteo API Acceptance Suite (`127.0.0.1:8013`)**
   - `GET /health/live` -> `200`, `version="1.0.0"`
   - `GET /health/ready` -> `200`, `"weather_provider": "reachable"` (after raising readiness timeout in [`backend/app/main.py`](file:///c:/Users/vishn/Desktop/Hackthon/backend/app/main.py) from `3.0s` to `6.0s`)
   - `GET /api/v1/weather` (live Open-Meteo): `Warangal` (`28.3°C, feels 29.7, wind_dir=N, 12 hourly`), `Ludhiana` (`21.8°C, feels 22.5, wind_dir=SE, 12 hourly`)
   - `GET /api/v1/weather/geocode?query=Khammam` -> `200` (live Open-Meteo Geocoding result)
   - `POST /api/v1/assistant/ask` (`en`, `te`, `hi`) -> `200`, locales `en-IN`, `te-IN`, `hi-IN` (`rule_based_agronomy`, `is_live_ai=False`)
   - `POST /api/v1/crop-doctor/analyze` -> `200` (`safe_triage_no_vision_key`, `is_live_ai=False`)
   - `GET /api/v1/mandi/prices?commodity=Cotton` -> `is_demo=True, is_live=False, items=3`
   - `POST /api/v1/irrigation/advise` -> `200`; `GET /api/v1/knowledge?lang=te` -> `7` articles; `GET /api/v1/schemes` -> `6` schemes; `GET /api/v1/profile/languages` -> `23` languages

5. **Android Lint, JVM Unit Tests, Release URL Guard, Signed Release Build & Signature Verification**
   - Command: `.\gradlew.bat assembleRelease --no-daemon` (without `AGRIVOICE_PROD_BASE_URL`) -> **`FAILURE` (`Release build blocked: AGRIVOICE_PROD_BASE_URL is missing, non-HTTPS, or still a placeholder`)** — verified zero silent placeholder fallback.
   - Command: `.\gradlew.bat lintDebug testDebugUnitTest assembleDebug assembleDebugAndroidTest assembleRelease bundleRelease -PAGRIVOICE_ALLOW_PLACEHOLDER_RELEASE=true --no-daemon`
     - Result: **`BUILD SUCCESSFUL in 2m 32s`** (including `:app:lintDebug` [**0 errors, 67 warnings**], `:app:lintVitalRelease`, `:app:testDebugUnitTest` [**22 passed, 0 failed, 0 skipped**], `:app:assembleDebug`, `:app:assembleDebugAndroidTest`, `:app:assembleRelease`, `:app:bundleRelease`).
   - Command: `C:\Users\vishn\AppData\Local\Android\Sdk\build-tools\37.0.0\apksigner.bat verify --verbose --print-certs dist/AgriVoiceAI-release.apk` & `jarsigner -verify dist/AgriVoiceAI-release.aab`
     - Result: Valid V2 APK signature and verified AAB JAR signature (`CN=AgriVoice AI Release`).

---

## 3. Screens & Features Coverage Summary

- **Screens Inspected & Compiled (18 Compose screens in `ui/screens/` wired via `AgriNavGraph.kt`)**:
  `SplashScreen`, `OnboardingScreen`, `LanguageSelectionScreen`, `PermissionScreen`, `HomeDashboardScreen`, `VoiceAssistantScreen`, `CropDoctorScreen`, `WeatherDashboardScreen`, `MandiPricesScreen`, `IrrigationAdvisorScreen`, `FarmingKnowledgeScreen`, `GovernmentSchemesScreen`, `ProfileSettingsScreen`, `EmailVerificationScreen`, `EmailOtpLoginScreen`, `PasswordResetScreen`, `NotificationPreferencesScreen`, `DiagnosticsScreen`.
- **Android Unit Test Suites (`22 passed, 0 failed, 0 skipped`)**:
  `ComprehensiveFeatureTests` (4), `CropDoctorViewModelTest` (2), `DiagnosticsViewModelTest` (1), `EmailViewModelTest` (2), `LanguageRegistryTest` (2), `ModuleViewModelsTest` (3), `NetworkRetryAndCrashMonitorTest` (4), `VoiceAssistantViewModelTest` (4).

---

## 4. API & Integration Status (Strict Truth)

| Integration | Config in `backend/.env` | Runtime Status Verified |
|---|---|---|
| **Open-Meteo Forecast & Geocoding** | Keyless public API | **LIVE CONNECTED** (`200 OK` on real requests; `/health/ready` shows `"weather_provider": "reachable"`) |
| **MySQL 8.0 (`8.0.46`)** | Tested via isolated local `mysqld.exe` on port `3307`; `.env` still set to SQLite for local zero-config default | **VERIFIED LIVE AGAINST MYSQL 8.0.46** (update `.env` `DATABASE_URL` when pointing at your persistent MySQL host) |
| **Gemini / OpenAI / Sarvam AI** | `GEMINI_API_KEY = EMPTY`, `OPENAI_API_KEY = EMPTY`, `SARVAM_API_KEY = EMPTY` | **UNCONFIGURED** (honest `rule_based_agronomy` / `safe_triage_no_vision_key` fallback active, `is_live_ai = false`) |
| **Agmarknet (`data.gov.in`) Mandi Feed** | `DATA_GOV_API_KEY = EMPTY` | **UNCONFIGURED** (serves flagged demo rows `is_demo = true`, `is_live = false`) |
| **Resend Transactional Email** | `RESEND_API_KEY = EMPTY` | **UNCONFIGURED** (Resend OTP flows verified via mocked unit tests; live email delivery unexecuted without API key & verified sender domain) |
| **Public HTTPS Backend / CORS** | `CORS_ORIGINS` env-configurable (`main.py` / `config.py`); Nginx TLS & Docker Compose in `deploy/` | **CONFIGURED IN REPO, NOT DEPLOYED PUBLICLY** (no external cloud host or TLS certificate domain provisioned from this workstation) |

---

## 5. Phase 1 Real-Device Checklist & Remaining Defects / Action Items

| # | Blocker / Unverified Area | Owner Required | Next Step to Close |
|---|---|---|---|
| 1 | **Phase 1 Real-Device Testing** (install APK, tap all 18 screens, hardware GPS fix vs Weather API, Telugu/Hindi/English `SpeechRecognizer` & `MediaRecorder`, `TextToSpeech` speaker audio, CameraX Crop Doctor capture/upload, Airplane-Mode `SyncWorker` recovery) | **User physical Android phone / AVD** | Plug in phone (`adb devices -l`), start backend on LAN or `adb reverse tcp:8000 tcp:8000`, install `dist\AgriVoiceAI.apk`, collect Logcat during walkthrough. |
| 2 | **Phase 2 External Credentials** (`GEMINI_API_KEY` or `OPENAI_API_KEY` or `SARVAM_API_KEY`, `DATA_GOV_API_KEY`, `RESEND_API_KEY` + verified sender `EMAIL_FROM`) | **User API accounts** | Add keys to `backend/.env` and verify `/health/ready` reports `configured:*`, `live_agmarknet`, and `configured`. |
| 3 | **Phase 4 Public HTTPS Deployment & Final Release APK URL** | **User VPS / Cloud host + DNS + TLS** | Deploy [`deploy/docker-compose.yml`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/docker-compose.yml) behind [`deploy/nginx.conf`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/nginx.conf), set strict `CORS_ORIGINS`, verify `https://<domain>/health/ready`, then rebuild `assembleRelease` with `-PAGRIVOICE_PROD_BASE_URL="https://<domain>/"` and your Play signing keystore. |
| 4 | **Pre-upgrade SQLite Weather Cache Note** | **Automatic after 30-min TTL** | Clear `weather_records` in local `agrivoice_dev.db` (or wait 30 min) if querying pre-cached coordinates (`Guntur`) so new `hourly_forecast` and `apparent_temperature_c` columns populate immediately. |
