# AgriVoice AI – REST API Documentation

Base URL (local development): `http://localhost:8000`  
OpenAPI / Swagger UI (live when running): `http://localhost:8000/docs`

All endpoints except `/health`, `/api/v1/auth/register`, `/api/v1/auth/login`, and `/api/v1/profile/languages` require a Bearer JWT token:
```http
Authorization: Bearer <access_token>
```

---

## 1. Health Check
- **GET** `/health`
- Response `200 OK`:
```json
{
  "status": "ok",
  "service": "AgriVoice AI Backend",
  "database_backend": "mysql"
}
```

---

## 2. Authentication

### Register Farmer Account
- **POST** `/api/v1/auth/register`
- Body:
```json
{
  "phone_number": "9876543210",
  "pin": "1234",
  "full_name": "Ramesh Reddy",
  "preferred_language": "te",
  "village": "Pedakakani",
  "district": "Guntur",
  "state": "Andhra Pradesh"
}
```
- Response `201 Created`:
```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "user_id": 1,
  "full_name": "Ramesh Reddy",
  "preferred_language": "te"
}
```
- Errors: `409 Conflict` if phone number is already registered.

### Login
- **POST** `/api/v1/auth/login`
- Body: `{"phone_number": "9876543210", "pin": "1234"}`
- Errors: `401 Unauthorized` on invalid credentials.

### Refresh JWT Token
- **POST** `/api/v1/auth/refresh` (Bearer token required)
- Returns a refreshed `AuthResponse` with a new `access_token`.

---

## 3. Languages, Farmer Profile, Crops & Alerts

### List Supported Languages
- **GET** `/api/v1/profile/languages`
- Returns all **22 Scheduled Indian Languages + English** (`te`, `hi`, `en` flagged `priority_tested: true`; remaining 20 flagged `priority_tested: false` with configurable provider notes).

### Get / Update / Delete My Profile
- **GET** `/api/v1/profile/me`
- **PUT** `/api/v1/profile/me`
- **DELETE** `/api/v1/profile/me` — deletes the farmer's account and cascades personal data.
- Updatable fields: `full_name`, `village`, `district`, `state`, `latitude`, `longitude`, `preferred_language`, `voice_speed`, `auto_speak_responses`, `primary_crops`, `soil_type`, `irrigation_method`, `location_consent`, `camera_consent`, `mic_consent`.

### Crops & Farm Alerts
- **GET** `/api/v1/crops` — returns seeded crops (`name_en`, `name_te`, `name_hi`, season, water requirement, ideal soil, common diseases).
- **GET** `/api/v1/alerts?unread_only=false` — lists farmer's saved alerts.
- **POST** `/api/v1/alerts/sync-weather?lat=...&lon=...&location_name=...` — syncs weather advisories into `user_alerts`.
- **PATCH** `/api/v1/alerts/{alert_id}/read` — marks an alert as read.

---

## 4. Voice & AI Farming Assistant

### Ask Farming Question
- **POST** `/api/v1/assistant/ask`
- Body:
```json
{
  "question": "My cotton plants have yellow leaves. What should I do?",
  "language_code": "en",
  "session_id": null,
  "input_mode": "voice"
}
```
- Response `200 OK`:
```json
{
  "session_id": "a7f2...",
  "language_code": "en",
  "bcp47_locale": "en-IN",
  "answer_text": "Yellow leaves on cotton can happen for several reasons...",
  "intent": "crop_health",
  "follow_up_questions": [
    "How old is your cotton crop (in days or weeks)?",
    "Are the older lower leaves turning yellow first, or the younger top leaves?",
    "Has water stood in the field recently due to rain or heavy irrigation?",
    "Do you see tiny insects, webbing, or sticky residue under the leaves?"
  ],
  "confidence_note": "Preliminary triage only—not a confirmed diagnosis...",
  "provider_used": "rule_based_agronomy",
  "created_at": "2026-11-26T15:10:00Z"
}
```

### Conversation History
- **GET** `/api/v1/assistant/history?session_id=...&limit=100`
- **DELETE** `/api/v1/assistant/history` — deletes all saved messages for the authenticated user.

### Cloud Audio Transcription Fallback
- **POST** `/api/v1/voice/transcribe` (`multipart/form-data`: `audio`, `language_code`)
- Uses `SARVAM_API_KEY` or `OPENAI_API_KEY` if configured; otherwise returns `is_available: false` and recommends Android on-device `SpeechRecognizer`.

---

## 5. Crop Doctor AI

### Analyze Crop Photo
- **POST** `/api/v1/crop-doctor/analyze` (`multipart/form-data`)
- Fields: `image` (JPEG/PNG file, max 10 MB), `crop_type` (optional), `crop_age_days` (optional int), `symptoms` (optional), `affected_area` (optional), `language_code` (default `"en"`).
- Validates actual image headers via Pillow (`400 Bad Request` on corrupt/non-image files).
- Always returns `possible_causes`, `confidence_level` (`low`/`medium`/`high`), `confidence_score`, `follow_up_questions`, `safe_next_steps`, `prevention_guidance`, `recommend_expert`, and safety `disclaimer`. Never returns unverified pesticide dosages.

### Crop Doctor History
- **GET** `/api/v1/crop-doctor/history?limit=20` — returns the authenticated user's saved crop analysis records.

---

## 6. Weather Intelligence
- **GET** `/api/v1/weather?lat=16.3067&lon=80.4365&location_name=Guntur`
- Fetches real live data from **Open-Meteo** with DB caching (`WEATHER_CACHE_TTL_MINUTES`), 5-day forecast, farming alerts (heavy rain, spraying wind warning, heat stress, fungal humidity risk), `is_live`, `is_cached`, and `last_updated`.

---

## 7. Mandi Market Intelligence
- **GET** `/api/v1/mandi/prices?commodity=Cotton&state=Telangana&market=Warangal`
- Queries **Agmarknet (`data.gov.in`)** when `DATA_GOV_API_KEY` is configured.
- When unconfigured, returns clearly labeled `is_demo: true, is_live: false` reference records and notice warning against commercial reliance.

---

## 8. Smart Irrigation Advisor
- **POST** `/api/v1/irrigation/advise`
- Body: `crop`, `soil_type`, `irrigation_method`, `growth_stage`, `location_name`, `latitude`, `longitude`, `language_code`.
- Integrates local live/cached rainfall & temperature and returns `recommendation`, `action_status`, `next_window`, `estimated_water_note`, `reasons`, and `water_saving_tips`.

---

## 9. Farming Knowledge & Government Schemes
- **GET** `/api/v1/knowledge?category=seed_selection&query=germination&lang=te` (`lang`: `en`, `te`, `hi`)
- **GET** `/api/v1/schemes?category=Crop%20Insurance&query=PMFBY`

---

## 10. Email Verification, Email OTP Login, Password Reset & Notification Preferences

- **GET** `/api/v1/email/status` *(Bearer auth)* — returns `{ email, email_verified, provider_configured }`.
- **POST** `/api/v1/email/verification/request` *(Bearer auth, rate-limited)* — body `{"email": "optional@example.com"}`; generates 6-digit OTP (5 min expiry, 60s cooldown) and queues email via Resend.
- **POST** `/api/v1/email/verification/resend` *(Bearer auth, rate-limited)* — resends verification OTP respecting cooldown and invalidating prior unused OTPs.
- **POST** `/api/v1/email/verification/verify` *(Bearer auth, rate-limited)* — body `{"email": "optional@example.com", "otp_code": "123456"}`; marks `email_verified = true` and sends security alert.
- **POST** `/api/v1/email/login-otp/request` *(Public, rate-limited)* — body `{"email": "farmer@example.com"}`; neutral response, sends 6-digit OTP only if verified.
- **POST** `/api/v1/email/login-otp/verify` *(Public, rate-limited)* — body `{"email": "farmer@example.com", "otp_code": "123456"}`; returns `AuthResponse` JWT and triggers security login alert.
- **POST** `/api/v1/email/password-reset/request` *(Public, rate-limited)* — body `{"email": "farmer@example.com"}`; neutral response (never reveals account existence) and emails time-limited reset token.
- **POST** `/api/v1/email/password-reset/confirm` *(Public, rate-limited)* — body `{"email": "farmer@example.com", "reset_token": "...", "new_pin": "5678"}`; updates hashed PIN, invalidates token, sends security alert.
- **GET** `/api/v1/email/notifications/preferences` *(Bearer auth)* — returns `{ advisories_enabled, announcements_enabled, feature_updates_enabled, account_updates_enabled, security_alerts_enabled }`.
- **PUT** `/api/v1/email/notifications/preferences` *(Bearer auth)* — updates optional notification toggles (`security_alerts_enabled` stays `true`).
- **POST** `/api/v1/email/notifications/send` *(Bearer auth)* — dispatches a category-checked application notification email to a verified user.
