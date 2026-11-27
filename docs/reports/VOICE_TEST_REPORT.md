# VOICE TEST REPORT — AGRIVOICE AI

## 1. Backend Voice & Assistant Pytest Coverage (`backend/tests/test_voice_and_assistant.py`)
All 3 tests in `test_voice_and_assistant.py` passed (`pytest -v`):
- `test_multiturn_cotton_yellow_leaves_conversation_flow`: Verified multi-turn context retention and structured follow-up questions for cotton leaf yellowing.
- `test_telugu_and_hindi_voice_responses_preserve_language`: Verified Telugu (`te`) and Hindi (`hi`) requests return responses and `bcp47_locale` tags (`te-IN`, `hi-IN`).
- `test_voice_transcribe_honest_unconfigured_fallback`: Verified `/api/v1/voice/transcribe` honestly reports unavailable cloud STT when `SARVAM_API_KEY` / cloud STT keys are absent rather than fabricating a transcript.

## 2. Android Voice Unit Coverage
- [`LanguageRegistryTest.kt`](file:///c:/Users/vishn/Desktop/Hackthon/android/app/src/test/java/com/agrivoice/ai/LanguageRegistryTest.kt) (2 tests passed): Verified all 23 supported languages (22 scheduled Indian languages + English) and priority `en`, `te`, `hi` BCP-47 mappings.
- [`VoiceAssistantViewModelTest.kt`](file:///c:/Users/vishn/Desktop/Hackthon/android/app/src/test/java/com/agrivoice/ai/VoiceAssistantViewModelTest.kt) (4 tests passed):
  - `askQuestionPopulatesConversationAndSpeakEvent`
  - `cloudAudioFallbackTranscribesAndAsksAssistant`
  - `blankQuestionAndApiFailureShowFriendlyErrors`
  - `clearHistoryCancelsInFlightSpeakEvent` (verifies monotonic `requestSeq` prevents stale `latestAnswerToSpeak` emission after `clearHistory()`).

## 3. Code-Level Hardening Applied
- `VoiceAssistantScreen.kt` tracks `lastSpokenAnswerKey` so duplicate Compose recompositions cannot trigger double TTS playback.
- `VoiceInputManager.kt`, `VoiceOutputManager.kt`, and `AudioClipRecorder.kt` log failures via `android.util.Log.w` instead of swallowing exceptions.

## 4. Device Microphone / TTS Gap (Unverified Locally)
- Android `SpeechRecognizer`, `MediaRecorder` (`AudioClipRecorder`), and `TextToSpeech` hardware audio output could not be executed live because no physical Android device or emulator AVD is attached in this environment.
