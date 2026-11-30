import base64
import logging
import re
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import get_settings
from app.providers.languages import get_language_spec

logger = logging.getLogger(__name__)

FEMALE_VOICE_PROFILES = [
    {
        "voice_id": "vani_warm_te",
        "display_name": "Vani — Warm Telugu & English",
        "gender": "female",
        "accent": "Indian (Telugu & English)",
        "primary_languages": ["te", "en"],
        "description": "Warm, patient, expressive Indian female voice tuned for conversational Telugu, Tenglish, and English.",
        "sarvam_speaker": "anushka",
        "azure_voices": {"te": "te-IN-ShrutiNeural", "hi": "hi-IN-SwaraNeural", "en": "en-IN-NeerjaNeural"},
        "google_voices": {"te": "te-IN-Standard-A", "hi": "hi-IN-Wavenet-A", "en": "en-IN-Wavenet-D"},
        "openai_voice": "nova",
    },
    {
        "voice_id": "kavya_clear_en",
        "display_name": "Kavya — Calm Indian English",
        "gender": "female",
        "accent": "Indian English",
        "primary_languages": ["en", "te"],
        "description": "Clear, confident Indian female companion voice suited for technology, general knowledge, and agronomy.",
        "sarvam_speaker": "manisha",
        "azure_voices": {"te": "te-IN-ShrutiNeural", "hi": "hi-IN-SwaraNeural", "en": "en-IN-KavyaNeural"},
        "google_voices": {"te": "te-IN-Standard-A", "hi": "hi-IN-Wavenet-A", "en": "en-IN-Wavenet-A"},
        "openai_voice": "nova",
    },
    {
        "voice_id": "ananya_hi",
        "display_name": "Ananya — Friendly Hindi & Bilingual",
        "gender": "female",
        "accent": "Indian Hindi & English",
        "primary_languages": ["hi", "en"],
        "description": "Expressive, supportive Hindi & bilingual female voice with smooth cadence.",
        "sarvam_speaker": "vidya",
        "azure_voices": {"te": "te-IN-ShrutiNeural", "hi": "hi-IN-AnanyaNeural", "en": "en-IN-NeerjaNeural"},
        "google_voices": {"te": "te-IN-Standard-A", "hi": "hi-IN-Wavenet-D", "en": "en-IN-Wavenet-D"},
        "openai_voice": "shimmer",
    },
]


def get_voice_profile(voice_id: str) -> dict:
    for p in FEMALE_VOICE_PROFILES:
        if p["voice_id"] == voice_id:
            return p
    return FEMALE_VOICE_PROFILES[0]


def prepare_tts_text(text: str, max_chars: int = 1200) -> str:
    """Clean markdown artifacts and trim safely on a sentence boundary for natural cadence."""
    clean = re.sub(r"[*_`#>]+", " ", text or "")
    clean = re.sub(r"https?://\S+", "", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    if len(clean) <= max_chars:
        return clean
    clipped = clean[:max_chars]
    last_stop = max(clipped.rfind("."), clipped.rfind("।"), clipped.rfind("?"), clipped.rfind("!"))
    if last_stop > 120:
        return clipped[: last_stop + 1]
    return clipped


@dataclass
class SpeechSynthesisResult:
    audio_base64: Optional[str]
    mime_type: Optional[str]
    language_code: str
    voice_id: str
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
    Provider-based Speech-to-Text & Female Neural Text-to-Speech adapter.
    Supports Sarvam AI (Bulbul v2), Azure AI Speech Neural, Google Cloud TTS,
    ElevenLabs, and OpenAI Audio Speech (female voices) on the server without
    exposing any API credentials to client JavaScript.
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    def list_voice_profiles(self) -> list[dict]:
        return [
            {
                "voice_id": v["voice_id"],
                "display_name": v["display_name"],
                "gender": v["gender"],
                "accent": v["accent"],
                "primary_languages": v["primary_languages"],
                "description": v["description"],
            }
            for v in FEMALE_VOICE_PROFILES
        ]

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str,
        language_code: str,
    ) -> SpeechTranscriptionResult:
        lang_spec = get_language_spec("en" if language_code == "auto" else language_code)
        pref = self.settings.SPEECH_PROVIDER.lower().strip()

        if pref in ("auto", "sarvam") and self.settings.SARVAM_API_KEY.strip():
            try:
                async with httpx.AsyncClient(timeout=25.0) as client:
                    files = {"file": (filename, audio_bytes, "audio/webm")}
                    data = {"language_code": lang_spec.bcp47_locale}
                    resp = await client.post(
                        "https://api.sarvam.ai/speech-to-text",
                        headers={"api-subscription-key": self.settings.SARVAM_API_KEY.strip()},
                        files=files,
                        data=data,
                    )
                    resp.raise_for_status()
                    body = resp.json()
                    return SpeechTranscriptionResult(
                        transcript=body.get("transcript", "").strip(),
                        detected_language=str(body.get("language_code", lang_spec.code))[:2],
                        confidence=body.get("confidence"),
                        provider_used="sarvam_stt",
                        is_available=True,
                        message="Transcribed via Sarvam AI STT.",
                    )
            except Exception as exc:
                logger.warning("Sarvam STT failed: %s", exc)

        if pref in ("auto", "openai") and self.settings.OPENAI_API_KEY.strip():
            try:
                async with httpx.AsyncClient(timeout=25.0) as client:
                    files = {"file": (filename, audio_bytes, "audio/m4a")}
                    data = {"model": "whisper-1", "language": lang_spec.code}
                    resp = await client.post(
                        "https://api.openai.com/v1/audio/transcriptions",
                        headers={"Authorization": f"Bearer {self.settings.OPENAI_API_KEY.strip()}"},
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
                "Using browser speech recognition when available, or configure SARVAM_API_KEY / OPENAI_API_KEY in backend .env."
            ),
        )

    async def synthesize_speech(
        self,
        text: str,
        language_code: str,
        voice_id: str = "vani_warm_te",
        speaking_rate: float = 0.95,
    ) -> SpeechSynthesisResult:
        """
        Provider-based Indian female neural Text-to-Speech:
        1. Sarvam AI (Bulbul v2 — best native Telugu/Hindi/Indian English intonation)
        2. Azure AI Speech (ShrutiNeural / NeerjaNeural / SwaraNeural)
        3. Google Cloud TTS (Wavenet female voices)
        4. OpenAI TTS (nova / shimmer female voices)
        5. ElevenLabs (multilingual female voice)
        Returns honest availability status when unconfigured so the browser uses Web SpeechSynthesis female fallback.
        """
        lang_spec = get_language_spec("en" if language_code == "auto" else language_code)
        profile = get_voice_profile(voice_id)
        pref = self.settings.SPEECH_PROVIDER.lower().strip()
        clean_text = prepare_tts_text(text)
        pace = max(0.6, min(1.5, float(speaking_rate)))

        if not clean_text:
            return SpeechSynthesisResult(
                audio_base64=None,
                mime_type=None,
                language_code=lang_spec.code,
                voice_id=profile["voice_id"],
                provider_used="invalid_input",
                is_available=False,
                message="Empty text provided for synthesis.",
            )

        # 1. Sarvam AI (Indian Female Specialist)
        if pref in ("auto", "sarvam") and self.settings.SARVAM_API_KEY.strip():
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        "https://api.sarvam.ai/text-to-speech",
                        headers={"api-subscription-key": self.settings.SARVAM_API_KEY.strip()},
                        json={
                            "inputs": [clean_text[:500]],
                            "target_language_code": lang_spec.bcp47_locale,
                            "speaker": profile.get("sarvam_speaker", self.settings.SARVAM_TTS_SPEAKER),
                            "pace": pace,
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
                            voice_id=profile["voice_id"],
                            provider_used="sarvam_tts",
                            is_available=True,
                            message=f"Synthesized female voice via Sarvam AI ({profile['display_name']}).",
                        )
            except Exception as exc:
                logger.warning("Sarvam TTS failed: %s", exc)

        # 2. Azure AI Speech (ShrutiNeural / NeerjaNeural / SwaraNeural)
        if pref in ("auto", "azure") and self.settings.AZURE_SPEECH_KEY.strip():
            try:
                az_voice = profile["azure_voices"].get(lang_spec.code, "en-IN-NeerjaNeural")
                rate_pct = int(round((pace - 1.0) * 100))
                ssml = (
                    f"<speak version='1.0' xml:lang='{lang_spec.bcp47_locale}'>"
                    f"<voice name='{az_voice}'><prosody rate='{rate_pct:+d}%'>{clean_text}</prosody></voice>"
                    "</speak>"
                )
                endpoint = f"https://{self.settings.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        endpoint,
                        headers={
                            "Ocp-Apim-Subscription-Key": self.settings.AZURE_SPEECH_KEY.strip(),
                            "Content-Type": "application/ssml+xml",
                            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
                        },
                        content=ssml.encode("utf-8"),
                    )
                    resp.raise_for_status()
                    b64 = base64.b64encode(resp.content).decode("ascii")
                    return SpeechSynthesisResult(
                        audio_base64=b64,
                        mime_type="audio/mpeg",
                        language_code=lang_spec.code,
                        voice_id=profile["voice_id"],
                        provider_used="azure_neural_tts",
                        is_available=True,
                        message=f"Synthesized female neural voice via Azure ({az_voice}).",
                    )
            except Exception as exc:
                logger.warning("Azure Neural TTS failed: %s", exc)

        # 3. Google Cloud Text-to-Speech (WaveNet / Standard Indian Female)
        if pref in ("auto", "google") and self.settings.GOOGLE_TTS_API_KEY.strip():
            try:
                g_voice = profile["google_voices"].get(lang_spec.code, "en-IN-Wavenet-D")
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        "https://texttospeech.googleapis.com/v1/text:synthesize",
                        params={"key": self.settings.GOOGLE_TTS_API_KEY.strip()},
                        json={
                            "input": {"text": clean_text},
                            "voice": {"languageCode": lang_spec.bcp47_locale, "name": g_voice, "ssmlGender": "FEMALE"},
                            "audioConfig": {"audioEncoding": "MP3", "speakingRate": pace},
                        },
                    )
                    resp.raise_for_status()
                    audio_content = resp.json().get("audioContent")
                    if audio_content:
                        return SpeechSynthesisResult(
                            audio_base64=str(audio_content),
                            mime_type="audio/mpeg",
                            language_code=lang_spec.code,
                            voice_id=profile["voice_id"],
                            provider_used="google_cloud_tts",
                            is_available=True,
                            message=f"Synthesized female voice via Google Cloud TTS ({g_voice}).",
                        )
            except Exception as exc:
                logger.warning("Google Cloud TTS failed: %s", exc)

        # 4. OpenAI TTS (nova / shimmer female voice)
        if pref in ("auto", "openai") and self.settings.OPENAI_API_KEY.strip():
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        "https://api.openai.com/v1/audio/speech",
                        headers={"Authorization": f"Bearer {self.settings.OPENAI_API_KEY.strip()}"},
                        json={
                            "model": self.settings.OPENAI_TTS_MODEL,
                            "voice": profile.get("openai_voice", "nova"),
                            "speed": pace,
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
                        voice_id=profile["voice_id"],
                        provider_used="openai_tts",
                        is_available=True,
                        message=f"Synthesized female voice via OpenAI TTS ({profile.get('openai_voice', 'nova')}).",
                    )
            except Exception as exc:
                logger.warning("OpenAI TTS failed: %s", exc)

        # 5. ElevenLabs Multilingual Female Voice
        if pref in ("auto", "elevenlabs") and self.settings.ELEVENLABS_API_KEY.strip():
            try:
                vid = self.settings.ELEVENLABS_VOICE_ID.strip() or "EXAVITQu4vr4xnSDxMaL"
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
                        headers={
                            "xi-api-key": self.settings.ELEVENLABS_API_KEY.strip(),
                            "Accept": "audio/mpeg",
                        },
                        json={
                            "text": clean_text,
                            "model_id": "eleven_multilingual_v2",
                            "voice_settings": {"stability": 0.55, "similarity_boost": 0.75},
                        },
                    )
                    resp.raise_for_status()
                    b64 = base64.b64encode(resp.content).decode("ascii")
                    return SpeechSynthesisResult(
                        audio_base64=b64,
                        mime_type="audio/mpeg",
                        language_code=lang_spec.code,
                        voice_id=profile["voice_id"],
                        provider_used="elevenlabs_tts",
                        is_available=True,
                        message="Synthesized expressive female voice via ElevenLabs.",
                    )
            except Exception as exc:
                logger.warning("ElevenLabs TTS failed: %s", exc)

        return SpeechSynthesisResult(
            audio_base64=None,
            mime_type=None,
            language_code=lang_spec.code,
            voice_id=profile["voice_id"],
            provider_used="on_device_recommended",
            is_available=False,
            message=(
                "No cloud TTS API key configured on backend (Sarvam/Azure/Google/OpenAI/ElevenLabs). "
                "Using device browser female SpeechSynthesis fallback cleanly."
            ),
        )
