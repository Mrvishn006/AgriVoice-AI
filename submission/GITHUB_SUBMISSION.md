# AgriVoice AI — GitHub Repository Submission Record

- **Public Repository URL:** https://github.com/Mrvishn006/AgriVoice-AI
- **Git Clone URL:** `https://github.com/Mrvishn006/AgriVoice-AI.git`
- **Default Branch:** `main`
- **Visibility:** Public (`isPrivate: false`, verified via `gh repo view Mrvishn006/AgriVoice-AI`)
- **Latest Verified Push:** `65b477f..1eff94a  main -> main` (`47 files changed, 1191 insertions(+), 141 deletions(-)`)
- **History Policy:** Fast-forward push on `main`; zero force-pushes, zero branch deletions.

---

## Key Updates Included in Submission Push (`1eff94a`)

1. **Core Voice-First Farmer Flow (`web/` + `backend/`):**
   - Hero screen (`web/src/app/page.tsx`) upgraded with 1-tap **తెలుగు / हिन्दी / English** pills and Telugu cotton query trigger (`"వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"`).
   - Assistant screen (`web/src/app/assistant/page.tsx`) renders structured Mandi Price Cards (**Crop**, **Market**, **Min/Modal/Max**, **Date**, **Source**, **Status**, and honest fallback notices) alongside spoken TTS responses.
   - Backend NLU (`backend/app/services/assistant_service.py`) upgraded with Telugu/Hindi crop & market aliases, `_is_unclear_input`, word-boundary `_contains_term` matching, tiered AGMARKNET fallback, and fast-fail 429/timeout protection in `agmarknet.py` / `data_gov_csv.py`.
2. **Documentation & Security Hygiene:**
   - Updated root `README.md` with Core Voice-First Journey, live Web PWA screenshots, architecture diagrams, honest limitations, and verified test numbers.
   - Added `!deploy/.env.production.example` exception to `.gitignore` and committed clean template while excluding `.env`, `backend/.env`, `*.db`, `*.apk`, `node_modules/`, and `web/public/ort/`.
   - Verified zero exposed API keys or credentials via repository-wide regex scan prior to commit.
3. **Complete `submission/` Bundle:**
   - Pitch Deck (`AgriVoice_AI_Pitch_Deck.pptx` & 10-page `AgriVoice_AI_Pitch_Deck.pdf`).
   - 3-minute YouTube demonstration kit (`submission/demo/`).
   - 8 Web PWA screenshots (`submission/screenshots/`) & 2 architecture diagrams (`submission/architecture/`).
   - Saved test execution logs (`submission/test-results/`), deployment status (`LIVE_DEMO_LINK.md`), and verification report (`FINAL_VERIFICATION_REPORT.md`).
