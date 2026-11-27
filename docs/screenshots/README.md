# Application Screenshots (`docs/screenshots/`)

> **Status:** `0` screenshots have been captured automatically because no physical Android phone (`adb devices -l` returned 0 devices) and no Android emulator AVD were connected during repository preparation. No mockups or synthetic images have been added.

## Required Screenshot Filenames
Capture genuine UI screenshots (using non-PII demonstration data and no visible secrets, tokens, or personal phone numbers):

| Filename | Screen in `android/.../ui/screens/` |
|---|---|
| `01-splash.png` | `SplashScreen.kt` |
| `02-onboarding.png` | `OnboardingScreen.kt` |
| `03-language-selection.png` | `LanguageSelectionScreen.kt` |
| `04-login.png` | `ProfileSettingsScreen.kt` / `EmailOtpLoginScreen.kt` |
| `05-home-dashboard.png` | `HomeDashboardScreen.kt` |
| `06-voice-assistant.png` | `VoiceAssistantScreen.kt` |
| `07-crop-doctor.png` | `CropDoctorScreen.kt` |
| `08-weather.png` | `WeatherDashboardScreen.kt` |
| `09-mandi-prices.png` | `MandiPricesScreen.kt` |
| `10-irrigation-advisor.png` | `IrrigationAdvisorScreen.kt` |
| `11-farming-knowledge.png` | `FarmingKnowledgeScreen.kt` |
| `12-government-schemes.png` | `GovernmentSchemesScreen.kt` |
| `13-profile-settings.png` | `ProfileSettingsScreen.kt` |
| `14-diagnostics.png` *(optional)* | `DiagnosticsScreen.kt` |

## Exact Steps to Capture on Your Samsung Android Phone

### 1. Prepare Your PC & Samsung Phone
1. On your Samsung phone: **Settings -> About phone -> Software information -> tap Build number 7 times**, then enable **Developer options -> USB debugging**.
2. Connect the phone via USB and accept the **"Allow USB debugging"** RSA prompt.
3. Verify the phone is detected and forward port `8000` so the app talks to your local FastAPI backend:
   ```powershell
   cd backend
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
   In a second PowerShell window at the repo root:
   ```powershell
   $adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
   & $adb devices -l
   & $adb reverse tcp:8000 tcp:8000
   & $adb install -r android\app\build\outputs\apk\debug\app-debug.apk
   ```
4. Inside AgriVoice AI -> **Profile Settings** -> **Backend Server Connection**, set Base URL to `http://127.0.0.1:8000/` and tap **Update & Test Server Connection**.

### 2. Capture Crisp Lossless Screenshots via ADB
Navigate to each screen on your Samsung phone (avoid entering any personal email/phone numbers) and run the corresponding command from the repo root:

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb exec-out screencap -p > docs/screenshots/01-splash.png
& $adb exec-out screencap -p > docs/screenshots/02-onboarding.png
& $adb exec-out screencap -p > docs/screenshots/03-language-selection.png
& $adb exec-out screencap -p > docs/screenshots/04-login.png
& $adb exec-out screencap -p > docs/screenshots/05-home-dashboard.png
& $adb exec-out screencap -p > docs/screenshots/06-voice-assistant.png
& $adb exec-out screencap -p > docs/screenshots/07-crop-doctor.png
& $adb exec-out screencap -p > docs/screenshots/08-weather.png
& $adb exec-out screencap -p > docs/screenshots/09-mandi-prices.png
& $adb exec-out screencap -p > docs/screenshots/10-irrigation-advisor.png
& $adb exec-out screencap -p > docs/screenshots/11-farming-knowledge.png
& $adb exec-out screencap -p > docs/screenshots/12-government-schemes.png
& $adb exec-out screencap -p > docs/screenshots/13-profile-settings.png
& $adb exec-out screencap -p > docs/screenshots/14-diagnostics.png
```

### 3. Add Screenshots to GitHub
After verifying none contain private information:
```powershell
git add docs/screenshots/*.png README.md
git commit -m "docs: add real Samsung device screenshots"
git push origin main
```
