# AgriVoice AI — Web PWA E2E Verification Report

## Summary of Executed Checks (All Observed Clean Passes)

| Verification Layer | Command / Harness | Scope | Outcome |
|---|---|---|---|
| **TypeScript Static Check** | `cd web && npm run typecheck` | Full `web/src` & `web/tests` | **PASSED** (`0` errors) |
| **ESLint (Strict Zero-Warning)** | `cd web && npm run lint` | `eslint . --max-warnings=0` | **PASSED** (`0` warnings, `0` errors) |
| **Vitest Unit & Component Tests** | `cd web && npm run test` | `offline-and-onnx.test.ts` (4), `ui-components.test.tsx` (1) | **PASSED** (`5/5 passed` in `1.58s`) |
| **Next.js Production Build** | `cd web && npm run build` | `copy-ort-wasm.mjs` + `next build` (13 routes) | **PASSED** (`13/13` static pages built) |
| **Playwright Live Chromium E2E** | `npx playwright test` vs live `uvicorn` (`:8000`, SQLite + public AGMARKNET fallback) + `next start` (`:3000`) | 6 end-to-end tests + 54 viewport/route layout assertions | **PASSED** (`6/6 passed` in `28.5s`) |
| **Backend Pytest Regression** | `cd backend && python -m pytest -v` | 36 FastAPI backend integration/unit tests | **PASSED** (`36/36 passed` in `17.94s`) |

---

## Playwright End-to-End Scenarios Verified

1. **PWA Manifest, Icons, Service Worker & Onboarding Flow (`1.5s`)**
   - Verified `GET /manifest.webmanifest` returns HTTP `200`, `name` includes `"AgriVoice AI"`, and `display: "standalone"`.
   - Verified `GET /icons/icon-192.svg` returns HTTP `200`.
   - Confirmed Service Worker (`/sw.js`) registers cleanly in Chromium with zero uncaught `pageerror` events.
   - Completed first-run onboarding language selection (`English`) and dismissed the onboarding card cleanly after `IndexedDB` preference hydration (`data-prefs-ready="true"`).

2. **Responsive Overflow Check Across Mobile, Tablet, and Desktop (`10.3s`)**
   - Checked all 9 application routes (`/`, `/assistant`, `/crop-doctor`, `/mandi`, `/weather`, `/irrigation`, `/knowledge`, `/schemes`, `/profile`) across 6 viewports (`360x780`, `390x844`, `430x932`, `768x1024`, `1366x768`, `1920x1080`) = **54 route/viewport checks**.
   - Asserted `document.documentElement.scrollWidth <= window.innerWidth + 1` on every single viewport/route combination with zero horizontal overflow.

3. **Assistant Q&A, Reload Persistence & History Clear (`6.3s`)**
   - Submitted a real farming query on `/assistant` (`"What is the best fertilizer schedule for paddy?"`) via FastAPI `/api/v1/assistant/ask` (`rule_based` provider).
   - Verified message appearance, persisted across full page `reload()`, triggered clear confirmation modal (`Clear` -> `Confirm Clear`), and confirmed removal.

4. **Crop Doctor Browser ONNX WASM Inference & OOD Rejection (`2.6s`)**
   - Uploaded a synthesized dark/blank `224x224` PNG -> clicked `"Scan Offline in Browser (ONNX WASM)"` -> verified low-brightness / OOD rejection guard triggered cleanly.
   - Uploaded a textured green leaf `224x224` PNG -> executed real in-browser MobileNetV3 (`crop_doctor_model.onnx`, `onnxruntime-web` WASM from `/ort/`) inference -> verified result confidence and provider badge rendered cleanly.

5. **Mandi, Weather, Irrigation, Knowledge Bookmark & Schemes (`4.2s`)**
   - `/mandi`: Searched `Cotton` and exercised `"Compare Mandis"`.
   - `/weather`: Searched `"Warangal"` via Open-Meteo geocoding + forecast flow.
   - `/irrigation`: Calculated smart schedule for `Cotton` crop and rendered `"Irrigation Recommendation"`.
   - `/knowledge`: Verified seeded agronomy guides rendered and toggled an offline `IndexedDB` bookmark.
   - `/schemes`: Verified seeded schemes (`PM-KISAN` / `PMFBY`) rendered with valid external `https://` official `.gov.in` links.

6. **Profile Theme Switch, Live Backend Readiness & Offline Resilience (`2.6s`)**
   - Toggled `dark` and `light` theme modes on `/profile` and asserted `<html>` `.dark` class transitions.
   - Clicked `"Check Live"` (`/health/ready`) against live `uvicorn` and confirmed `"FastAPI + Database (sqlite)"` and `"live_agmarknet"` appeared.
   - Simulated `context.setOffline(true)` -> verified top connection pill switched to `OFFLINE` -> navigated offline to `/irrigation` -> ran offline irrigation calculation -> restored `context.setOffline(false)` and confirmed recovery.

---

## Honest Verification Boundaries

- All Playwright browser checks ran on headless/desktop **Playwright Chromium** across mobile (`360px`–`430px`), tablet (`768px`), and desktop (`1366px`–`1920px`) viewports; physical Android/iOS Safari touchscreens, hardware camera sensors, GPS chips, and hardware microphones were not connected in this automated run.
- Browser Web Speech API (`SpeechRecognition`) and PWA `"Add to Home Screen"` OS install prompts vary by browser vendor and require HTTPS (or `localhost`/`127.0.0.1`) in production.
