from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.email_config import get_email_config
from app.core.rate_limiter import SlidingWindowRateLimiter
from app.core.security import create_access_token, hash_pin
from app.db.database import SessionLocal, get_db
from app.db.models import User
from app.schemas.api_schemas import (
    AuthResponse,
    EmailActionResponse,
    EmailStatusResponse,
    EmailVerificationRequest,
    EmailVerificationVerifyRequest,
    LoginOtpRequest,
    LoginOtpVerifyRequest,
    NotificationPreferencesResponse,
    NotificationPreferencesUpdateRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    SendAppNotificationRequest,
)
from app.services.email_service import EmailService
from app.services.notification_service import NotificationService
from app.services.otp_service import OtpService

router = APIRouter(prefix="/email", tags=["Email, OTP & Notifications"])

email_rate_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)


def _enforce_email_rate_limit(request: Request) -> None:
    host = request.client.host if request.client else "unknown"
    email_rate_limiter.check(f"email:{host}")


def _bg_send_otp(
    user_id: int,
    full_name: str,
    recipient_email: str,
    otp_code: str,
    purpose: str,
    expiry_minutes: int,
    token_record_id: int,
) -> None:
    with SessionLocal() as bg_db:
        EmailService().send_otp_email(
            bg_db,
            user_id=user_id,
            full_name=full_name,
            recipient_email=recipient_email,
            otp_code=otp_code,
            purpose=purpose,
            expiry_minutes=expiry_minutes,
            token_record_id=token_record_id,
        )


def _bg_send_password_reset(
    user_id: int,
    full_name: str,
    recipient_email: str,
    reset_token: str,
    expiry_minutes: int,
    token_record_id: int,
) -> None:
    with SessionLocal() as bg_db:
        EmailService().send_password_reset_email(
            bg_db,
            user_id=user_id,
            full_name=full_name,
            recipient_email=recipient_email,
            reset_token=reset_token,
            expiry_minutes=expiry_minutes,
            token_record_id=token_record_id,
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


@router.get("/status", response_model=EmailStatusResponse)
def get_email_status(current_user: User = Depends(get_current_user)):
    cfg = get_email_config()
    return EmailStatusResponse(
        email=current_user.email,
        email_verified=current_user.email_verified,
        provider_configured=cfg.is_configured,
    )


@router.post(
    "/verification/request",
    response_model=EmailActionResponse,
    dependencies=[Depends(_enforce_email_rate_limit)],
)
def request_email_verification(
    payload: EmailVerificationRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cfg = get_email_config()
    target_email = (str(payload.email) if payload.email else (current_user.email or "")).strip().lower()
    if not target_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide an email address to verify.",
        )

    taken = db.query(User).filter(User.email == target_email, User.id != current_user.id).first()
    if taken:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email address is already linked to another account.",
        )

    if current_user.email != target_email:
        current_user.email = target_email
        current_user.email_verified = False
        current_user.email_verified_at = None
        db.commit()

    otp_plain, token_row = OtpService.issue_otp(
        db,
        user=current_user,
        email=target_email,
        purpose="verify_email",
        enforce_cooldown=True,
    )

    background_tasks.add_task(
        _bg_send_otp,
        current_user.id,
        current_user.full_name,
        target_email,
        otp_plain,
        "verify_email",
        cfg.otp_expiry_minutes,
        token_row.id,
    )

    return EmailActionResponse(
        status="queued",
        message=(
            "Verification code queued for delivery to your email."
            if cfg.is_configured
            else "OTP generated on server, but Resend email provider is not configured in .env."
        ),
        delivery_status="queued" if cfg.is_configured else "skipped_unconfigured",
        cooldown_seconds=cfg.otp_resend_cooldown_seconds,
        expiry_minutes=cfg.otp_expiry_minutes,
        email_verified=current_user.email_verified,
    )


@router.post(
    "/verification/resend",
    response_model=EmailActionResponse,
    dependencies=[Depends(_enforce_email_rate_limit)],
)
def resend_verification_otp(
    payload: EmailVerificationRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return request_email_verification(payload, background_tasks, current_user, db)


@router.post(
    "/verification/verify",
    response_model=EmailActionResponse,
    dependencies=[Depends(_enforce_email_rate_limit)],
)
def verify_email_otp(
    payload: EmailVerificationVerifyRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_email = (str(payload.email) if payload.email else (current_user.email or "")).strip().lower()
    if not target_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email address is required.",
        )

    OtpService.verify_otp(
        db,
        user=current_user,
        email=target_email,
        otp_code=payload.otp_code,
        purpose="verify_email",
    )

    background_tasks.add_task(
        _bg_send_security_alert,
        current_user.id,
        "email_verified",
        "Email Address Verified",
        f"Your email address ({target_email}) was verified on AgriVoice AI.",
    )

    return EmailActionResponse(
        status="verified",
        message="Your email address has been verified.",
        email_verified=True,
    )


@router.post(
    "/login-otp/request",
    response_model=EmailActionResponse,
    dependencies=[Depends(_enforce_email_rate_limit)],
)
def request_login_otp(
    payload: LoginOtpRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    cfg = get_email_config()
    clean_email = str(payload.email).strip().lower()
    user = db.query(User).filter(User.email == clean_email, User.is_active.is_(True)).first()

    # Do not reveal whether the email exists unless cooldown is actively triggered for a verified user
    if user is not None and user.email_verified:
        otp_plain, token_row = OtpService.issue_otp(
            db,
            user=user,
            email=clean_email,
            purpose="login_otp",
            enforce_cooldown=True,
        )
        background_tasks.add_task(
            _bg_send_otp,
            user.id,
            user.full_name,
            clean_email,
            otp_plain,
            "login_otp",
            cfg.otp_expiry_minutes,
            token_row.id,
        )

    return EmailActionResponse(
        status="accepted",
        message="If this email is registered and verified, a 6-digit login code has been sent.",
        delivery_status="queued" if cfg.is_configured else "skipped_unconfigured",
        cooldown_seconds=cfg.otp_resend_cooldown_seconds,
        expiry_minutes=cfg.otp_expiry_minutes,
    )


@router.post(
    "/login-otp/verify",
    response_model=AuthResponse,
    dependencies=[Depends(_enforce_email_rate_limit)],
)
def verify_login_otp(
    payload: LoginOtpVerifyRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    clean_email = str(payload.email).strip().lower()
    user = db.query(User).filter(User.email == clean_email, User.is_active.is_(True)).first()
    if user is None or not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or verification code.",
        )

    OtpService.verify_otp(
        db,
        user=user,
        email=clean_email,
        otp_code=payload.otp_code,
        purpose="login_otp",
    )

    background_tasks.add_task(
        _bg_send_security_alert,
        user.id,
        "new_otp_login",
        "New Email OTP Sign-In",
        "Your AgriVoice AI account was accessed using Email OTP verification.",
    )

    pref_lang = user.preferences.preferred_language if user.preferences else "te"
    token = create_access_token(user.id)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        full_name=user.full_name,
        preferred_language=pref_lang,
        email=user.email,
        email_verified=user.email_verified,
    )


@router.post(
    "/password-reset/request",
    response_model=EmailActionResponse,
    dependencies=[Depends(_enforce_email_rate_limit)],
)
def request_password_reset(
    payload: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    cfg = get_email_config()
    clean_email = str(payload.email).strip().lower()
    user = db.query(User).filter(User.email == clean_email, User.is_active.is_(True)).first()

    # Never reveal whether an email address exists
    if user is not None:
        raw_token, reset_row = OtpService.issue_password_reset_token(
            db,
            user=user,
            email=clean_email,
        )
        background_tasks.add_task(
            _bg_send_password_reset,
            user.id,
            user.full_name,
            clean_email,
            raw_token,
            cfg.password_reset_expiry_minutes,
            reset_row.id,
        )

    return EmailActionResponse(
        status="accepted",
        message="If an account matches this email, password reset instructions have been sent.",
        delivery_status="queued" if cfg.is_configured else "skipped_unconfigured",
        expiry_minutes=cfg.password_reset_expiry_minutes,
    )


@router.post(
    "/password-reset/confirm",
    response_model=EmailActionResponse,
    dependencies=[Depends(_enforce_email_rate_limit)],
)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    user = OtpService.verify_and_consume_password_reset_token(
        db,
        email=str(payload.email),
        raw_token=payload.reset_token,
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user.pin_hash = hash_pin(payload.new_pin)
    db.commit()

    background_tasks.add_task(
        _bg_send_security_alert,
        user.id,
        "password_changed",
        "PIN / Password Changed",
        "Your AgriVoice AI account PIN was successfully reset.",
    )

    return EmailActionResponse(
        status="reset_complete",
        message="Your PIN has been updated. You can now sign in with your new PIN.",
    )


@router.get("/notifications/preferences", response_model=NotificationPreferencesResponse)
def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = NotificationService.get_or_create_preferences(db, current_user.id)
    return NotificationPreferencesResponse(
        advisories_enabled=pref.advisories_enabled,
        announcements_enabled=pref.announcements_enabled,
        feature_updates_enabled=pref.feature_updates_enabled,
        account_updates_enabled=pref.account_updates_enabled,
        security_alerts_enabled=True,
    )


@router.put("/notifications/preferences", response_model=NotificationPreferencesResponse)
def update_notification_preferences(
    payload: NotificationPreferencesUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = NotificationService.update_preferences(
        db,
        user_id=current_user.id,
        advisories_enabled=payload.advisories_enabled,
        announcements_enabled=payload.announcements_enabled,
        feature_updates_enabled=payload.feature_updates_enabled,
        account_updates_enabled=payload.account_updates_enabled,
    )
    return NotificationPreferencesResponse(
        advisories_enabled=pref.advisories_enabled,
        announcements_enabled=pref.announcements_enabled,
        feature_updates_enabled=pref.feature_updates_enabled,
        account_updates_enabled=pref.account_updates_enabled,
        security_alerts_enabled=True,
    )


@router.post("/notifications/send", response_model=EmailActionResponse)
def send_application_notification(
    payload: SendAppNotificationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.email or not current_user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verify your email address first to receive email notifications.",
        )

    res = NotificationService().send_application_notification(
        db,
        user=current_user,
        category=payload.category,
        title=payload.title,
        body=payload.body,
    )
    if res is None:
        return EmailActionResponse(
            status="skipped_by_preference",
            message="Notification not sent because this optional category is disabled in your preferences.",
        )
    return EmailActionResponse(
        status="accepted" if res.accepted_by_provider else res.delivery_status,
        message=(
            "Email accepted by delivery provider."
            if res.accepted_by_provider
            else (res.error_message or "Email could not be delivered.")
        ),
        delivery_status=res.delivery_status,
    )
