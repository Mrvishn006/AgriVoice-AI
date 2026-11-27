# API INTEGRATION REPORT — AGRIVOICE AI

## 1. Base URL & Build Configuration
- **Debug (`android/app/build.gradle.kts`)**: `DEFAULT_BASE_URL = "http://10.0.2.2:8000/"` (mutable at runtime from Profile -> Backend Server Connection; Profile displays an explicit development warning when `10.0.2.2`, `localhost`, or `127.0.0.1` is active).
- **Release (`android/app/build.gradle.kts`)**: Reads Gradle property / environment variable `AGRIVOICE_PROD_BASE_URL` (defaulting to `"https://api.agrivoice.example.com/"` if unset).
- **Security Guarantee**: Android contains zero third-party API secrets (`RESEND_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `SARVAM_API_KEY`, `DATA_GOV_API_KEY` remain strictly backend-only in `.env`).

## 2. Backend Endpoints & Android Clients
| Endpoint | Method | Backend Module | Android Service (`AgriApiService.kt`) | Resilience & Caching |
|---|---|---|---|---|
| `/health`, `/health/live`, `/health/ready` | `GET` | `app/main.py` | `healthCheck()`, `readinessCheck()` | `DiagnosticsRepository` latency & subsystem probe |
| `/api/v1/auth/register`, `/login`, `/refresh` | `POST` | `app/api/v1/auth.py` | `register()`, `login()`, `refreshToken()` | JWT bearer interceptor + automatic refresh on startup |
| `/api/v1/email/*` | `POST`/`GET`/`PUT` | `app/api/v1/email.py` | `EmailRepository` methods | Resend SDK backend integration + honest unconfigured fallback |
| `/api/v1/profile/me`, `/languages`, `/crops`, `/alerts` | `GET`/`PUT`/`DELETE`/`PATCH`/`POST` | `app/api/v1/profile.py` | `getMyProfile()`, `updateMyProfile()`, `getLanguages()`, `getCrops()`, `syncWeatherAlerts()` | Room cache + `PendingSyncManager` + `SyncWorker` |
| `/api/v1/voice/transcribe`, `/api/v1/assistant/ask`, `/history` | `POST`/`GET`/`DELETE` | `app/api/v1/voice_assistant.py` | `transcribeAudio()`, `askAssistant()`, `getAssistantHistory()` | `ConversationDao` offline queue + `requestSeq` guard |
| `/api/v1/crop-doctor/analyze`, `/history` | `POST`/`GET` | `app/api/v1/crop_doctor.py` | `analyzeCropPhoto()`, `getCropDoctorHistory()` | Client-side JPEG downscaling (max 1280px, 82% quality) + Room history |
| `/api/v1/weather` | `GET` | `app/api/v1/weather.py` | `getWeather(lat, lon, locationName)` | `withExponentialBackoff` + backend 30-min cache + Room `WeatherCacheDao` |
| `/api/v1/weather/geocode` | `GET` | `app/api/v1/weather.py` | `searchLocations(query)` | Open-Meteo Geocoding API (`countryCode=IN`, `language=en`) |
| `/api/v1/mandi/prices` | `GET` | `app/api/v1/mandi.py` | `getMandiPrices(...)` | `withExponentialBackoff` + Room `MandiCacheDao` + explicit `is_demo` / `is_live` flags |
| `/api/v1/irrigation/advise` | `POST` | `app/api/v1/irrigation.py` | `adviseIrrigation(...)` | Weather-aware schedule calculation |
| `/api/v1/knowledge`, `/api/v1/schemes` | `GET` | `app/api/v1/knowledge.py`, `schemes.py` | `getKnowledge()`, `getSchemes()` | `withExponentialBackoff` + Room `KnowledgeCacheDao` / `SchemeCacheDao` |

## 3. Live External API Verification (Local Uvicorn Smoke Test)
- Executed against real Open-Meteo endpoints on `127.0.0.1:8012`:
  - `GET /api/v1/weather/geocode?query=Warangal` -> `200 OK` (returned `Warangal`, `Telangana`, `Hanamkonda`, `18.0, 79.58333`).
  - `GET /api/v1/weather?lat=17.3850&lon=78.4867&location_name=Hyderabad` -> `200 OK`, `is_live=True`, `temperature_c=27.5`, `apparent_temperature_c=29.2`, `wind_direction_cardinal=E`, `hourly_count=12`, `daily_count=5`.
  - Note on `/health/ready`: the 3-second readiness check timeout returned `weather_provider: "unreachable"` during initial cold TLS handshake before subsequent 8-10s Open-Meteo calls succeeded cleanly.
