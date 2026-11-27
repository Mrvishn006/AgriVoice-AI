from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.api.deps import get_current_user
from app.db.models import User
from app.providers.speech_provider import ConfigurableSpeechProvider
from app.schemas.api_schemas import SpeechTranscribeResponse

router = APIRouter(prefix="/voice", tags=["Voice & Speech"])
speech_provider = ConfigurableSpeechProvider()


@router.post("/transcribe", response_model=SpeechTranscribeResponse)
async def transcribe_voice_audio(
    audio: UploadFile = File(...),
    language_code: str = Form("te"),
    current_user: User = Depends(get_current_user),
):
    """
    Cloud Speech-to-Text fallback endpoint for recorded audio clips.
    Returns honest availability status if no cloud STT key is configured.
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
        filename=audio.filename or "audio.m4a",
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
