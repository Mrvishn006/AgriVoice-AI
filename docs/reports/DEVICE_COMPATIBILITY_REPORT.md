# DEVICE COMPATIBILITY REPORT — AGRIVOICE AI

**Date:** 2026-11-27  
**Build Under Verification:**
- **Signed Release APK:** [`dist/AgriVoiceAI-release.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-release.apk) (`14,794,599` bytes, `11/27/2026 17:37:31`, SHA256 `2C2520A68973D4C3D9059A2FA778A6E18CE14242D5AED074C2238E2778AFF5C2`, V2 signature `CN=AgriVoice AI Release, OU=Mobile, O=AgriVoice AI, L=Hyderabad, ST=Telangana, C=IN`)
- **Signed Release AAB:** [`dist/AgriVoiceAI-release.aab`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-release.aab) (`14,157,240` bytes, `11/27/2026 17:37:34`, SHA256 `BAA3DFB18F388CE667CAB0E2287F22E06DCCA3D76AB3BB55CD0B90D30657B756`, `jarsigner` verified)
- **Debug APK:** [`dist/AgriVoiceAI.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI.apk) (`21,898,498` bytes, `11/27/2026 17:37:17`, SHA256 `989662611A764639E7735223BADA41065BF886C015CCEEBD5FCD29EECFE63AE9`)
- **Instrumentation Test APK:** [`dist/AgriVoiceAI-androidTest.apk`](file:///c:/Users/vishn/Desktop/Hackthon/dist/AgriVoiceAI-androidTest.apk) (`987,797` bytes, `11/27/2026 17:37:24`, SHA256 `8C9EEA43E73C75318E1D3B1161821871FCE0BA1CA97C2121F950E3996CB61F40`)

---

## 1. Android SDK, Architecture & Hardware Matrix
- **Application ID / Version:** `com.agrivoice.ai`, `versionCode = 1`, `versionName = "1.0.0"`.
- **Minimum Supported SDK:** API `24` (Android 7.0 Nougat); **Target / Compile SDK:** API `34` (Android 14).
- **ABI Support:** Universal APK/AAB (`armeabi-v7a`, `arm64-v8a`, `x86`, `x86_64` verified in bundled base lib tree).
- **Optional Hardware Features (`AndroidManifest.xml`):** `android.hardware.camera` (`required="false"`), `android.hardware.microphone` (`required="false"`).
- **Permissions:** `INTERNET`, `ACCESS_NETWORK_STATE`, `RECORD_AUDIO`, `CAMERA`, `ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION`.

---

## 2. Compatibility & Resilience Hardening Applied
1. **Material 3 Light + Dark Mode (`Theme.kt`)**: Added `AgriDarkColorScheme` honoring `isSystemInDarkTheme()`.
2. **Release Networking & Security (`RetrofitClient.kt`, `AndroidManifest.xml`, `build.gradle.kts`, `proguard-rules.pro`)**:
   - `usesCleartextTraffic` placeholder: `"false"` in `release`, `"true"` in `debug`.
   - `ApiClientProvider.isAllowedEndpointUrl(url, BuildConfig.DEBUG)` requires `https://` in release builds.
   - `ConnectionPool(5, 5, TimeUnit.MINUTES)`, `retryOnConnectionFailure(true)`, `15s/30s/30s` timeouts, synchronized Retrofit init, `Authorization`/`Cookie` log redaction, and ProGuard keep rules.
3. **Resilient Retries & `Retry-After` (`NetworkRetry.kt`)**: Honors HTTP `Retry-After` headers (`<= 15s`), exponential backoff + jitter for `429`/`5xx`/`IOException` (`maxRetries = 2`), never retries `400`/`401`/`403`/`404`/`422`.
4. **Privacy-Safe Crash & Failure Monitoring (`CrashMonitor.kt` + `DiagnosticsScreen.kt`)**: Records `UNCAUGHT_EXCEPTION`, `API_ERROR`, and `NETWORK_FAILURE` breadcrumbs with version/device/OS metadata while scrubbing Bearer tokens, emails, and phones.
5. **Hardware & Low-RAM Safeguards**: JPEG compression (`1280 px` max, `82%` quality) in `CropDoctorScreen.kt`, full GPS/approximate/denied/disabled/geocode fallback + manual Open-Meteo search in `DeviceLocationManager.kt` + `WeatherViewModel`, and voice `requestSeq` / `lastSpokenAnswerKey` guards.

---

## 3. Compatibility & Verification Test Matrix

| # | Compatibility Area | Scope / Condition Tested | Status | Environment & Evidence | Remaining Defect / Action Required |
|---|---|---|---|---|---|
| 1 | **Android Lint (`lintDebug`, `lintVitalRelease`)** | Manifest, API guards, release lint | **PASSED** | Gradle `8.9`, JDK `21.0.11`; `BUILD SUCCESSFUL` (`lint-results-debug.html`) | None |
| 2 | **Android JVM Unit Suites (18 Tests)** | Retry/`Retry-After`, 401 no-retry, HTTPS release enforcement, PII scrubbing, GPS states, Diagnostics offline/online, Voice race guard, Crop Doctor, Email, Language Registry | **PASSED** | **18 passed, 0 failed, 0 skipped** across 7 JUnit XML suites | Companion UI/instrumented device runs needed |
| 3 | **Signed APK, Signed AAB & `androidTest` APK Packaging** | `assembleDebug`, `assembleDebugAndroidTest`, `assembleRelease`, `bundleRelease`, `apksigner verify`, `jarsigner -verify` | **PASSED** | All 4 artifacts generated & verified (`BUILD SUCCESSFUL`) | Rebuild after setting real `-PAGRIVOICE_PROD_BASE_URL` & permanent Play upload keystore |
| 4 | **Instrumented Compose Smoke Test (`MainActivitySmokeTest`)** | Compiled `app-debug-androidTest.apk` (`androidx.compose.ui.test.junit4`); ready for ADB / [`run-firebase-test-lab.ps1`](file:///c:/Users/vishn/Desktop/Hackthon/deploy/run-firebase-test-lab.ps1) | **NOT EXECUTED** *(APK compiled)* | `adb devices -l` = 0; `system-images` empty; `gcloud` project required for Firebase Test Lab | Run `deploy\run-firebase-test-lab.ps1 -GcpProject <id>` or connect physical handset |
| 5 | **API 24 / 30 / 33 / 34 Handsets & Small Screen / Dark Mode / Rotation / Low RAM** | Font scale, small width, activity recreation, Doze | **NOT EXECUTED** | No physical handset or AVD attached locally | Execute physical handset & Firebase Test Lab matrix |
| 6 | **Hardware GPS, Microphone STT (`te`/`hi`/`en`), Speaker TTS, CameraX & Airplane Mode Sync** | Real device sensors, cellular/Wi-Fi handoff, `SyncWorker` recovery | **NOT EXECUTED** *(Unit logic **PASSED**)* | Requires real handset / AVD with audio, camera & location sensors | Follow walkthrough in [`REAL_DEVICE_ACCEPTANCE_REPORT.md`](file:///c:/Users/vishn/Desktop/Hackthon/REAL_DEVICE_ACCEPTANCE_REPORT.md) |
