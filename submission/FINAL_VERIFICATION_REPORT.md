# AgriVoice AI — Final Testing & Verification Report

**Project:** AgriVoice AI (`LIVELIHOODS AND SMALL BUSINESS`)  
**Primary Demo Target:** Web PWA (`Next.js 15.5.29` + `FastAPI`)  
**Preserved Secondary Target:** Native Android (`Kotlin` / `Jetpack Compose`)

> **Verification Integrity Policy:** Every pass/fail result below comes directly from executed commands saved in `submission/test-results/`. Anything requiring unavailable hardware, cloud credentials, or external tools is explicitly marked **BLOCKED** or **NOT TESTED**.

---

## 1. Summary Scorecard

| Component / Area | Check Executed | Outcome | Evidence File |
|---|---|---|---|
| **Backend Static Lint** | `python -m ruff check app --select E,F,W --ignore E501` | **PASSED** (`All checks passed!`) | `submission/test-results/backend_ruff.txt` |
| **Backend Unit & API Suite** | `python -m pytest -v` (`backend/tests/`) | **PASSED** (`46 passed, 1 warning in 44.16s`) | `submission/test-results/backend_pytest.txt` |
| **Web TypeScript Check** | `npm run typecheck` (`tsc --noEmit`) | **PASSED** (`0` errors, exit `0`) | `submission/test-results/web_typecheck.txt` |
| **Web ESLint** | `npm run lint` (`eslint . --max-warnings=0`) | **PASSED** (`0` warnings/errors, exit `0`) | `submission/test-results/web_lint.txt` |
| **Web Unit & Component Tests** | `npm run test` (`vitest run`) | **PASSED** (`3 passed (3)` files, `10 passed (10)` tests, `4.29s`) | `submission/test-results/web_vitest.txt` |
| **Web Production Build** | `npm run build` (`copy-ort-wasm.mjs && next build`) | **PASSED** (`14/14` static App Router pages compiled in `4.7s`) | `submission/test-results/web_build.txt` |
| **Web Playwright E2E Suite** | `npm run test:e2e` (Chromium `360px`–`1920px` vs live `uvicorn` + `next start`) | **PASSED** (`8 passed (42.7s)`) | `submission/test-results/web_playwright.txt` |
| **Android Gradle Lint + Unit + APK** | `.\gradlew.bat lintDebug testDebugUnitTest assembleDebug --no-daemon` | **PASSED** (`BUILD SUCCESSFUL in 56s`, `app-debug.apk` `140,287,832` bytes) | `submission/test-results/android_gradle.txt` |
| **Pitch Deck Export & Readability** | `build_pitch_deck.py` + PowerPoint COM PDF export + `pypdf` | **PASSED** (`10` slides PPTX `1.71 MB` + PDF `1.28 MB`) | `submission/AgriVoice_AI_Pitch_Deck.pdf` |
| **Android Physical Device Testing** | Real handset instrumentation / GPS / hardware Mic & CameraX | **BLOCKED / NOT TESTED** (`adb` absent, `0` connected devices) | — |
| **Public Cloud Website Deployment** | Live HTTPS cloud deploy via Docker / PaaS CLI | **BLOCKED** (`docker`, `vercel`, `railway`, `fly`, `wrangler` CLIs/credentials absent) | `submission/LIVE_DEMO_LINK.md` |
| **YouTube Demo Recording & Upload** | Screen recording & public/unlisted YouTube URL | **BLOCKED** (`ffmpeg`/recorder & YouTube auth absent; script/checklists ready) | `submission/demo/` |

---

## 2. Core Voice-First Journey & Edge-Case Matrix (Verified in Pytest + Playwright)

| # | Test Scenario | Tested Layer(s) | Observed Result |
|---|---|---|---|
| 1 | **Telugu Query** (`"వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"`) | Backend `test_core_voice_journey_7_edge_cases` + Playwright Test 8 (mobile & desktop) | **PASSED** — Detects Telugu + Cotton + Warangal + Telangana; returns structured AGMARKNET Cotton price card (e.g. Bhadrachalam/Mancherial APMC Telangana ₹9,200/₹9,000 when Warangal direct arrivals are absent, with honest fallback notice + TTS call triggered). |
| 2 | **Hindi Query** (`"वारंगल मंडी में कपास का भाव क्या है?"`) | Backend Pytest + Playwright Test 8 (UI language pill + follow-up) | **PASSED** — Detects Hindi; answers in Hindi script grounded in verified AGMARKNET records + structured card. |
| 3 | **English Query** (`"What is the cotton price in Warangal market?"`) | Backend Pytest + Playwright Test 8 | **PASSED** — Returns structured card (`Crop`, `Market`, `Min/Modal/Max`, `Date`, `Source`, `Status`) and spoken TTS summary. |
| 4 | **Unclear / Invalid Input** (`"???"`) | Backend Pytest (`_is_unclear_input`) + Playwright Test 8 | **PASSED** — Rejects ambiguous input honestly and prompts farmer to speak clearly without guessing prices or running false crop queries. |
| 5 | **Internet Unavailable (Offline Mode)** | Web `api-client.ts` IndexedDB fallback + Playwright Test 6 & Test 8 | **PASSED** — Serves cached non-demo IndexedDB mandi entries labeled `CACHED` when offline, or honest `UNAVAILABLE` message if no matching market is cached. |
| 6 | **Government AGMARKNET API Outage / Rate Limit (`429`)** | Backend `agmarknet.py` / `data_gov_csv.py` + Pytest `test_mandi_adapters.py` | **PASSED** — Fast-fails cleanly on `429`/timeout (`6s` bound, no redundant fallback storm), falling back to validated DB cache or honest `UNAVAILABLE`. |
| 7 | **Unknown Crop or Market** (`"dragonfruit in Atlantis"`) | Backend Pytest (`_contains_term` boundary fix) + Playwright Test 8 | **PASSED** — Returns honest `UNAVAILABLE` notice explaining the crop/market is missing; never matches `"rice"` inside `"price"` or fabricates figures. |

---

## 3. Verification Details & Warnings Observed

- **Backend Pytest Warning:** `1 warning` — `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` (`46/46` assertions passed).
- **Web Build Notice:** Next.js `15.5.29` logged a non-fatal lockfile root notice (`C:\Users\vishn\package-lock.json` detected alongside `web/package-lock.json`); build succeeded cleanly across all `14/14` static pages.
- **External Live AGMARKNET Rate Limits:** During live tests, `api.data.gov.in` using public catalog key periodically returned HTTP `429` (`Rate limit exceeded`), triggering our verified SQL cache / `CACHED` status fallback while preserving authentic 2026-11-28 / 2026-11-29 AGMARKNET records already synced in local DB.
- **Browser Web Speech Caveat:** Playwright verifies UI voice state transitions and calls `window.speechSynthesis.speak` via a browser spy; physical acoustic microphone capture in Chrome requires interactive user gesture + HTTPS (or `localhost`).
