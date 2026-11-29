# AgriVoice AI — Application Failure Audit & Root-Cause Analysis

**Audit Scope:** Full inspection of Android Kotlin/Compose sources, ViewModels, Repositories, Room DB (`AgriDatabase`), DataStore (`UserPreferencesStore`), `WorkManager` (`SyncWorker`), `OfflineCropDoctorClassifier`, Retrofit/OkHttp networking, FastAPI backend routers/services/middleware, MySQL/SQLite persistence, and local Android SDK emulator availability.

---

## Executive Summary

Although the Android project compiled and unit tests / backend `TestClient` suites passed, end-to-end inspection of actual runtime code revealed **12 concrete functional, threading, connectivity, ML-preprocessing, and offline-first defects** that break real farmer usage on Android devices and fresh installations:

1. **Main-Thread UI Freeze / ANR during Offline ONNX Inference & Image Scaling** (`Repositories.kt`, `OfflineCropDoctorClassifier.kt`, `CropDoctorScreen.kt`)
2. **EXIF Orientation Stripping & Image-Resize/OOM Risk in Crop Doctor** (`CropDoctorScreen.kt`, `OfflineCropDoctorClassifier.kt`)
3. **Crop Doctor Default `"Cotton"` Trap Causing Visual Rejection Out-of-the-Box** (`CropDoctorScreen.kt`)
4. **Offline Crop Doctor Scans Lost on Restart & Negative-ID Delete 404 Failures** (`AgriDatabase.kt`, `Repositories.kt`, `CropDoctorViewModel.kt`)
5. **Offline Follow-Up Crop Consultation & Agronomy Voice Assistant Failures** (`Repositories.kt`, `OfflineAgronomyEngine`)
6. **`ConnectivityObserver` False-Online Trap (Missing `NET_CAPABILITY_VALIDATED`) & Blocking `15s` Timeouts When Offline** (`ConnectivityObserver.kt`, `Repositories.kt`)
7. **Retrofit Crash / Malformed Server URL Handling on Physical Devices** (`UserPreferencesStore.kt`, `RetrofitClient.kt`, `NetworkErrorClassifier.kt`)
8. **Broken Random Auto-Registration, Premature Onboarding `PendingSync` Pollution & Unsynced Chat Wipe** (`Repositories.kt`, `MainViewModel.kt`)
9. **Mandi Offline Cache Fragmentation (Exact Key Only) & Missing Offline Comparison** (`Daos.kt`, `Repositories.kt`)
10. **Fresh-Install Offline Failure in Knowledge, Schemes, Irrigation & Missing Dashboard Mandi Card** (`Repositories.kt`, `HomeDashboardScreen.kt`)
11. **Configuration-Change / Rotation State Loss (`remember` vs `rememberSaveable`)** (`MandiPricesScreen.kt`, `CropDoctorScreen.kt`, `IrrigationAdvisorScreen.kt`, `ProfileSettingsScreen.kt`, `WeatherDashboardScreen.kt`)
12. **Insufficient Structured Observability (Backend Request ID/Latency/Provider Logs & Android ONNX/Permission Diagnostics)** (`backend/app/main.py`, `DiagnosticsRepository.kt`, `DiagnosticsScreen.kt`)

---

## Detailed Defect Log

### Issue 1 — Main-Thread UI Blocking & Unsafe ONNX Extraction in Crop Doctor
- **Problem:** Tapping **"Scan Offline (On-Device ONNX Model)"** or falling back offline during **"Analyze Crop Photo"** blocks the Android UI thread; large camera photos risk OOM or `ClassCastException` on ONNX output tensor unboxing.
- **Root Cause:**
  - `CropDoctorRepository.analyzeOffline()` and `analyzeImage()` offline fallback invoke `offlineClassifier.classifyOffline(...)` directly on the caller's coroutine dispatcher (`viewModelScope.launch`, which runs on `Dispatchers.Main`). Decoding megapixel images, loading `crop_doctor_model.onnx` (`5.94 MB`), pixel loops, and running ONNX inference happen on the UI thread.
  - `CropDoctorScreen.kt` executes `copyAndCompressToTempFile()` and `compressImageFile()` synchronously inside activity result callbacks on `Dispatchers.Main`.
  - `OfflineCropDoctorClassifier.kt:159` casts `results[0].value as Array<FloatArray>` unsafely (producing compiler unchecked cast warnings) instead of reading `OnnxTensor.floatBuffer` directly with guarded shape handling.
- **Affected Files:**
  - `android/app/src/main/java/com/agrivoice/ai/ml/OfflineCropDoctorClassifier.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/repository/Repositories.kt`
  - `android/app/src/main/java/com/agrivoice/ai/ui/screens/CropDoctorScreen.kt`
- **User-Visible Impact:** Screen freezes for several seconds on mid/low-end phones during photo compression or ONNX inference; camera/gallery selection stutters; large photos can trigger OOM crashes.
- **Fix Implemented:** Moved ONNX initialization/classification (`withContext(Dispatchers.IO)`) and image copy/compression (`rememberCoroutineScope` on `Dispatchers.IO`) off the main thread; replaced raw array cast with guarded `OnnxTensor.floatBuffer` extraction; added `inJustDecodeBounds` + `inSampleSize` safe bitmap downsampling in `OfflineCropDoctorClassifier.kt` and exposed `getStatus()` telemetry (`modelLoaded`, `numClasses`, `lastInferenceMs`, `loadError`).
- **Verification Performed:** Unit-tested EXIF/bitmap decoding & tensor normalization helpers, verified JVM/Python ONNX output parity on identical test images, and re-ran `:app:testDebugUnitTest` + `:app:lintDebug`.

---

### Issue 2 — EXIF Orientation Loss Between Android Camera/Gallery and Training/Backend ONNX
- **Problem:** Portrait camera photos captured on Android phones (especially Samsung/Pixel) are rotated sideways (`90°` or `270°`) when fed into Crop Doctor inference.
- **Root Cause:** Python training (`train_model.py`) and backend inference (`disease_engine.py`) call `ImageOps.exif_transpose(img)` before `Resize((224, 224))`, whereas Android `CropDoctorScreen.compressImageFile()` and `OfflineCropDoctorClassifier.classifyOffline()` called `BitmapFactory.decodeFile()` directly without reading `android.media.ExifInterface.TAG_ORIENTATION`! Even worse, `compressImageFile()` wrote a fresh JPEG *without* EXIF tags, permanently stripping orientation before backend upload or offline inference. Also, `crop_raw_*.jpg` files were leaked in `cacheDir`.
- **Affected Files:**
  - `android/app/src/main/java/com/agrivoice/ai/ml/OfflineCropDoctorClassifier.kt`
  - `android/app/src/main/java/com/agrivoice/ai/ui/screens/CropDoctorScreen.kt`
- **User-Visible Impact:** Rotated leaf images distort visual patterns compared to upright training data, degrading accuracy.
- **Fix Implemented:** Added shared EXIF matrix rotation helper (`ExifInterface` handling `ROTATE_90`, `ROTATE_180`, `ROTATE_270`, and mirror flips) in both `CropDoctorScreen` compression and `OfflineCropDoctorClassifier`, deleting intermediate `crop_raw_*` temp files after compression cleanly.
- **Verification Performed:** Verified rotation transform & shared preprocessing pixel parity (`Resize 224x224` + ImageNet mean `[0.485, 0.456, 0.406]` / std `[0.229, 0.224, 0.225]`) across Python ONNXRuntime and Android classifier pipeline.

---

### Issue 3 — Default `"Cotton"` Crop Selection Rejecting Visual Leaf Scans Out-of-the-Box
- **Problem:** Opening Crop Doctor and taking a photo of a Chilli, Tomato, or Rice leaf fails with *"Visual disease model was not trained on Cotton"* unless the user manually clears the Crop Name text field or taps `Auto`.
- **Root Cause:** `CropDoctorScreen.kt:155` initialized `var cropType by remember(defaultCrop) { mutableStateOf(defaultCrop) }`. New installs default `primaryCrop` to `"Cotton"`, which is **not** in the 15-crop visual training set (`rice_leaf`, `chilli_leaf`, `plantdoc`), so `OfflineCropDoctorClassifier` & backend rejected every initial scan as an unsupported crop!
- **Affected Files:**
  - `android/app/src/main/java/com/agrivoice/ai/ui/screens/CropDoctorScreen.kt`
- **User-Visible Impact:** First-time farmers taking a photo immediately hit an unsupported-crop warning instead of running visual detection.
- **Fix Implemented:** Defaulted Crop Doctor crop selector to `""` (**Auto visual crop detection**) when the profile's `primaryCrop` is not visually modeled, while allowing users to explicitly pick any crop chip (`Tomato`, `Potato`, `Maize (Corn)`, `Chilli`, `Paddy (Rice)`, `Cotton`, `Wheat`, `Groundnut`) for crop-specific ICAR triage when desired.
- **Verification Performed:** Verified Auto mode passes through to ONNX inference cleanly while explicit unsupported crop (`Banana`/`Cotton`) triggers safe ICAR advisory without forcing disease guesses.

---

### Issue 4 — Offline Crop Doctor History Lost on Restart & Delete Fails with HTTP 404
- **Problem:** Offline ONNX scans disappear when the app restarts, and tapping **"Delete Photo & Record"** on an offline scan attempts an authenticated backend `DELETE /api/v1/crop-doctor/history/-17...` request that fails cleanly or shows a server error.
- **Root Cause:** `AgriDatabase` lacked a `crop_analysis_cache` Room table, and `CropDoctorRepository` returned negative `-System.currentTimeMillis()` IDs only in ViewModel memory while `deleteRecord()` always hit `apiProvider.service().deleteCropDoctorRecord(analysisId)`.
- **Affected Files:**
  - `android/app/src/main/java/com/agrivoice/ai/data/local/Entities.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/local/Daos.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/local/AgriDatabase.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/repository/Repositories.kt`
- **User-Visible Impact:** Farmers lose past offline triage guidance upon restarting the app and cannot delete local scans offline.
- **Fix Implemented:** Added `CropAnalysisCacheEntity`, `CropAnalysisCacheDao`, and `AgriDatabase` `MIGRATION_3_4`; cached both online and offline scan results into Room; updated `getHistory()` to return combined/cached records when offline and `deleteRecord()` to delete local rows (`id < 0`) cleanly without calling the backend.
- **Verification Performed:** Verified offline scan persistence and deletion in offline repository unit tests and SQLite Room flow.

---

### Issue 5 — False-Positive Internet Detection, Blocking `15s` Network Timeouts & Placeholder/Malformed URL Crashes
- **Problem:** On captive Wi-Fi portals, offline devices, or misconfigured physical-phone server URLs, screens hang for 15–45 seconds before failing; entering `192.168.1.21:8000` without `http://` throws `IllegalArgumentException` inside `Retrofit.Builder`.
- **Root Cause:**
  - `ConnectivityObserver.kt` checked `NET_CAPABILITY_INTERNET` without checking `NET_CAPABILITY_VALIDATED` (`hasCapability(NET_CAPABILITY_VALIDATED)` on API 23+), falsely reporting captive-portal / dead Wi-Fi as online.
  - Repositories (`AuthRepository`, `WeatherRepository`, `MandiRepository`, `CropDoctorRepository`, `KnowledgeRepository`, `SchemesRepository`, `IrrigationRepository`) called `authGateway.ensureAuthenticated()` -> `registerOrLogin()` HTTP calls even when `connectivityObserver.isOnline.value == false` or `ApiClientProvider.isPlaceholderBackendUrl(url)` was true!
  - `UserPreferencesStore.setBackendBaseUrl()` only appended `/` without validating scheme or normalizing host strings.
  - `DiagnosticsRepository.kt:45` checked `!internetOnline && !snap.backendBaseUrl.contains("10.0.2.2")`, preventing LAN `192.168.x.x` or `127.0.0.1` (`adb reverse`) testing when a dev tunnel had `internet=false`.
- **Affected Files:**
  - `android/app/src/main/java/com/agrivoice/ai/data/remote/ConnectivityObserver.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/remote/RetrofitClient.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/local/UserPreferencesStore.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/repository/Repositories.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/repository/DiagnosticsRepository.kt`
- **User-Visible Impact:** Sluggish/hanging screens offline, confusing error states when backend URL is malformed or placeholder.
- **Fix Implemented:** Upgraded `ConnectivityObserver` to require `NET_CAPABILITY_INTERNET` AND (`NET_CAPABILITY_VALIDATED` or local transport check) + explicit `hasValidatedInternet`; short-circuited `ensureAuthenticated()` immediately when offline or placeholder URL; added URL sanitizer/validator (`normalizeAndValidateBackendUrl`) in `ApiClientProvider` & `MainViewModel.updateBackendUrl` rejecting malformed URLs cleanly with user feedback; allowed local LAN/`127.0.0.1`/`10.0.2.2` backend probing in `DiagnosticsRepository`.
- **Verification Performed:** Unit tests verifying Connectivity / URL normalization / offline fast-fail and live OkHttp/Retrofit HTTP tests against local Uvicorn.

---

### Issue 6 — Volatile Anonymous Auth Generation, Onboarding Sync Pollution & Local Chat Wipe
- **Problem:**
  - Fresh installs offline immediately showed `"1 offline update(s) waiting to sync"` on the dashboard before the user edited anything.
  - Unauthenticated calls generated a new volatile random phone number on every retry without saving it.
  - Calling `syncFromServer()` deleted unsynced offline conversation turns (`db.conversationDao().clearAll()`).
- **Root Cause:**
  - `MainViewModel.selectLanguage()` and `savePermissionsReview()` queued `ProfileUpdateRequestDto` into `pending_sync_actions` even when user had no server account or had not finished onboarding.
  - `AuthRepository.ensureAuthenticated()` generated `"9000${random}"` locally on each attempt without persisting it until after HTTP success, and attempted `login(..., "1234")` if `register` collided (`409`).
  - `VoiceAssistantRepository.syncFromServer()` unconditionally wiped `conversation_messages` with server rows.
- **Affected Files:**
  - `android/app/src/main/java/com/agrivoice/ai/data/repository/Repositories.kt`
  - `android/app/src/main/java/com/agrivoice/ai/ui/viewmodel/MainViewModel.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/local/UserPreferencesStore.kt`
- **User-Visible Impact:** Spurious `"pending sync"` notifications on fresh install, lost offline assistant messages upon reconnecting, and auth collisions.
- **Fix Implemented:** Persisted generated guest phone before registration attempts (`ensureDevicePhone()`), skipped remote profile queuing during offline first-run onboarding unless a session already exists (while syncing complete preferences on first successful registration/startup), and avoided wiping local conversation rows if pending assistant messages await sync (replaying pending queue first before refreshing).
- **Verification Performed:** Tested session startup, offline onboarding, queued sync replay, and account deletion flows.

---

### Issue 7 — Incomplete Offline-First Fallbacks (Mandi Cache Filtering/Compare, Crop Consultation, Voice Assistant, Irrigation, Knowledge & Schemes)
- **Problem:** Entering the app offline (especially on a fresh install or with a new filter) broke Mandi filtering/comparison, Crop Doctor follow-up consultation, Voice Assistant farming Q&A, Irrigation calculations, Farming Knowledge, Schemes, and left Home Dashboard without Mandi summary & refresh controls.
- **Root Cause:**
  - `MandiRepository` looked up only exact `filterKey = "$commodity|$state|$market"` in Room instead of filtering & comparing across all cached `MandiCacheEntity` entries.
  - `CropDoctorViewModel.askConsultationQuestion()` and `VoiceAssistantRepository.ask()` only supported greetings offline; non-greeting agricultural questions failed with network errors.
  - `IrrigationRepository`, `KnowledgeRepository`, and `SchemesRepository` failed outright if backend & Room cache were both empty, with zero local agronomy calculation or bundled baseline.
  - `HomeDashboardScreen.kt` displayed Weather and Alerts, but had no Mandi Summary card or top-bar Refresh button.
- **Affected Files:**
  - `android/app/src/main/java/com/agrivoice/ai/data/local/Daos.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/repository/Repositories.kt`
  - `android/app/src/main/java/com/agrivoice/ai/ml/` / `OfflineAgronomyEngine.kt`
  - `android/app/src/main/java/com/agrivoice/ai/ui/screens/HomeDashboardScreen.kt`
  - `android/app/src/main/java/com/agrivoice/ai/ui/navigation/AgriNavGraph.kt`
- **User-Visible Impact:** Offline users could not filter previously cached mandi prices, compare markets, get irrigation advice, consult Crop Doctor follow-ups, or view baseline schemes/knowledge on fresh installs.
- **Fix Implemented:**
  - Added `MandiCacheDao.getAll()` + local offline filtering (by commodity/state/market) and offline `compareMarkets()` computed strictly from cached records.
  - Built deterministic `OfflineAgronomyEngine` providing crop-consultation answers (grounded in Crop Doctor results + bundled registry), offline multilingual responses (`en`, `te`, `hi`) for core intents, explainable local irrigation calculations (using soil/method/crop/stage + `WeatherCacheDao` when present), and verified bundled fallback articles & `.gov.in` schemes tagged `Bundled Offline Reference`.
  - Added Mandi summary card + Refresh action on `HomeDashboardScreen`.
- **Verification Performed:** Verified offline user-journey tests across fresh Room/in-memory repositories with zero network access.

---

### Issue 8 — Rotation / State Loss Across Compose Screens & Missing Structured Telemetry
- **Problem:** Rotating the device cleared user input fields (`commodity`, `market`, `cropType`, `symptoms`, `soil`, `method`, `backendUrl`) and `SplashScreen` navigation state; backend lacked request-ID & latency/provider logging and Android Diagnostics omitted ONNX model and permission readiness.
- **Root Cause:** Screens used `remember { mutableStateOf(...) }` instead of `rememberSaveable { ... }`; FastAPI lacked request-ID observability middleware; `DiagnosticsSnapshot` omitted ONNX model and runtime permission statuses.
- **Affected Files:**
  - `android/app/src/main/java/com/agrivoice/ai/ui/screens/*.kt`
  - `android/app/src/main/java/com/agrivoice/ai/data/repository/DiagnosticsRepository.kt`
  - `android/app/src/main/java/com/agrivoice/ai/ui/screens/DiagnosticsScreen.kt`
  - `backend/app/main.py`
- **User-Visible Impact:** Lost form inputs on screen rotation and harder field debugging when ONNX assets or permissions are missing.
- **Fix Implemented:** Migrated screen input state to `rememberSaveable`, added FastAPI structured request telemetry (`X-Request-ID`, endpoint, status, duration ms, db backend, provider without PII/tokens), and added ONNX model status + runtime permission checks to Android `DiagnosticsScreen`.
- **Verification Performed:** Verified via updated backend & Android test suites and live HTTP diagnostics check.
