# AgriVoice AI — Real-World Verification Report

This report records only **directly executed** checks, real server logs, database persistence runs, ONNX pixel/logit parity checks, Android lint/unit-test/build results, and honest hardware-execution limitations observed on the final recovered codebase.

---

## 1. Environment & Device Scope

- **Backend & ML Host:** Windows (`Python 3.14.2`, `pytest 8.4.2`, `onnxruntime 1.32.0`, isolated `MySQL 8.0.46` on `127.0.0.1:3307`, live `uvicorn`).
- **Android Build & JVM Test Toolchain:** Gradle `8.9`, JDK `21.0.11`, Android SDK Build-Tools `34.0.0` (`compileSdk 34`, `targetSdk 34`, `minSdk 24`).
- **Physical Device / Emulator Status (`adb.exe devices -l`, `emulator.exe -list-avds`):**
  - Attached physical Android devices: **`0`**
  - Local Android AVD system images installed: **`0`** (`sdkmanager` / `cmdline-tools` absent in local SDK directory)
  - Therefore, live on-handset Touch/CameraX/GPS/TTS UI execution remains **UNEXECUTED** locally and requires installing on a physical Android phone (`dist/AgriVoiceAI-debug.apk` over USB / LAN) or running Firebase Test Lab (`deploy/run-firebase-test-lab.ps1` with `dist/AgriVoiceAI-debug-androidTest.apk`).

---

## 2. Backend & Database Verification

| Check | Scope | Result |
|---|---|---|
| **Ruff Static Analysis** | `backend/app`, `backend/ml/inference`, `datasets`, `preprocessing`, `training`, `evaluation` | **PASSED** (`All checks passed!`) |
| **SQLite Pytest Suite** | Full `backend/tests/` (`pytest -v`) | **PASSED** (`36 passed` in `28.78s`) |
| **Real MySQL `8.0.46` Pytest Suite** | Clean initialized `mysqld.exe 8.0.46` + `schema.sql` (`12` `utf8mb4` tables) | **PASSED** (`36 passed` in `77.84s`) |
| **MySQL Restart Persistence E2E** | Live `uvicorn` Process 1 (`POST /register`, `PUT /profile`, `/assistant/ask`) -> Stop -> Process 2 (`GET /profile`, `/assistant/history`, `DELETE /profile/me`) | **PASSED** (`MYSQL_HEALTH_READY: 200`; persisted `name=Venkatesh Rao, district=Warangal, crops=['Cotton', 'Chilli'], history_msgs=2`; delete verified `0` rows remaining; `MYSQL_E2E_ALL_PASSED`) |

---

## 3. Zero-Key Live Public Integrations & Request Observability

Executed against a real running `uvicorn app.main:app` process over TCP HTTP (`http://127.0.0.1:8765`) with `DATA_GOV_USE_PUBLIC_FALLBACK=true` and zero paid AI/API keys:

- **`GET /health/ready`**: `200 OK`, header `X-Request-ID` verified, structured server log (`req_id=... method=... path=... status=... ms=... db=...`) recorded without PII/tokens. Checks reported:
  `{"database": "ok", "storage": "ok", "ai_provider": "fallback_rule_based", "weather_provider": "reachable", "market_provider": "live_agmarknet", "email_provider": "unconfigured"}`
- **Live AGMARKNET Public Mandi (`GET /api/v1/mandi/prices?commodity=Cotton`)**: `200 OK`, `status="LIVE OFFICIAL DATA"`, live record returned cleanly (`JASDAN APMC`, ₹/kg & ₹/quintal validated, zero demo fabrication).
- **Live Open-Meteo Weather (`GET /api/v1/weather?lat=17.9689&lon=79.5941`)**: `200 OK`, `is_live=True`, `temperature_c=20.8`.
- **Crop Doctor Local ONNX (`POST /api/v1/crop-doctor/analyze` with unseen Chilli photo)**: `200 OK`, `provider_used="local_onnx_mobilenetv3"`, `top_candidates[0]="chilli_healthy" (0.5574)`.
- **Irrigation / Knowledge / Schemes**: `POST /api/v1/irrigation/advise` (`200 OK`), `GET /api/v1/knowledge?lang=te` (`7` items), `GET /api/v1/schemes` (`6` official `.gov.in` schemes).

---

## 4. Android ONNX vs. Backend ONNX Numerical Parity

Verified directly via `real_e2e_verify.py`:
- Verified `android/app/src/main/assets/crop_doctor_model.onnx` is byte-for-byte identical to `backend/ml/models/crop_doctor_mobilenetv3.onnx` (`6,224,559` bytes, `35` classes).
- Simulated exact Android `ARGB` bitmask extraction + ImageNet normalization (`argbPixelsToNormalizedNchw`) on real held-out test images across `chilli_leaf`, `rice_leaf`, and `plantdoc` against Python `numpy` preprocessing:
  - **Samples Verified:** `3/3` (`chilli_leaf`, `rice_leaf`, `plantdoc`)
  - **Max Logit Difference:** `0.0` (exact prediction & logit parity)

---

## 5. Android Lint, Unit Tests, Retrofit Wire & Signing Verification

| Check | Environment | Result |
|---|---|---|
| **Android Lint (`lintDebug`, `lintVitalRelease`)** | Gradle `8.9`, JDK `21` | **PASSED** (`0` errors, `69` warnings) |
| **Android JVM Unit Tests (`testDebugUnitTest`)** | `9` JUnit suites (includes offline ONNX preprocessing math, `OfflineAgronomyEngine` Telugu/Hindi/Irrigation/Knowledge/Schemes fallbacks, real TCP `Retrofit`/`Gson` Mandi wire parsing, URL sanitization, Telugu Mandi voice query, negative-ID offline deletion) | **PASSED** (`28 passed, 0 failed, 0 skipped`) |
| **Debug & Instrumentation APKs** | `assembleDebug`, `assembleDebugAndroidTest` | **PASSED** (`dist/AgriVoiceAI-debug.apk`, `dist/AgriVoiceAI-debug-androidTest.apk`) |
| **Release APK & AAB Signing Verification** | `assembleRelease`, `bundleRelease` (local placeholder URL opt-in `-PAGRIVOICE_ALLOW_PLACEHOLDER_RELEASE=true`), `apksigner verify --print-certs`, `jarsigner -verify` | **PASSED** (`CN=AgriVoice AI Release, OU=Mobile, O=AgriVoice AI, L=Hyderabad, ST=Telangana, C=IN`, Cert SHA-256 `9f36b80b88401d312479c36dea8b412016f82edf17084b1719e53d97ca33392f`) |

### Verified Output Artifact Checksums (`dist/`)
- `dist/AgriVoiceAI-debug.apk`: `140,287,832 bytes` | SHA-256 `627D2681F3EE1A586A1FB6A8298CD181F3D2033A16FEFACBF54EA88E57D5C5AB`
- `dist/AgriVoiceAI-debug-androidTest.apk`: `987,749 bytes` | SHA-256 `4C42CB02245BA678BFD9E03C26FAB026C062BDDFFDE5AE678FC0814A73CA4B42`
- `dist/AgriVoiceAI-release.apk`: `133,024,924 bytes` | SHA-256 `DF164F00CA95F0A71F092AF5AC89CCAFCE0E9A7773BFD49E5CC4C282113D8D98`
- `dist/AgriVoiceAI-release.aab`: `62,915,256 bytes` | SHA-256 `3B2492EFD212AD6E26419F8EBBA94C466F380C6564DFEB7DB1E4223B582F59D2`

---

## 6. Deployment Note for Physical Testing
- On a physical phone over Wi-Fi, install `dist/AgriVoiceAI-debug.apk`, run the backend (`uvicorn app.main:app --host 0.0.0.0 --port 8000`), and set `http://<PC-LAN-IP>:8000/` in **Profile Settings -> Backend Server Connection** (or use `adb reverse tcp:8000 tcp:8000` with `http://127.0.0.1:8000/`).
- The release APK/AAB in `dist/` was signed using `-PAGRIVOICE_ALLOW_PLACEHOLDER_RELEASE=true` strictly for build & signature verification and must be rebuilt with `-PAGRIVOICE_PROD_BASE_URL="https://your-real-domain/"` before Play Store / public release.
