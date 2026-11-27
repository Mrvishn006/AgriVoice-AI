from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, hash_pin, verify_pin
from app.db.database import SessionLocal, get_db
from app.db.models import User, UserNotificationPreference, UserPreference
from app.providers.languages import get_language_spec
from app.schemas.api_schemas import AuthResponse, LoginRequest, RegisterRequest
from app.services.email_service import EmailService
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _bg_send_welcome(user_id: int, full_name: str, email: str) -> None:
    with SessionLocal() as bg_db:
        EmailService().send_welcome_email(
            bg_db,
            user_id=user_id,
            full_name=full_name,
            recipient_email=email,
        )


def _bg_send_security_alert(user_id: int, event_code: str, title: str, details: str) -> None:
    with SessionLocal() as bg_db:
        user = bg_db.query(User).filter(User.id == user_id).first()
        if user and user.email:
            NotificationService().send_security_notification(
                bg_db,
                user=user,
                event_code=event_code,
                event_title=title,
                event_details=details,
            )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    phone = payload.phone_number.strip()
    existing = db.query(User).filter(User.phone_number == phone).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists. Please log in.",
        )

    clean_email = payload.email.strip().lower() if payload.email else None
    if clean_email:
        email_taken = db.query(User).filter(User.email == clean_email).first()
        if email_taken:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )

    lang = get_language_spec(payload.preferred_language).code
    user = User(
        phone_number=phone,
        email=clean_email,
        email_verified=False,
        full_name=payload.full_name.strip(),
        pin_hash=hash_pin(payload.pin),
        village=payload.village,
        district=payload.district,
        state=payload.state,
    )
    db.add(user)
    db.flush()

    db.add(UserPreference(user_id=user.id, preferred_language=lang, primary_crops=[]))
    db.add(UserNotificationPreference(user_id=user.id))
    db.commit()
    db.refresh(user)

    if clean_email:
        background_tasks.add_task(_bg_send_welcome, user.id, user.full_name, clean_email)

    token = create_access_token(user.id)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        full_name=user.full_name,
        preferred_language=lang,
        email=user.email,
        email_verified=user.email_verified,
    )


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    user = None
    if payload.phone_number:
        phone = payload.phone_number.strip()
        user = db.query(User).filter(User.phone_number == phone, User.is_active.is_(True)).first()
    elif payload.email:
        clean_email = payload.email.strip().lower()
        user = db.query(User).filter(User.email == clean_email, User.is_active.is_(True)).first()
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Phone number or email is required.",
        )

    if not user or not verify_pin(payload.pin, user.pin_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )

    if user.email:
        background_tasks.add_task(
            _bg_send_security_alert,
            user.id,
            "new_login",
            "New Sign-In to Your AgriVoice AI Account",
            "A successful PIN sign-in was recorded on your account.",
        )

    pref_lang = user.preferences.preferred_language if user.preferences else "en"
    token = create_access_token(user.id)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        full_name=user.full_name,
        preferred_language=pref_lang,
        email=user.email,
        email_verified=user.email_verified,
    )


@router.post("/refresh", response_model=AuthResponse)
def refresh_token(current_user: User = Depends(get_current_user)):
    """Issue a fresh JWT token for an authenticated farmer session."""
    pref_lang = current_user.preferences.preferred_language if current_user.preferences else "te"
    token = create_access_token(current_user.id)
    return AuthResponse(
        access_token=token,
        user_id=current_user.id,
        full_name=current_user.full_name,
        preferred_language=pref_lang,
        email=current_user.email,
        email_verified=current_user.email_verified,
    )
