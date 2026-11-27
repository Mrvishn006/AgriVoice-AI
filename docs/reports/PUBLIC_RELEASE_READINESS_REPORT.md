# PUBLIC RELEASE READINESS REPORT — AGRIVOICE AI

**Date:** 2026-11-27  
**Application ID:** `com.agrivoice.ai`  
**Version:** `1.0.0` (`versionCode = 1`)  

---

## FINAL PUBLIC RELEASE STATUS: **NOT PUBLICLY READY (CODE & LOCAL BUILD VERIFIED; EXTERNAL HOST, CREDENTIALS & DEVICE RUN REQUIRED)**

In accordance with the release closure rules, AgriVoice AI **cannot be declared publicly ready** because the signed release APK/AAB currently targets the placeholder HTTPS URL `https://api.agrivoice.example.com/` and has **not** yet been tested against a live publicly deployed HTTPS backend or executed on physical Android devices / Firebase Test Lab.

---

## 1. Release Artifacts Built & Verified (`dist/`)

| Artifact | Path | Size (Bytes) | Built / Verified | Signing Info | SHA-256 |
|---|---|---|---|---|---|
| **Signed Release APK** | [`dist/AgriVoiceAI-release.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-release.apk) | `14,794,599` | `11/27/2026 17:37:31` | V2 RSA-2048 self-signed local keystore (`CN=AgriVoice AI Release, OU=Mobile, O=AgriVoice AI, L=Hyderabad, ST=Telangana, C=IN`, cert SHA-256 `9f36b80b88401d312479c36dea8b412016f82edf17084b1719e53d97ca33392f`), `usesCleartextTraffic=false`, `DEFAULT_BASE_URL="https://api.agrivoice.example.com/"` | `2C2520A68973D4C3D9059A2FA778A6E18CE14242D5AED074C2238E2778AFF5C2` |
| **Signed Android App Bundle** | [`dist/AgriVoiceAI-release.aab`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-release.aab) | `14,157,240` | `11/27/2026 17:37:34` | `jarsigner -verify` (`jar verified.`, same local RSA-2048 keystore) | `BAA3DFB18F388CE667CAB0E2287F22E06DCCA3D76AB3BB55CD0B90D30657B756` |
| **Debug APK** | [`dist/AgriVoiceAI.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI.apk) | `21,898,498` | `11/27/2026 17:37:17` | Android Debug V2 (`DEFAULT_BASE_URL="http://10.0.2.2:8000/"`) | `989662611A764639E7735223BADA41065BF886C015CCEEBD5FCD29EECFE63AE9` |
| **Instrumentation Test APK** | [`dist/AgriVoiceAI-androidTest.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-androidTest.apk) | `987,797` | `11/27/2026 17:37:24` | Android Debug (`MainActivitySmokeTest` Compose root test, ready for Firebase Test Lab / physical ADB) | `8C9EEA43E73C75318E1D3B1161821871FCE0BA1CA97C2121F950E3996CB61F40` |

---

## 2. Summary of Completed vs Blocked Milestones

| Task | Scope Completed in Repo & Locally | What Is Blocked & Requires User Input |
|---|---|---|
| **Task 1 — Production Backend** | Docker Compose stack ([`deploy/docker-compose.yml`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/docker-compose.yml)), MySQL 8.0 init schema, persistent volumes (`mysql_data`, `mysql_backups`, `upload_data`, `certbot_webroot`), automated backup script ([`deploy/backup-mysql.sh`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/backup-mysql.sh)), readiness monitor ([`deploy/health-monitor.sh`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/health-monitor.sh)), Nginx TLS config, MySQL `8.0.46` E2E + restart persistence **PASSED**. | **Domain, cloud VPS/server, Docker host, and TLS certificates** (`docker` is not installed locally; public domain endpoint verification cannot execute without hosting). |
| **Task 2 — Production Integrations** | Gemini/OpenAI/Sarvam, Resend, and Agmarknet adapters validate keys cleanly, return transparent unavailable / `is_live_ai=False` / `is_demo=True` flags, and never invent live data. Live Open-Meteo Weather & Geocoding **PASSED**. | **API Credentials in `backend/.env`**: `GEMINI_API_KEY`, `OPENAI_API_KEY`, `SARVAM_API_KEY`, `DATA_GOV_API_KEY`, `RESEND_API_KEY` + verified sender domain `EMAIL_FROM`. |
| **Task 3 — Android Device Testing** | Built [`AgriVoiceAI-androidTest.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-androidTest.apk) (`MainActivitySmokeTest`) and [`deploy/run-firebase-test-lab.ps1`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/run-firebase-test-lab.ps1); Android Lint & all `18` JVM unit tests **PASSED**. | **Physical Android handset (`adb devices` = 0), AVD system images (0 installed), or Google Cloud Project / Firebase Test Lab billing** to run instrumentation/manual GPS/mic/TTS/camera/airplane tests. |
| **Task 4 — Production Android Build** | Application ID (`com.agrivoice.ai`), `versionCode=1`, `versionName=1.0.0`, release cleartext disabled (`usesCleartextTraffic=false`), HTTPS URL enforcement in `RetrofitClient.kt`, signed APK + signed AAB **PASSED** locally. | **Live deployed HTTPS backend URL** (`-PAGRIVOICE_PROD_BASE_URL="https://<your-domain>/"`), **permanent Google Play upload keystore**, and final release APK testing against that deployed HTTPS server. |

---

## 3. Exact Prerequisites Needed From Developer Before Launch
1. **Domain & Hosting VM (with Docker + TLS)**: Provision DNS (e.g., `api.<yourdomain>.com`) + Linux VM, copy repository + `backend/.env`, obtain Let's Encrypt certs, and run `cd deploy && docker compose up -d --build`.
2. **External Service Keys**: Populate `SECRET_KEY`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`, `CORS_ORIGINS`, `GEMINI_API_KEY` (and/or `SARVAM_API_KEY` / `OPENAI_API_KEY`), `DATA_GOV_API_KEY`, `RESEND_API_KEY`, and `EMAIL_FROM`.
3. **Permanent Play Upload Keystore & Final Release Rebuild**: Run `assembleRelease` and `bundleRelease` passing `-PAGRIVOICE_PROD_BASE_URL="https://api.<yourdomain>.com/"` and your Play App Signing upload keystore.
4. **Real Device / Firebase Test Lab Execution**: Run `deploy\run-firebase-test-lab.ps1 -GcpProject <your-project>` and execute the physical handset checklist in `REAL_DEVICE_ACCEPTANCE_REPORT.md` §1 against the live HTTPS release APK.
