# ROOT CAUSE ANALYSIS — AGRIVOICE AI

## 1. Hardcoded Default Location & Non-GPS Weather Failure
- **Root Cause**: `UserPreferencesStore.kt` initialized `DEFAULT_DISTRICT = "Guntur"`, `DEFAULT_LAT = 16.3067`, and `DEFAULT_LON = 80.4365`. `HomeDashboardScreen.kt` and `WeatherDashboardScreen.kt` consumed these hardcoded coordinates on startup whenever no user location had been set, presenting Guntur weather as if it were the user's farm location.
- **Location Gap**: No `DeviceLocationManager` existed; `ACCESS_FINE_LOCATION` and `ACCESS_COARSE_LOCATION` were not integrated with `FusedLocationProviderClient` / `LocationManager`, reverse geocoding via `Geocoder`, or manual place search.
- **Resolution**: Removed all hardcoded coordinate/city defaults in `UserPreferencesStore.kt` (`district = ""`, `latitude = null`, `longitude = null`, `hasSavedLocation` derived), implemented `DeviceLocationManager.kt` + `LocationGateway`, added `GET /api/v1/weather/geocode` backed by Open-Meteo Geocoding API, and updated `WeatherViewModel` and `WeatherDashboardScreen` to handle precise GPS, approximate location, permission denial, GPS disabled, reverse geocoding failure fallback, and manual search.

## 2. Weather Payload & Resilience Gaps
- **Root Cause**: `weather_provider.py` only parsed `temperature_2m`, `relative_humidity_2m`, `wind_speed_10m`, and `rain`, omitting `apparent_temperature` (feels-like), `wind_direction_10m` (cardinal direction), hourly forecast slots, and `precipitation_probability_max`, and did not reject `0.0, 0.0` (Null Island) coordinates at the provider layer.
- **Resolution**: Expanded `weather_provider.py` and `api_schemas.py` (`HourlyForecastItem`, `GeocodedLocationItem`, extended `ForecastDay` and `WeatherResponse`), validated `temperature_2m` and coordinate bounds (including rejecting `(0.0, 0.0)` and `NaN`), and added mocked unit coverage for HTTP 429, 500, read timeouts, and malformed payloads.

## 3. Production Readiness, Connectivity & Background Sync Gaps
- **Root Cause**: Only a minimal `GET /health` endpoint existed; there were no liveness/readiness probes (`/health/live`, `/health/ready`) checking DB, storage, AI, weather, market, and email providers. On Android, failed network calls lacked exponential backoff/jitter, no WorkManager background sync existed for deferred offline actions, and there was no in-app diagnostics screen.
- **Resolution**: Implemented `/health/live` and `/health/ready` in `backend/app/main.py`, added `withExponentialBackoff` (`NetworkRetry.kt`), `SyncWorker` (`SyncWorker.kt`), `DiagnosticsRepository` + `DiagnosticsViewModel` + `DiagnosticsScreen`, and separated `debug` (`http://10.0.2.2:8000/`) vs `release` (`AGRIVOICE_PROD_BASE_URL`) BuildConfig URLs in `android/app/build.gradle.kts`.

## 4. Silent Exception Swallowing & UI/Concurrency Hazards
- **Root Cause**:
  - Multiple `catch (_: Exception)` blocks across `AudioClipRecorder.kt`, `VoiceInputManager.kt`, `VoiceOutputManager.kt`, `VoiceAssistantScreen.kt`, `GovernmentSchemesScreen.kt`, `CropDoctorScreen.kt`, and `Repositories.kt` suppressed diagnostics silently.
  - `PermissionScreen.kt` contained a disabled/empty `onClick = {}` button callback.
  - `VoiceAssistantViewModel` lacked a monotonic `requestSeq` guard, and `VoiceAssistantScreen` relied solely on `onConsumeSpokenEvent()` rather than also tracking the last spoken answer key.
  - `CropDoctorScreen.kt` uploaded raw camera/gallery images without downscaling/JPEG compression.
- **Resolution**: Added explicit `Log.w` instrumentation everywhere, replaced empty `onClick = {}` badge button with a non-clickable `Surface` status chip, added `requestSeq` concurrency guard + `lastSpokenAnswerKey` deduplication guard, and added `compressImageFile` (max 1280 px, 82% JPEG quality) in `CropDoctorScreen.kt`.

## 5. Environmental Constraints Observed Honestly
- No local MySQL server binary (`mysqld`, `mysql`), `docker` daemon, physical Android device (`adb devices` empty), or Android AVD emulator (`emulator -list-avds` empty) is installed on this Windows host. End-to-end verification therefore covers SQLite backend tests, live FastAPI -> Open-Meteo integration calls, Ruff static analysis, Android Lint, JVM unit tests, and APK assembly; live MySQL runtime execution and on-device UI/microphone/GPS execution remain to be run on a real target host/device.
