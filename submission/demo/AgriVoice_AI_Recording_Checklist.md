# AgriVoice AI — YouTube Demo Recording Checklist

Use this checklist before and during recording to ensure a crisp, authentic, sub-3-minute demonstration with zero fabricated data.

---

## 1. Pre-Recording Environment Setup
- [ ] **Start Backend (FastAPI):**
  ```powershell
  cd C:\Users\vishn\Desktop\Hackthon\backend
  python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- [ ] **Start Web PWA (Production Build):**
  ```powershell
  cd C:\Users\vishn\Desktop\Hackthon\web
  npm run build && npm run start
  ```
- [ ] **Verify Health Endpoints:**
  - Open `http://127.0.0.1:8000/health/live` -> `{"status": "live"}`
  - Open `http://127.0.0.1:8000/health/ready` -> `database: "ok"`, `storage: "ok"`, `weather_provider: "reachable"`
- [ ] **Browser & Audio Setup:**
  - Use **Google Chrome** or **Microsoft Edge** (desktop or mobile DevTools responsive view) so `Web Speech API` (`SpeechRecognition` + `speechSynthesis`) works natively.
  - Grant **Microphone** permission to `http://127.0.0.1:3000` before starting the take.
  - Test system audio / speaker output so the screen recorder captures both your microphone voice and Vani's TTS spoken response.
  - Verify Telugu (`te-IN`) / Indian English (`en-IN`) OS voice output in `/assistant` -> **Voice Settings** -> **Test Voice**.
- [ ] **Clean Screen & Privacy Check:**
  - Hide bookmarks bar, desktop notifications, terminal `.env` files, and personal browser tabs.
  - Use 1280×720 or 1920×1080 recording canvas (or split-screen showing mobile 390×844 PWA preview alongside architecture/slides).

---

## 2. Recording Take Verification
- [ ] Total runtime is **under 3:00** (aim for **2:40 – 2:55**).
- [ ] **0:00–0:20:** Problem statement clearly framed for Indian farmers with limited digital literacy.
- [ ] **0:20–0:40:** AgriVoice AI home screen shown with 1-tap `తెలుగు` / `हिन्दी` / `English` pills and large **Tap & Speak** button.
- [ ] **0:40–1:40:** Live microphone query spoken in Telugu: `"వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"` -> transcript captured -> structured Mandi Price Card displayed (Crop, Market, Min, Max, Modal, Date, Source, Status) -> TTS spoken aloud.
- [ ] **1:40–2:15:** Follow-up voice/text query + secondary feature (**Crop Doctor** ONNX WASM leaf scan or **Weather / FAO-56 Irrigation**).
- [ ] **2:15–2:40:** Architecture overview & `/diagnostics` transparency shown.
- [ ] **2:40–3:00:** Clear conclusion tied to **Livelihoods and Small Business**.
- [ ] **Integrity Check:** Confirm no `DEMONSTRATION DATA` or fabricated price is shown anywhere in the live demo.

---

## 3. YouTube Upload & Submission Verification
- [ ] Export video as `MP4` (1080p or 720p H.264 + AAC audio).
- [ ] Upload to YouTube as **Unlisted** or **Public** (never Private, or judges cannot view it).
- [ ] Title: `AgriVoice AI — Voice-First Multilingual Farming Assistant (Hackathon Demo)`
- [ ] Description includes: GitHub repository link (`https://github.com/Mrvishn006/AgriVoice-AI`), tech stack summary, and timestamps matching the 6 sections above.
- [ ] Verify the published YouTube URL in an incognito browser window before pasting into `LIVE_DEMO_LINK.md` and the hackathon portal.
