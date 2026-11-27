# AgriVoice AI — Physical Android Device Acceptance Testing Checklist

> **Execution Status:** **NOT YET EXECUTED ON PHYSICAL HARDWARE** (`adb devices -l` reported `0` attached devices and 0 local AVD images during repository verification). Run each row on a real Android handset (recommended: Android 8–14 across Xiaomi/Samsung/Vivo/Pixel) and record **Actual Result**, **Pass/Fail**, and **Logcat / Screenshots** before public release.

---

## Pre-Test Setup
1. Start the FastAPI backend on your host (or deployed HTTPS server):
   ```powershell
   cd backend
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
2. Install the QA Debug APK via USB (`adb`) or copy it onto the phone:
   ```powershell
   adb install -r dist\AgriVoiceAI-debug.apk
   # Capture live logs during testing:
   adb logcat -s AgriVoice:* AndroidRuntime:E SpeechRecognizer:W TextToSpeech:W OkHttp:I
   ```
3. If using USB on a real phone with local host backend, run `adb reverse tcp:8000 tcp:8000` (or set the LAN/HTTPS Server URL in **Profile & Settings**).

---

## Real-Device Test Matrix

| ID | Feature / Scenario | Exact Steps on Phone | Expected Result | Actual Result | Pass / Fail |
|---|---|---|---|---|---|
| **TC-01** | **Onboarding & Skip Persistence** | 1. Cold-launch app. 2. Select language, tap **Skip** (or **Get Started**). 3. Force-close app from Recents. 4. Re-open app twice. | Splash waits for DataStore `prefsLoaded`, lands directly on **Home Dashboard** without re-showing Onboarding/Language. | _Not executed (0 devices)_ | PENDING |
| **TC-02** | **Light & Dark Mode Readability** | 1. Toggle System Dark Mode AND use **Profile & Settings -> Theme Mode (System / Light / Dark)**. 2. Visit all 13+ screens (Splash, Home, Voice, Crop Doctor, Weather, Mandi, Irrigation, Knowledge, Schemes, Profile, Email OTP). 3. Force-close and reopen. | High contrast text & surfaces in both Light and Dark modes; no white-on-white or dark-on-dark bubbles; chosen theme survives restart. | _Not executed (0 devices)_ | PENDING |
| **TC-03** | **Microphone Permission & Deny/Retry** | 1. Tap Voice Assistant -> Tap Mic. 2. Deny once -> Verify rationale/banner. 3. Tap Mic again and grant `RECORD_AUDIO` (and test permanent-deny -> Settings link). | Clear permission banner on denial; App Settings deep link works on permanent denial; no crash. | _Not executed (0 devices)_ | PENDING |
| **TC-04** | **Speech Recognition (`en`, `te`, `hi`)** | 1. Test `"My cotton leaves are turning yellow"` (`en`). 2. Switch to Telugu and speak `"నా పత్తి ఆకులు పసుపు రంగులోకి మారుతున్నాయి"`. 3. Switch to Hindi and speak `"मेरी कपास की पत्तियां पीली हो रही हैं"`. | Live partial transcript displays, submits cleanly via STT, response language matches chosen language. | _Not executed (0 devices)_ | PENDING |
| **TC-05** | **Text-to-Speech (`en-IN`, `te-IN`, `hi-IN`)** | Enable **Auto-speak** in Profile -> Ask questions in EN/TE/HI -> Tap Replay / Stop button on answers -> Verify Mandi, Irrigation, Crop Doctor & Schemes "Read Aloud". | Spoken audio plays clearly through phone speaker; Stop halts speech; deduplication prevents double playback. | _Not executed (0 devices)_ | PENDING |
| **TC-06** | **Crop Doctor Camera Capture & Privacy Delete** | 1. Grant `CAMERA`. 2. Capture crop leaf photo with CameraX (and test Gallery Picker). 3. Tap **Analyze Crop Photo**. 4. Inspect quality/confidence & ask spoken follow-up ("What should I do now?"). 5. Tap **Delete Photo & Record**. | Compressed EXIF-stripped photo uploads, confidence & KVK disclaimer render, voice follow-up answers with crop context, delete removes check & file. | _Not executed (0 devices)_ | PENDING |
| **TC-07** | **GPS Coordinates -> Live Weather** | 1. Enable GPS, grant Location permission (`FINE` or `COARSE`). 2. Open **Weather**. 3. Tap **Use Device GPS Location**. 4. Search `"Warangal"` manually. | Coordinates match handset GPS, Open-Meteo temperature/humidity/precip prob/5-day forecast render, manual search updates saved location. | _Not executed (0 devices)_ | PENDING |
| **TC-08** | **Network Disconnection & Recovery** | 1. Turn **Airplane Mode ON**. 2. Send `"Hi"` and a question in Voice Assistant. 3. Visit Weather/Mandi/Knowledge. 4. Turn **Airplane Mode OFF** and check WorkManager sync + **Retry** button. | `"Hi"` replies locally; Weather/Knowledge/Mandi show cached data + honest cache notice (not false "Offline" on reachable internet); offline queued question syncs after reconnect. | _Not executed (0 devices)_ | PENDING |
| **TC-09** | **Backend Communication & Error Classification** | 1. Point Profile URL to an unreachable IP/port. 2. Tap **Send** in Voice Assistant. 3. Inspect Diagnostics screen. | Shows exact server-unreachable / timeout / placeholder message (never vague `"Offline"` while Wi-Fi/5G is on) with **Retry** & **Server Settings** buttons. | _Not executed (0 devices)_ | PENDING |
| **TC-10** | **Screen Rotation & Process Death** | 1. Type text or open Crop Doctor/Voice/Weather results. 2. Rotate Portrait <-> Landscape. 3. Background app & restore. | No state loss, crash, or button clipping across small/large screens and font scales (`1.0x`–`1.3x`). | _Not executed (0 devices)_ | PENDING |
