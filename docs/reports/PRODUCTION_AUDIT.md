# AgriVoice AI — Zero-Fabrication Production Audit (`PRODUCTION_AUDIT.md`)

**Audit Date:** 2026-11-27  
**Scope:** Full inspection of `android/`, `backend/`, `backend/schema.sql`, `backend/.env.example`, and build/deployment artifacts.

---

## 1. End-to-End Dependency Map

| Screen | ViewModel | Repository / Manager | Backend Endpoint(s) | Service / Provider | DB Table(s) |
|---|---|---|---|---|---|
| `SplashScreen` | `MainViewModel` | `AuthRepository`, `CropRepository`, `AlertRepository`, `PendingSyncManager` | `GET /health`, `POST /api/v1/auth/refresh`, `GET /api/v1/profile/me`, `GET /api/v1/crops`, `GET /api/v1/alerts` | `auth.py`, `profile.py`, `crops.py`, `alerts.py` | `users`, `user_preferences`, `crops`, `user_alerts` |
| `OnboardingScreen` | `MainViewModel` | `UserPreferencesStore`, `VoiceOutputManager` | None (local DataStore) | On-device TTS | DataStore |
| `LanguageSelectionScreen` | `MainViewModel` | `AuthRepository`, `VoiceOutputManager` | `GET /api/v1/profile/languages`, `PUT /api/v1/profile/me` | `languages.py`, `profile.py` | `user_preferences` |
| `PermissionScreen` | `MainViewModel` | `UserPreferencesStore`, `AuthRepository` | `PUT /api/v1/profile/me` | `profile.py` | `user_preferences` |
| `HomeDashboardScreen` | `MainViewModel`, `WeatherViewModel` | `WeatherRepository`, `AlertRepository`, `PendingSyncManager` | `GET /api/v1/weather`, `POST /api/v1/alerts/sync-weather`, `PATCH /api/v1/alerts/{id}/read` | `weather_provider.py`, `alerts.py` | `weather_records`, `user_alerts`, Room caches |
| `VoiceAssistantScreen` | `VoiceAssistantViewModel` | `VoiceAssistantRepository`, `VoiceInputManager`, `VoiceOutputManager`, `AudioClipRecorder` | `POST /api/v1/assistant/ask`, `GET/DELETE /api/v1/assistant/history`, `POST /api/v1/voice/transcribe` | `AssistantService`, `ConfigurableAIProvider`, `ConfigurableSpeechProvider` | `conversation_history`, Room `conversation_messages` |
| `CropDoctorScreen` | `CropDoctorViewModel` | `CropDoctorRepository` | `POST /api/v1/crop-doctor/analyze`, `GET /api/v1/crop-doctor/history` | `CropDoctorService`, `ConfigurableAIProvider` | `crop_analysis_records` |
| `WeatherDashboardScreen` | `WeatherViewModel`, `MainViewModel` | `WeatherRepository`, `DeviceLocationManager` | `GET /api/v1/weather`, `GET /api/v1/weather/geocode` | `weather_provider.py` (Open-Meteo) | `weather_records`, Room `weather_cache` |
| `MandiPricesScreen` | `MandiViewModel` | `MandiRepository` | `GET /api/v1/mandi/prices` | `mandi_provider.py` (`data.gov.in` / Demo) | `market_price_records`, Room `mandi_cache` |
| `IrrigationAdvisorScreen` | `IrrigationViewModel` | `IrrigationRepository` | `POST /api/v1/irrigation/advise` | `irrigation_service.py`, `weather_provider.py` | `weather_records` |
| `FarmingKnowledgeScreen` | `KnowledgeViewModel` | `KnowledgeRepository`, `VoiceInputManager`, `VoiceOutputManager` | `GET /api/v1/knowledge?lang=...` | `knowledge_service.py` | Room `knowledge_cache` |
| `GovernmentSchemesScreen` | `SchemesViewModel` | `SchemesRepository` | `GET /api/v1/schemes` | `scheme_service.py` | Room `schemes_cache` |
| `ProfileSettingsScreen` | `MainViewModel` | `AuthRepository`, `VoiceAssistantRepository`, `PendingSyncManager` | `GET/PUT/DELETE /api/v1/profile/me`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register` | `auth.py`, `profile.py` | `users`, `user_preferences`, `user_notification_preferences` |
| `EmailVerificationScreen` / `EmailOtpLoginScreen` / `PasswordResetScreen` / `NotificationPreferencesScreen` | `EmailViewModel` | `EmailRepository` | `/api/v1/email/*` | `EmailService` (Resend), `OtpService`, `NotificationService` | `email_verification_tokens`, `password_reset_tokens`, `email_notification_logs`, `user_notification_preferences` |
| `DiagnosticsScreen` *(Missing -> To Add)* | `DiagnosticsViewModel` | `DiagnosticsRepository`, `ConnectivityObserver` | `GET /health/live`, `GET /health/ready` | Real DB/AI/Weather/Mandi/Email readiness checks | DataStore sync timestamp |

---

## 2. Critical & Hidden Defects Discovered

1. **Hardcoded Default Location (`Guntur`, `16.3067`, `80.4365`)**:
   - `UserPreferencesStore.kt:33-36, 88-91` and `Repositories.kt:160` silently default every farmer's location to Guntur (`16.3067, 80.4365`).
   - `WeatherDashboardScreen.kt` uses `LocationManager.getLastKnownLocation()` only (returns `null` when GPS cache is cold), lacks `FusedLocationProviderClient`, lacks Android `Geocoder` reverse geocoding, and lacks manual village/town/district/PIN code search.
2. **Incomplete Open-Meteo Weather Fields**:
   - `weather_provider.py` omits `apparent_temperature` (feels-like), `wind_direction_10m`, `precipitation_probability`, and **hourly forecast**.
3. **Missing Liveness / Readiness Probes & Diagnostics Screen**:
   - Only `GET /health` exists; `/health/live` and `/health/ready` (performing real DB, weather, AI, mandi, and email checks) are missing.
   - No Android Diagnostics screen exists to display internet, backend, DB, AI, weather, mandi, sync time, API latency, or app version.
4. **Silent Exception Swallowing (`catch (_: Exception)`)**:
   - Found 14 silent catch blocks across `ConnectivityObserver.kt`, `EmailRepository.kt`, `Repositories.kt`, `CropDoctorScreen.kt`, `GovernmentSchemesScreen.kt`, `VoiceAssistantScreen.kt`, `WeatherDashboardScreen.kt`, `AudioClipRecorder.kt`, `VoiceInputManager.kt`, `VoiceOutputManager.kt`.
5. **Missing WorkManager & Retry Backoff/Jitter**:
   - `AgriVoiceApplication.kt` relies solely on an in-process `ConnectivityObserver` flow for deferred sync (lost if app process is killed offline). No `WorkManager` periodic/constrained sync worker exists.
   - Android HTTP calls lack exponential backoff + jitter for transient failures.
6. **Missing Crop Doctor Client-Side Image Compression**:
   - `CropDoctorScreen.kt` copies raw multi-megabyte camera/gallery files directly into multipart upload, risking timeouts on slow rural networks.
7. **Placeholder Empty `onClick = {}` in `PermissionScreen.kt:203`**:
   - Disabled `OutlinedButton(onClick = {}, enabled = false)` should be replaced by a clean non-clickable status badge (`Surface` / `AssistChip`).
8. **Release Base URL Hardcoded to `http://10.0.2.2:8000/`**:
   - `app/build.gradle.kts:24` sets `DEFAULT_BASE_URL` to `http://10.0.2.2:8000/` for both debug and release builds; release builds must use a configurable production HTTPS URL (`AGRIVOICE_PROD_BASE_URL`) and warn clearly when pointed to localhost/emulator addresses.
9. **Race Condition Protection in Voice & Weather ViewModels**:
   - Ensure rapid/overlapping requests in `VoiceAssistantViewModel` and `WeatherViewModel` use monotonic request IDs / cancellation so stale responses never overwrite newer ones.
10. **Deployment & Live MySQL Gap**:
   - No production `Dockerfile`, `docker-compose.yml`, or `nginx.conf` exists yet, and no MySQL server binary is installed locally in this environment (must be documented honestly and validated).
