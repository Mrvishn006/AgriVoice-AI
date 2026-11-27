import base64
import logging
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import get_settings
from app.providers.languages import get_language_spec

logger = logging.getLogger(__name__)


@dataclass
class SpeechSynthesisResult:
    audio_base64: Optional[str]
    mime_type: Optional[str]
    language_code: str
    provider_used: str
    is_available: bool
    message: str


@dataclass
class SpeechTranscriptionResult:
    transcript: str
    detected_language: str
    confidence: Optional[float]
    provider_used: str
    is_available: bool
    message: str


class ConfigurableSpeechProvider:
    """
    Cloud Speech-to-Text fallback for uploaded audio clips.
    On Android, primary STT & TTS run natively via Android SpeechRecognizer & TextToSpeech
    for low latency and offline resilience, with this endpoint as an optional cloud backup.
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str,
        language_code: str,
    ) -> SpeechTranscriptionResult:
        lang_spec = get_language_spec(language_code)
        pref = self.settings.SPEECH_PROVIDER.lower().strip()

        if pref in ("auto", "sarvam") and self.settings.SARVAM_API_KEY:
            try:
                async with httpx.AsyncClient(timeout=25.0) as client:
                    files = {"file": (filename, audio_bytes, "audio/wav")}
                    data = {"language_code": lang_spec.bcp47_locale}
                    resp = await client.post(
                        "https://api.sarvam.ai/speech-to-text",
                        headers={"api-subscription-key": self.settings.SARVAM_API_KEY},
                        files=files,
                        data=data,
                    )
                    resp.raise_for_status()
                    body = resp.json()
                    return SpeechTranscriptionResult(
                        transcript=body.get("transcript", "").strip(),
                        detected_language=lang_spec.code,
                        confidence=body.get("confidence"),
                        provider_used="sarvam_stt",
                        is_available=True,
                        message="Transcribed via Sarvam AI STT.",
                    )
            except Exception as exc:
                logger.warning("Sarvam STT failed: %s", exc)

        if pref in ("auto", "openai") and self.settings.OPENAI_API_KEY:
            try:
                async with httpx.AsyncClient(timeout=25.0) as client:
                    files = {"file": (filename, audio_bytes, "audio/m4a")}
                    data = {"model": "whisper-1", "language": lang_spec.code}
                    resp = await client.post(
                        "https://api.openai.com/v1/audio/transcriptions",
                        headers={"Authorization": f"Bearer {self.settings.OPENAI_API_KEY}"},
                        files=files,
                        data=data,
                    )
                    resp.raise_for_status()
                    body = resp.json()
                    return SpeechTranscriptionResult(
                        transcript=body.get("text", "").strip(),
                        detected_language=lang_spec.code,
                        confidence=None,
                        provider_used="openai_whisper",
                        is_available=True,
                        message="Transcribed via OpenAI Whisper.",
                    )
            except Exception as exc:
                logger.warning("OpenAI Whisper STT failed: %s", exc)

        return SpeechTranscriptionResult(
            transcript="",
            detected_language=lang_spec.code,
            confidence=None,
            provider_used="on_device_recommended",
            is_available=False,
            message=(
                "Cloud STT API key is not configured on backend. "
                "Use Android on-device SpeechRecognizer or configure SARVAM_API_KEY / OPENAI_API_KEY in backend .env."
            ),
        )

    async def synthesize_speech(self, text: str, language_code: str) -> SpeechSynthesisResult:
        """
        Optional cloud Text-to-Speech via Sarvam AI (Bulbul v2) or OpenAI Audio Speech.
        Returns honest availability status when unconfigured so Android uses native TextToSpeech.
        """
        lang_spec = get_language_spec(language_code)
        pref = self.settings.SPEECH_PROVIDER.lower().strip()
        clean_text = text.strip()[:500]

        if pref in ("auto", "sarvam") and self.settings.SARVAM_API_KEY.strip():
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        "https://api.sarvam.ai/text-to-speech",
                        headers={"api-subscription-key": self.settings.SARVAM_API_KEY.strip()},
                        json={
                            "inputs": [clean_text],
                            "target_language_code": lang_spec.bcp47_locale,
                            "model": self.settings.SARVAM_TTS_MODEL,
                        },
                    )
                    resp.raise_for_status()
                    audios = resp.json().get("audios") or []
                    if audios:
                        return SpeechSynthesisResult(
                            audio_base64=str(audios[0]),
                            mime_type="audio/wav",
                            language_code=lang_spec.code,
                            provider_used="sarvam_tts",
                            is_available=True,
                            message="Synthesized via Sarvam AI TTS.",
                        )
            except Exception as exc:
                logger.warning("Sarvam TTS failed: %s", exc)

        if pref in ("auto", "openai") and self.settings.OPENAI_API_KEY.strip():
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        "https://api.openai.com/v1/audio/speech",
                        headers={"Authorization": f"Bearer {self.settings.OPENAI_API_KEY.strip()}"},
                        json={
                            "model": self.settings.OPENAI_TTS_MODEL,
                            "voice": "alloy",
                            "input": clean_text,
                            "response_format": "mp3",
                        },
                    )
                    resp.raise_for_status()
                    b64 = base64.b64encode(resp.content).decode("ascii")
                    return SpeechSynthesisResult(
                        audio_base64=b64,
                        mime_type="audio/mpeg",
                        language_code=lang_spec.code,
                        provider_used="openai_tts",
                        is_available=True,
                        message="Synthesized via OpenAI TTS.",
                    )
            except Exception as exc:
                logger.warning("OpenAI TTS failed: %s", exc)

        return SpeechSynthesisResult(
            audio_base64=None,
            mime_type=None,
            language_code=lang_spec.code,
            provider_used="on_device_recommended",
            is_available=False,
            message=(
                "Cloud TTS API key is not configured on backend. "
                "Using Android on-device TextToSpeech, or configure SARVAM_API_KEY / OPENAI_API_KEY in backend .env."
            ),
        )
