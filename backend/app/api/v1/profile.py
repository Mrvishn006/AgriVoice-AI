from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import SessionLocal, get_db
from app.db.models import User, UserPreference
from app.providers.languages import get_language_spec, list_languages
from app.schemas.api_schemas import LanguageInfo, ProfileUpdateRequest, UserProfileResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/profile", tags=["User Profile & Languages"])


def _bg_email_change_alert(user_id: int, previous_email: str | None, new_email: str) -> None:
    with SessionLocal() as bg_db:
        user = bg_db.query(User).filter(User.id == user_id).first()
        if not user:
            return
        notif = NotificationService()
        if previous_email:
            notif.send_security_notification(
                bg_db,
                user=user,
                event_code="email_changed_old",
                event_title="Email Address Changed",
                event_details=f"Your AgriVoice AI account email was changed to {new_email}.",
                target_email=previous_email,
            )
        notif.send_security_notification(
            bg_db,
            user=user,
            event_code="email_changed_new",
            event_title="Email Address Added to AgriVoice AI",
            event_details="This email address was linked to your AgriVoice AI account. Please verify it with an OTP.",
            target_email=new_email,
        )


def _to_profile_response(user: User) -> UserProfileResponse:
    pref = user.preferences
    return UserProfileResponse(
        user_id=user.id,
        phone_number=user.phone_number,
        email=user.email,
        email_verified=user.email_verified,
        full_name=user.full_name,
        village=user.village,
        district=user.district,
        state=user.state,
        latitude=user.latitude,
        longitude=user.longitude,
        preferred_language=pref.preferred_language if pref else "te",
        voice_speed=pref.voice_speed if pref else 0.95,
        auto_speak_responses=pref.auto_speak_responses if pref else True,
        primary_crops=(pref.primary_crops or []) if pref else [],
        soil_type=pref.soil_type if pref else None,
        irrigation_method=pref.irrigation_method if pref else None,
        location_consent=pref.location_consent if pref else False,
        camera_consent=pref.camera_consent if pref else False,
        mic_consent=pref.mic_consent if pref else False,
    )


@router.get("/languages", response_model=list[LanguageInfo])
def get_supported_languages():
    """Return all 22 Scheduled Indian Languages + English with explicit testing status."""
    return [
        LanguageInfo(
            code=lang.code,
            bcp47_locale=lang.bcp47_locale,
            name_en=lang.name_en,
            native_name=lang.native_name,
            is_scheduled_indian=lang.is_scheduled_indian,
            priority_tested=lang.priority_tested,
            ui_localized=lang.ui_localized,
            speech_support_note=lang.speech_support_note,
        )
        for lang in list_languages()
    ]


@router.get("/me", response_model=UserProfileResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return _to_profile_response(current_user)


@router.put("/me", response_model=UserProfileResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    if payload.email is not None:
        new_email = payload.email.strip().lower()
        if new_email != (current_user.email or "").lower():
            taken = (
                db.query(User)
                .filter(User.email == new_email, User.id != current_user.id)
                .first()
            )
            if taken:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="That email address is already linked to another account.",
                )
            old_email = current_user.email
            current_user.email = new_email
            current_user.email_verified = False
            current_user.email_verified_at = None
            background_tasks.add_task(_bg_email_change_alert, current_user.id, old_email, new_email)

    if payload.village is not None:
        current_user.village = payload.village
    if payload.district is not None:
        current_user.district = payload.district
    if payload.state is not None:
        current_user.state = payload.state
    if payload.latitude is not None:
        current_user.latitude = payload.latitude
    if payload.longitude is not None:
        current_user.longitude = payload.longitude

    pref = current_user.preferences
    if pref is None:
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)
        db.flush()

    if payload.preferred_language is not None:
        pref.preferred_language = get_language_spec(payload.preferred_language).code
    if payload.voice_speed is not None:
        pref.voice_speed = payload.voice_speed
    if payload.auto_speak_responses is not None:
        pref.auto_speak_responses = payload.auto_speak_responses
    if payload.primary_crops is not None:
        pref.primary_crops = payload.primary_crops
    if payload.soil_type is not None:
        pref.soil_type = payload.soil_type
    if payload.irrigation_method is not None:
        pref.irrigation_method = payload.irrigation_method
    if payload.location_consent is not None:
        pref.location_consent = payload.location_consent
    if payload.camera_consent is not None:
        pref.camera_consent = payload.camera_consent
    if payload.mic_consent is not None:
        pref.mic_consent = payload.mic_consent

    db.commit()
    db.refresh(current_user)
    return _to_profile_response(current_user)


@router.delete("/me")
def delete_my_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete the authenticated farmer account and cascade personal records."""
    db.delete(current_user)
    db.commit()
    return {"status": "deleted"}
