# LOCATION & WEATHER TEST REPORT — AGRIVOICE AI

## 1. Backend Pytest Coverage (`backend/tests/test_weather_and_mandi.py`)
All 6 tests in `test_weather_and_mandi.py` passed (`pytest -v`):
- `test_weather_uses_cache_and_exposes_timestamps`: Verified DB cache hit returns `location_name`, `temperature_c`, `last_updated`, and `forecast`.
- `test_weather_rejects_invalid_coordinates`: Verified out-of-range latitude (`200.0`) returns HTTP `422` and `(0.0, 0.0)` returns HTTP `400`.
- `test_weather_live_parses_feels_like_wind_cardinal_and_hourly`: Verified Open-Meteo JSON parsing for `apparent_temperature_c` (`33.4`), `wind_direction_cardinal` (`SE`), `hourly_forecast`, `precipitation_probability_pct`, and `precipitation_probability_max_pct`.
- `test_weather_handles_rate_limit_timeout_and_malformed_json`: Verified HTTP `429`, HTTP `500`, `httpx.ReadTimeout`, and missing `temperature_2m` payload each degrade cleanly to HTTP `503` when no cache exists.
- `test_weather_geocode_returns_locations_and_handles_empty`: Verified `/api/v1/weather/geocode?query=Warangal` and empty query results.

## 2. Live Open-Meteo Smoke Test (`uvicorn` on `127.0.0.1:8012`)
- `GET /api/v1/weather/geocode?query=Warangal`: HTTP `200`, returned real Open-Meteo India match (`Warangal`, `Telangana`, `Hanamkonda`, `lat=18.0`, `lon=79.58333`).
- `GET /api/v1/weather?lat=17.3850&lon=78.4867&location_name=Hyderabad`: HTTP `200`, `is_live=True`, `temperature_c=27.5`, `apparent_temperature_c=29.2`, `wind_direction_cardinal=E`, `hourly_count=12`, `daily_count=5`.

## 3. Android ViewModel Unit Coverage (`android/app/src/test/java/com/agrivoice/ai/ModuleViewModelsTest.kt`)
All 3 tests in `ModuleViewModelsTest` passed (`./gradlew.bat testDebugUnitTest`):
- `weatherViewModelExposesCachedTimestampWhenOffline`: Verified `fromCache = true`, non-null `cachedAtEpochMs`, and `locationName`.
- `weatherViewModelHandlesGpsStatesAndManualLocationSearch`: Verified precise GPS flow, approximate permission flow, reverse geocoding failure coordinate fallback notice, GPS disabled flag, permission denied flag, manual location search validation (`< 2` chars error + result selection), and invalid coordinate rejection (`lat = 200.0`).

## 4. Device GPS Gap (Unverified Locally)
- Real Android `FusedLocationProviderClient` and hardware `Geocoder` could not be executed on a physical phone or emulator here because `adb devices` reported 0 devices and `emulator -list-avds` reported 0 AVDs.
