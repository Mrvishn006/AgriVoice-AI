# AgriVoice AI — YouTube Demonstration Script (Max 3 Minutes)

**Target Duration:** 2 minutes 50 seconds (under the 3-minute hackathon limit)  
**Primary Demo Platform:** AgriVoice AI Web PWA (`http://127.0.0.1:3000`) backed by FastAPI (`http://127.0.0.1:8000`)  
**Languages Demonstrated:** Telugu (`te-IN`), English (`en-IN`), Hindi (`hi-IN`)  
**Theme:** Livelihoods and Small Business

---

## 0:00 – 0:20 | The Problem

**On-Screen Visual:**  
Show Slide 2 (Problem Statement) or a split visual of dense text-heavy agricultural portals vs. a farmer in the field.

**Narration (Voiceover):**  
> "Across India, millions of farmers rely on timely mandi prices, weather forecasts, and crop health advice to protect their livelihoods. Yet most agricultural portals are built around English text, complex menus, and keyboard forms — leaving farmers with limited digital literacy unable to access critical market information when they need it most."

---

## 0:20 – 0:40 | Introducing AgriVoice AI

**On-Screen Visual:**  
Open AgriVoice AI Home screen (`/`). Highlight the voice-first hero card, the one-tap language pills (**తెలుగు**, **हिन्दी**, **English**), and the large **Tap & Speak** microphone launch button.

**Narration (Voiceover):**  
> "Meet AgriVoice AI — a voice-first, multilingual agricultural companion built for Indian farmers. Instead of navigating complicated menus, a farmer simply picks Telugu, Hindi, or English in one tap and speaks naturally. AgriVoice AI runs as an installable Progressive Web App for instant access and also ships as a native Android Jetpack Compose application."

---

## 0:40 – 1:40 | Core Live Telugu Voice Journey & Real Mandi Price Retrieval

**On-Screen Visual:**  
1. Tap **తెలుగు** on the first screen and tap **Tap & Speak** to enter the Voice Companion (`/assistant`).
2. Show the large interactive Voice Orb and tap it (or speak clearly into the microphone).
3. Speak the Telugu query: **"వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"** *(What is the cotton price in Warangal market?)*
4. Show the live interim transcript, server processing, the **Structured Mandi Price Card**, and the spoken Telugu TTS answer.

**Narration (Voiceover):**  
> "Let's test the core voice-first journey in Telugu. After selecting తెలుగు, the farmer taps the large microphone orb and asks naturally: *'వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?'* — 'What is the cotton price in Warangal market?'
>
> Web Speech API captures the Telugu speech and sends it to our FastAPI backend. Our multilingual NLU extracts the crop — Cotton — the market — Warangal, Telangana — and the market-price intent. The backend queries the official Government of India AGMARKNET dataset on `data.gov.in` and our validated SQL cache.
>
> Look at the result card: it displays the crop name, market name, Minimum, Modal, and Maximum prices per quintal, the official data date, the source attribution, and an honest status badge — `LIVE OFFICIAL DATA`, `CACHED`, `HISTORICAL`, or `UNAVAILABLE`. We never fabricate prices: if Warangal has no arrivals in today's feed, AgriVoice AI says so honestly and shows the nearest verified official AGMARKNET record or an `UNAVAILABLE` notice. And immediately, Vani speaks the answer back aloud in natural Telugu."

---

## 1:40 – 2:15 | Follow-Up Conversation & Offline-Capable Crop Doctor

**On-Screen Visual:**  
1. Ask a natural follow-up question in Hindi or English (e.g., *"वारंगल मंडी में कपास का भाव क्या है?"* or *"My paddy leaves are turning yellow"*).
2. Switch to **Crop Doctor** (`/crop-doctor`) and upload a real leaf photo, running **Scan Offline in Browser (ONNX WASM)**.
3. Show the top-3 disease predictions, confidence level, safe next steps, and KVK advisory.

**Narration (Voiceover):**  
> "The farmer can continue asking follow-up questions naturally in Telugu, Hindi, or English without resetting the conversation.
>
> And AgriVoice AI goes beyond prices. Using our **Crop Doctor**, a farmer can capture or upload a leaf photograph and run an open-licensed 35-class MobileNetV3-Small ONNX model directly inside the browser or Android device — even without internet — with out-of-distribution rejection on dark or non-leaf frames and safe KVK-first guidance."

---

## 2:15 – 2:40 | Technology & Accessibility Architecture

**On-Screen Visual:**  
Switch briefly to the Architecture diagram (`submission/architecture/system_architecture.png` or Pitch Deck Slide 7) and `/diagnostics` Live Data Monitor.

**Narration (Voiceover):**  
> "Under the hood, AgriVoice AI combines a Next.js TypeScript PWA, IndexedDB offline caching, Service Worker offline support, a FastAPI Python backend with MySQL 8.0 / SQLite persistence, keyless Open-Meteo weather with FAO-56 ET₀ irrigation scheduling, and AGMARKNET OGD market adapters. Every data point is strictly classified as Live API, Local AI Inference, Cached Historical, or Unavailable."

---

## 2:40 – 3:00 | Conclusion & Impact

**On-Screen Visual:**  
Return to AgriVoice AI Home / Voice Orb screen or Pitch Deck Slide 10.

**Narration (Voiceover):**  
> "By making voice the primary interface and backing every answer with transparent, verifiable public data, AgriVoice AI empowers Indian farmers — regardless of literacy or connectivity — to make fairer selling and farming decisions. Thank you for watching AgriVoice AI."
