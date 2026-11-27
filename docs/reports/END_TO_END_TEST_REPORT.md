# END-TO-END TEST REPORT — AGRIVOICE AI

## 1. Summary of Executed Verification Commands

### Backend Static Analysis (`ruff`)
- Command: `python -m ruff check backend/app --select E,F,W --ignore E501`
- Result: `All checks passed!` (exit code 0).

### Backend Unit & Integration Suite (`pytest`)
- Command: `Set-Location backend; python -m pytest -v`
- Database used: SQLite (`backend/tests/_tmp_test_data/test_agrivoice.db` via `tests/conftest.py`).
- Result: **23 passed, 0 failed, 1 Starlette deprecation warning** in `15.48s`:
  - `test_auth_and_profile.py`: 4 passed (`test_health_check`, `test_register_login_refresh_and_duplicate_conflict`, `test_languages_include_all_22_scheduled_plus_english`, `test_profile_update_crops_alerts_and_delete_account`).
  - `test_crop_doctor.py`: 2 passed (`test_crop_doctor_rejects_non_image`, `test_crop_doctor_safe_triage_history_and_escalation`).
  - `test_email_notifications.py`: 5 passed (welcome email, OTP hash/expiry/attempts, login OTP & PIN reset, preferences & provider failure handling — using mocked Resend).
  - `test_irrigation_knowledge_schemes.py`: 3 passed.
  - `test_voice_and_assistant.py`: 3 passed.
  - `test_weather_and_mandi.py`: 6 passed.

### Live Local FastAPI Smoke Run (`uvicorn` on `127.0.0.1:8012`)
- `GET /health/live`: HTTP `200`, `status="live"`, `version="1.0.0"`.
- `GET /health/ready`: HTTP `200`, `database="ok"`, `storage="ok"`, `ai_provider="fallback_rule_based"`, `weather_provider="unreachable"` (3s TLS timeout on initial cold probe), `market_provider="demo_reference_only"`, `email_provider="unconfigured"`.
- `GET /api/v1/weather/geocode?query=Warangal`: HTTP `200` (live Open-Meteo Geocoding API response).
- `GET /api/v1/weather?lat=17.3850&lon=78.4867&location_name=Hyderabad`: HTTP `200`, `is_live=True`, `temperature_c=27.5`, `apparent_temperature_c=29.2`, `wind_direction_cardinal="E"`, `hourly_count=12`, `daily_count=5`.
- `POST /api/v1/crop-doctor/analyze`: HTTP `200` multipart image upload -> safe triage response.
- `DELETE /api/v1/profile/me`: HTTP `200` (`status="deleted"`).

### Android Lint, JVM Unit Tests & Debug APK Build (`Gradle 8.9`)
- Command: `Set-Location android; $env:JAVA_HOME = "C:\Users\vishn\.jdks\jbr-21.0.11"; .\gradlew.bat lintDebug testDebugUnitTest assembleDebug --no-daemon`
- Result: **`BUILD SUCCESSFUL in 4m 37s`** (`58 actionable tasks: 58 executed`).
- Android JUnit Results (`android/app/build/test-results/testDebugUnitTest/*.xml`): **14 passed, 0 failed, 0 errors, 0 skipped**:
  - `CropDoctorViewModelTest`: 2 passed
  - `DiagnosticsViewModelTest`: 1 passed
  - `EmailViewModelTest`: 2 passed
  - `LanguageRegistryTest`: 2 passed
  - `ModuleViewModelsTest`: 3 passed
  - `VoiceAssistantViewModelTest`: 4 passed
- Generated Deliverable APK: [`dist/AgriVoiceAI.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI.apk) (`21,898,220` bytes, modified `2026-11-27 17:02:56`, SHA256 `ABF0C2C63C7251BF44BB4A06820504ACDC80BDFFED047DC500E96D4C327D0893`).

## 2. Explicit Scope & Unverified Items (No Fabrication)
1. **MySQL 8.0 Runtime**: `mysqld`/`mysql` and `docker` are not installed on this Windows host; backend runtime execution ran against SQLite rather than MySQL 8.0.
2. **Android Emulator / Physical Phone Tests**: `adb devices` and `emulator -list-avds` returned 0 targets, so instrumented UI tests, hardware GPS (`FusedLocationProviderClient`), camera photo capture, `SpeechRecognizer`, `TextToSpeech`, and `WorkManager` background wakeups remain verified by compilation, Lint, and JVM unit tests with fakes, not on a physical handset.
3. **External Paid Providers**: `RESEND_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `SARVAM_API_KEY`, and `DATA_GOV_API_KEY` are unset in local `.env`; Resend email delivery was unit-tested via mocks, while Mandi prices continue serving explicitly flagged demonstration reference rows (`is_demo=true`).
4. **Release Signing & External Hosting**: Only debug-signed `AgriVoiceAI.apk` was built and copied to `dist/`; Docker Compose / Nginx deployment manifests in `deploy/` await execution on a Docker host with TLS certificates.
