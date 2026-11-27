import logging
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import get_settings
from app.providers.languages import get_language_spec

logger = logging.getLogger(__name__)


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
