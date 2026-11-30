import base64
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response

from app.api.deps import get_optional_current_user
from app.core.rate_limiter import enforce_ai_rate_limit
from app.db.models import User
from app.providers.speech_provider import ConfigurableSpeechProvider
from app.schemas.api_schemas import (
    SpeechSynthesizeRequest,
    SpeechSynthesizeResponse,
    SpeechTranscribeResponse,
    VoiceProfileItem,
)

router = APIRouter(prefix="/voice", tags=["Voice & Speech"])
speech_provider = ConfigurableSpeechProvider()


@router.get("/voices", response_model=list[VoiceProfileItem])
def list_female_voice_profiles():
    """Return AgriVoice AI's original curated female voice profiles (multilingual Indian voices)."""
    return [VoiceProfileItem(**v) for v in speech_provider.list_voice_profiles()]


@router.post("/transcribe", response_model=SpeechTranscribeResponse)
async def transcribe_voice_audio(
    audio: UploadFile = File(...),
    language_code: str = Form("te"),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Cloud Speech-to-Text fallback endpoint for recorded audio clips.
    Never retains audio recordings on disk or exposes keys.
    """
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty.",
        )
    if len(audio_bytes) > 15 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Audio clip exceeds 15 MB limit.",
        )

    res = await speech_provider.transcribe_audio(
        audio_bytes=audio_bytes,
        filename=audio.filename or "audio.webm",
        language_code=language_code,
    )
    return SpeechTranscribeResponse(
        transcript=res.transcript,
        detected_language=res.detected_language,
        confidence=res.confidence,
        provider_used=res.provider_used,
        is_available=res.is_available,
        message=res.message,
    )


@router.post(
    "/synthesize",
    response_model=SpeechSynthesizeResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
)
async def synthesize_voice_audio(
    payload: SpeechSynthesizeRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Provider-based female Text-to-Speech synthesis (Sarvam Bulbul / Azure Neural / Google WaveNet / OpenAI / ElevenLabs).
    Returns honest unavailability status when cloud TTS keys are absent so browser female SpeechSynthesis handles playback.
    """
    res = await speech_provider.synthesize_speech(
        text=payload.text,
        language_code=payload.language_code,
        voice_id=payload.voice_id,
        speaking_rate=payload.speaking_rate,
    )
    return SpeechSynthesizeResponse(
        audio_base64=res.audio_base64,
        mime_type=res.mime_type,
        language_code=res.language_code,
        voice_id=res.voice_id,
        provider_used=res.provider_used,
        is_available=res.is_available,
        message=res.message,
    )


@router.post(
    "/synthesize/stream",
    dependencies=[Depends(enforce_ai_rate_limit)],
)
async def stream_synthesized_voice_audio(
    payload: SpeechSynthesizeRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Return raw binary audio stream when cloud TTS provider is available."""
    res = await speech_provider.synthesize_speech(
        text=payload.text,
        language_code=payload.language_code,
        voice_id=payload.voice_id,
        speaking_rate=payload.speaking_rate,
    )
    if not res.is_available or not res.audio_base64:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=res.message,
        )
    raw = base64.b64decode(res.audio_base64)
    return Response(
        content=raw,
        media_type=res.mime_type or "audio/mpeg",
        headers={"X-Voice-Provider": res.provider_used, "X-Voice-Id": res.voice_id},
    )
