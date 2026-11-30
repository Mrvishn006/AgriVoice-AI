# AgriVoice AI — Hackathon Submission Index

**Project Name:** AgriVoice AI  
**Selected Hackathon Theme:** **LIVELIHOODS AND SMALL BUSINESS**  
**Repository:** https://github.com/Mrvishn006/AgriVoice-AI.git  
**Target Users:** Indian farmers, especially smallholders with limited digital literacy who prefer speaking naturally in Telugu, Hindi, or English.  
**Primary Demonstration Platform:** Mobile-first **Next.js 15 PWA** + **Python FastAPI** backend (with **Kotlin Jetpack Compose Android** preserved and verified via Gradle).

---

## Submission Package Directory Map

| Deliverable | File Path | Status |
|---|---|---|
| **Editable Pitch Deck (PPTX)** | `submission/AgriVoice_AI_Pitch_Deck.pptx` | Created (`1,712,987` bytes, 10 slides) |
| **Final Pitch Deck PDF** | `submission/AgriVoice_AI_Pitch_Deck.pdf` | Exported & verified (`1,276,578` bytes, 10 readable pages) |
| **Demo Narration Script (≤3 min)** | `submission/demo/AgriVoice_AI_Demo_Script.md` | Created |
| **Demo Recording Checklist** | `submission/demo/AgriVoice_AI_Recording_Checklist.md` | Created |
| **Demo Scene & Shot Plan** | `submission/demo/AgriVoice_AI_Scene_Plan.md` | Created |
| **Live Website & Deploy Status** | `submission/LIVE_DEMO_LINK.md` | Documented (`BLOCKED` on public cloud host; local PWA verified) |
| **GitHub Submission Summary** | `submission/GITHUB_SUBMISSION.md` | Created |
| **Final Verification Report** | `submission/FINAL_VERIFICATION_REPORT.md` | Created from saved logs |
| **System Architecture Diagram** | `submission/architecture/system_architecture.png` | Generated & visually verified |
| **Core Voice Journey Diagram** | `submission/architecture/voice_first_journey.png` | Generated & visually verified |
| **Live Web PWA Screenshots (8)** | `submission/screenshots/01_home_voice_first_mobile.png` ... `08_diagnostics_live_monitor.png` | Captured from live Playwright Chromium + FastAPI |
| **Raw Test Logs (8 files)** | `submission/test-results/` | Saved (`pytest`, `ruff`, `tsc`, `eslint`, `vitest`, `next build`, `playwright`, `gradlew`) |

---

## Core Voice-First End-to-End Flow Implemented

1. **First-Screen Voice Identity:** Landing hero centers **Vani Voice Orb** with 1-tap **తెలుగు (Telugu)**, **हिन्दी (Hindi)**, and **English** pills plus a clickable Telugu cotton sample query (`"వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"`).
2. **Multilingual Speech Capture & NLU:** Captures natural voice via browser Web Speech API (`SpeechRecognition`) and runs Unicode/Tenglish/Hinglish word-boundary NLU (`assistant_service.py` / `offline-engine.ts`) extracting Crop, Market, State, and `market_price` intent without false substring matches.
3. **Genuine AGMARKNET Lookup & Honest Status:** Queries `data.gov.in` official OGD feeds with fast-fail protection on `429`/timeout and validated SQL/IndexedDB cache fallback, displaying structured cards (**Crop**, **Market**, **Min / Modal / Max Price**, **Date**, **Source**, and **LIVE OFFICIAL DATA / PUBLIC DATA / CACHED / HISTORICAL / UNAVAILABLE**).
4. **Spoken Regional Output & Follow-Ups:** Speaks answers aloud via Web `SpeechSynthesis` (and Android `TextToSpeech` / optional Sarvam TTS) and handles offline mode, unclear speech, missing crops/markets, and API outages without fabricating prices.

---

## Honest Blockers Requiring User Action

1. **Public Cloud Website Deployment (`BLOCKED`):** No public cloud CLI/credentials (`docker`, `vercel`, `railway`, `fly`, `wrangler`, VPS SSH, or TLS domain) are available in this workspace. Production Docker Compose, Nginx TLS, and environment templates are ready in `deploy/`.
2. **Screen Recording & YouTube Upload (`BLOCKED`):** No screen recorder (`ffmpeg` / OBS) or YouTube OAuth session exists in this environment. Follow `submission/demo/AgriVoice_AI_Recording_Checklist.md` to record and upload the ≤3-minute unlisted video.
3. **Physical Android Device Run (`BLOCKED`):** `adb` / physical smartphone is absent; JVM build, lint, unit tests, and `app-debug.apk` passed cleanly.
