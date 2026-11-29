from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import SessionLocal, get_db
from app.db.models import User, UserBookmark, UserPreference, UserSearchHistory
from app.providers.languages import get_language_spec, list_languages
from app.schemas.api_schemas import (
    BookmarkCreateRequest,
    BookmarkItem,
    LanguageInfo,
    ProfileUpdateRequest,
    SearchHistoryCreateRequest,
    SearchHistoryItem,
    UserProfileResponse,
)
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


@router.get("/bookmarks", response_model=list[BookmarkItem])
def list_bookmarks(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(UserBookmark)
        .filter(UserBookmark.user_id == current_user.id)
        .order_by(UserBookmark.created_at.desc())
        .all()
    )
    return [
        BookmarkItem(id=r.id, item_id=r.item_id, item_kind=r.item_kind, title=r.title, created_at=r.created_at)
        for r in rows
    ]


@router.post("/bookmarks", response_model=BookmarkItem, status_code=status.HTTP_201_CREATED)
def add_bookmark(
    payload: BookmarkCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(UserBookmark)
        .filter(
            UserBookmark.user_id == current_user.id,
            UserBookmark.item_kind == payload.item_kind,
            UserBookmark.item_id == payload.item_id,
        )
        .first()
    )
    if existing:
        existing.title = payload.title
        db.commit()
        db.refresh(existing)
        row = existing
    else:
        row = UserBookmark(
            user_id=current_user.id,
            item_id=payload.item_id,
            item_kind=payload.item_kind,
            title=payload.title,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    return BookmarkItem(
        id=row.id,
        item_id=row.item_id,
        item_kind=row.item_kind,
        title=row.title,
        created_at=row.created_at,
    )


@router.delete("/bookmarks/{item_kind}/{item_id}")
def delete_bookmark(
    item_kind: str,
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = (
        db.query(UserBookmark)
        .filter(
            UserBookmark.user_id == current_user.id,
            UserBookmark.item_kind == item_kind,
            UserBookmark.item_id == item_id,
        )
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"status": "deleted", "count": int(deleted)}


@router.get("/search-history", response_model=list[SearchHistoryItem])
def list_search_history(
    feature: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(UserSearchHistory).filter(UserSearchHistory.user_id == current_user.id)
    if feature:
        q = q.filter(UserSearchHistory.feature == feature)
    rows = q.order_by(UserSearchHistory.created_at.desc()).limit(limit).all()
    return [
        SearchHistoryItem(
            id=r.id,
            feature=r.feature,
            query_text=r.query_text,
            filters_json=r.filters_json,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/search-history", response_model=SearchHistoryItem, status_code=status.HTTP_201_CREATED)
def record_search_history(
    payload: SearchHistoryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = UserSearchHistory(
        user_id=current_user.id,
        feature=payload.feature,
        query_text=payload.query_text.strip(),
        filters_json=payload.filters_json,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return SearchHistoryItem(
        id=row.id,
        feature=row.feature,
        query_text=row.query_text,
        filters_json=row.filters_json,
        created_at=row.created_at,
    )


@router.delete("/search-history")
def clear_search_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = (
        db.query(UserSearchHistory)
        .filter(UserSearchHistory.user_id == current_user.id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"status": "deleted", "count": int(deleted)}
