import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email_config import get_email_config
from app.db.models import EmailVerificationToken, PasswordResetToken, User


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _hash_secret_value(raw_value: str, salt: str) -> str:
    """Hash an OTP or reset token with HMAC-SHA256 keyed by SECRET_KEY and per-token salt."""
    secret = get_settings().SECRET_KEY.encode("utf-8")
    digest = hmac.new(secret, f"{salt}:{raw_value}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{salt}${digest}"


def _verify_secret_value(raw_value: str, stored_hash: str) -> bool:
    try:
        salt, expected = stored_hash.split("$", 1)
        computed = _hash_secret_value(raw_value, salt).split("$", 1)[1]
        return hmac.compare_digest(computed, expected)
    except Exception:
        return False


class OtpService:
    """Handles secure 6-digit OTP & password reset token issuance, cooldowns, and verification."""

    @staticmethod
    def issue_otp(
        db: Session,
        *,
        user: User,
        email: str,
        purpose: str = "verify_email",
        enforce_cooldown: bool = True,
    ) -> tuple[str, EmailVerificationToken]:
        cfg = get_email_config()
        now = _utcnow()
        clean_email = email.strip().lower()

        # Cooldown check on latest OTP for same user + email + purpose
        latest = (
            db.query(EmailVerificationToken)
            .filter(
                EmailVerificationToken.user_id == user.id,
                EmailVerificationToken.email == clean_email,
                EmailVerificationToken.purpose == purpose,
            )
            .order_by(EmailVerificationToken.created_at.desc())
            .first()
        )
        if enforce_cooldown and latest is not None and latest.used_at is None and latest.invalidated_at is None:
            elapsed = (now - _as_utc(latest.created_at)).total_seconds()
            if elapsed < cfg.otp_resend_cooldown_seconds:
                wait_sec = int(cfg.otp_resend_cooldown_seconds - elapsed) + 1
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Please wait {wait_sec} seconds before requesting another OTP.",
                )

        # Invalidate all prior unused OTPs for this user and purpose
        prior_active = (
            db.query(EmailVerificationToken)
            .filter(
                EmailVerificationToken.user_id == user.id,
                EmailVerificationToken.purpose == purpose,
                EmailVerificationToken.used_at.is_(None),
                EmailVerificationToken.invalidated_at.is_(None),
            )
            .all()
        )
        for row in prior_active:
            row.invalidated_at = now

        otp_plain = f"{secrets.randbelow(1_000_000):06d}"
        salt = secrets.token_hex(12)
        token_row = EmailVerificationToken(
            user_id=user.id,
            email=clean_email,
            purpose=purpose,
            otp_hash=_hash_secret_value(otp_plain, salt),
            attempt_count=0,
            max_attempts=cfg.otp_max_attempts,
            expires_at=now + timedelta(minutes=cfg.otp_expiry_minutes),
        )
        db.add(token_row)
        db.commit()
        db.refresh(token_row)
        return otp_plain, token_row

    @staticmethod
    def verify_otp(
        db: Session,
        *,
        user: User,
        email: str,
        otp_code: str,
        purpose: str = "verify_email",
    ) -> EmailVerificationToken:
        now = _utcnow()
        clean_email = email.strip().lower()
        clean_otp = otp_code.strip()

        token_row = (
            db.query(EmailVerificationToken)
            .filter(
                EmailVerificationToken.user_id == user.id,
                EmailVerificationToken.email == clean_email,
                EmailVerificationToken.purpose == purpose,
                EmailVerificationToken.used_at.is_(None),
                EmailVerificationToken.invalidated_at.is_(None),
            )
            .order_by(EmailVerificationToken.created_at.desc())
            .first()
        )
        if token_row is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active OTP found. Please request a new verification code.",
            )

        if _as_utc(token_row.expires_at) <= now:
            token_row.invalidated_at = now
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP has expired. Please request a new code.",
            )

        if token_row.attempt_count >= token_row.max_attempts:
            token_row.invalidated_at = now
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many incorrect OTP attempts. Please request a new code.",
            )

        if not _verify_secret_value(clean_otp, token_row.otp_hash):
            token_row.attempt_count += 1
            if token_row.attempt_count >= token_row.max_attempts:
                token_row.invalidated_at = now
            db.commit()
            remaining = max(0, token_row.max_attempts - token_row.attempt_count)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Incorrect OTP code. {remaining} attempt(s) remaining.",
            )

        token_row.used_at = now
        if purpose == "verify_email":
            user.email = clean_email
            user.email_verified = True
            user.email_verified_at = now
        db.commit()
        db.refresh(token_row)
        return token_row

    @staticmethod
    def issue_password_reset_token(
        db: Session,
        *,
        user: User,
        email: str,
    ) -> tuple[str, PasswordResetToken]:
        cfg = get_email_config()
        now = _utcnow()
        clean_email = email.strip().lower()

        prior = (
            db.query(PasswordResetToken)
            .filter(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.invalidated_at.is_(None),
            )
            .all()
        )
        for row in prior:
            row.invalidated_at = now

        raw_token = secrets.token_urlsafe(32)
        salt = secrets.token_hex(12)
        reset_row = PasswordResetToken(
            user_id=user.id,
            email=clean_email,
            token_hash=_hash_secret_value(raw_token, salt),
            expires_at=now + timedelta(minutes=cfg.password_reset_expiry_minutes),
        )
        db.add(reset_row)
        db.commit()
        db.refresh(reset_row)
        return raw_token, reset_row

    @staticmethod
    def verify_and_consume_password_reset_token(
        db: Session,
        *,
        email: str,
        raw_token: str,
    ) -> Optional[User]:
        now = _utcnow()
        clean_email = email.strip().lower()
        clean_token = raw_token.strip()

        candidates = (
            db.query(PasswordResetToken)
            .filter(
                PasswordResetToken.email == clean_email,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.invalidated_at.is_(None),
            )
            .order_by(PasswordResetToken.created_at.desc())
            .limit(5)
            .all()
        )
        for row in candidates:
            if _verify_secret_value(clean_token, row.token_hash):
                if _as_utc(row.expires_at) <= now:
                    row.invalidated_at = now
                    db.commit()
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Reset token has expired. Please request a new password reset.",
                    )
                row.used_at = now
                user = db.query(User).filter(User.id == row.user_id, User.is_active.is_(True)).first()
                db.commit()
                return user

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )
