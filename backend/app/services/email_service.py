import html
import logging
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import resend
from sqlalchemy.orm import Session

from app.core.email_config import EmailConfig, get_email_config
from app.db.models import EmailNotificationLog

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


@dataclass
class EmailSendResult:
    accepted_by_provider: bool
    delivery_status: str  # provider_accepted | failed | skipped_unconfigured
    provider_message_id: Optional[str]
    log_id: int
    error_message: Optional[str] = None


def render_template(template_name: str, context: dict[str, Any]) -> str:
    """Load an HTML template and substitute strictly HTML-escaped values."""
    template_path = TEMPLATES_DIR / template_name
    raw_html = template_path.read_text(encoding="utf-8")
    for key, val in context.items():
        safe_val = html.escape(str(val), quote=True)
        raw_html = raw_html.replace(f"{{{{{key}}}}}", safe_val)
    return raw_html


class EmailService:
    """Centralized transactional email service backed by the official Resend Python SDK."""

    def __init__(self, config: Optional[EmailConfig] = None) -> None:
        self.config = config or get_email_config()

    def send_email(
        self,
        db: Session,
        *,
        recipient_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        email_type: str,
        user_id: Optional[int] = None,
        idempotency_key: Optional[str] = None,
    ) -> EmailSendResult:
        """
        Send a transactional email via Resend and record honest delivery status in MySQL/SQLite.
        Never logs OTPs, reset tokens, or API keys.
        """
        cfg = get_email_config() if self.config is None else self.config
        idem_key = idempotency_key or f"{email_type}-{uuid.uuid4().hex}"

        # Idempotency check: if a log already succeeded/accepted for this key, do not duplicate
        existing = (
            db.query(EmailNotificationLog)
            .filter(EmailNotificationLog.idempotency_key == idem_key)
            .first()
        )
        if existing and existing.delivery_status in ("provider_accepted", "delivered"):
            return EmailSendResult(
                accepted_by_provider=True,
                delivery_status=existing.delivery_status,
                provider_message_id=existing.provider_message_id,
                log_id=existing.id,
            )

        log_row = existing or EmailNotificationLog(
            user_id=user_id,
            recipient_email=recipient_email,
            email_type=email_type,
            subject=subject,
            provider="resend",
            idempotency_key=idem_key,
            delivery_status="queued",
            attempt_count=0,
        )
        if existing is None:
            db.add(log_row)
            db.flush()

        if not cfg.is_configured:
            log_row.delivery_status = "skipped_unconfigured"
            log_row.error_message = (
                "RESEND_API_KEY or EMAIL_FROM is not configured on backend."
            )
            db.commit()
            logger.info(
                "Email skipped (%s) for user_id=%s: Resend credentials not configured.",
                email_type,
                user_id,
            )
            return EmailSendResult(
                accepted_by_provider=False,
                delivery_status="skipped_unconfigured",
                provider_message_id=None,
                log_id=log_row.id,
                error_message=log_row.error_message,
            )

        resend.api_key = cfg.resend_api_key
        params: resend.Emails.SendParams = {
            "from": cfg.email_from,
            "to": [recipient_email],
            "subject": subject,
            "html": html_body,
            "text": text_body,
        }
        options: resend.Emails.SendOptions = {"idempotency_key": idem_key}

        last_err: Optional[str] = None
        for attempt in range(cfg.max_retries + 1):
            log_row.attempt_count += 1
            try:
                response = resend.Emails.send(params, options)
                msg_id = None
                if isinstance(response, dict):
                    msg_id = response.get("id")
                else:
                    msg_id = getattr(response, "id", None)

                # Resend accepted the API request; actual inbox delivery is asynchronous
                log_row.provider_message_id = str(msg_id) if msg_id else None
                log_row.delivery_status = "provider_accepted"
                log_row.error_message = None
                db.commit()
                logger.info(
                    "Resend accepted email_type=%s log_id=%s provider_id=%s",
                    email_type,
                    log_row.id,
                    log_row.provider_message_id,
                )
                return EmailSendResult(
                    accepted_by_provider=True,
                    delivery_status="provider_accepted",
                    provider_message_id=log_row.provider_message_id,
                    log_id=log_row.id,
                )
            except Exception as exc:
                last_err = str(exc)[:500]
                logger.warning(
                    "Resend send attempt %d failed for email_type=%s log_id=%s: %s",
                    attempt + 1,
                    email_type,
                    log_row.id,
                    last_err,
                )
                if attempt < cfg.max_retries:
                    time.sleep(0.5 * (attempt + 1))

        log_row.delivery_status = "failed"
        log_row.error_message = last_err
        db.commit()
        return EmailSendResult(
            accepted_by_provider=False,
            delivery_status="failed",
            provider_message_id=None,
            log_id=log_row.id,
            error_message=last_err,
        )

    def send_welcome_email(
        self, db: Session, *, user_id: int, full_name: str, recipient_email: str
    ) -> EmailSendResult:
        cfg = get_email_config()
        html_body = render_template(
            "welcome_email.html",
            {
                "APP_NAME": cfg.app_name,
                "USER_NAME": full_name or "Farmer",
                "APP_URL": cfg.app_url,
            },
        )
        text_body = (
            f"Namaskaram {full_name or 'Farmer'}, welcome to {cfg.app_name}! "
            f"Your registration is complete. Open {cfg.app_url} to get started."
        )
        return self.send_email(
            db,
            recipient_email=recipient_email,
            subject=f"Welcome to {cfg.app_name} – Your Farming Companion",
            html_body=html_body,
            text_body=text_body,
            email_type="welcome",
            user_id=user_id,
            idempotency_key=f"welcome-user-{user_id}",
        )

    def send_otp_email(
        self,
        db: Session,
        *,
        user_id: int,
        full_name: str,
        recipient_email: str,
        otp_code: str,
        purpose: str,
        expiry_minutes: int,
        token_record_id: int,
    ) -> EmailSendResult:
        cfg = get_email_config()
        is_login = purpose == "login_otp"
        title = "Login Verification Code" if is_login else "Verify Your Email Address"
        instruction = (
            f"Use the 6-digit code below to sign in securely to your {cfg.app_name} account."
            if is_login
            else f"Use the 6-digit code below to verify your email address for {cfg.app_name}."
        )
        html_body = render_template(
            "otp_email.html",
            {
                "APP_NAME": cfg.app_name,
                "OTP_TITLE": title,
                "USER_NAME": full_name or "Farmer",
                "OTP_INSTRUCTION": instruction,
                "OTP_CODE": otp_code,
                "EXPIRY_MINUTES": str(expiry_minutes),
            },
        )
        text_body = (
            f"Namaskaram {full_name or 'Farmer'}, your {cfg.app_name} code is {otp_code}. "
            f"It expires in {expiry_minutes} minutes. Never share this code."
        )
        email_type = "login_otp" if is_login else "otp_verification"
        return self.send_email(
            db,
            recipient_email=recipient_email,
            subject=f"{cfg.app_name}: {title}",
            html_body=html_body,
            text_body=text_body,
            email_type=email_type,
            user_id=user_id,
            idempotency_key=f"{email_type}-{token_record_id}",
        )

    def send_password_reset_email(
        self,
        db: Session,
        *,
        user_id: int,
        full_name: str,
        recipient_email: str,
        reset_token: str,
        expiry_minutes: int,
        token_record_id: int,
    ) -> EmailSendResult:
        cfg = get_email_config()
        reset_url = f"{cfg.app_url.rstrip('/')}/reset-pin?token={reset_token}"
        html_body = render_template(
            "password_reset.html",
            {
                "APP_NAME": cfg.app_name,
                "USER_NAME": full_name or "Farmer",
                "RESET_TOKEN": reset_token,
                "RESET_URL": reset_url,
                "EXPIRY_MINUTES": str(expiry_minutes),
            },
        )
        text_body = (
            f"Namaskaram {full_name or 'Farmer'}, use this token to reset your {cfg.app_name} PIN "
            f"(valid {expiry_minutes} min): {reset_token}"
        )
        return self.send_email(
            db,
            recipient_email=recipient_email,
            subject=f"{cfg.app_name}: Reset Your PIN / Password",
            html_body=html_body,
            text_body=text_body,
            email_type="password_reset",
            user_id=user_id,
            idempotency_key=f"pwd-reset-{token_record_id}",
        )

    def send_security_alert_email(
        self,
        db: Session,
        *,
        user_id: int,
        full_name: str,
        recipient_email: str,
        event_title: str,
        event_details: str,
        event_time_utc: str,
        idempotency_key: str,
    ) -> EmailSendResult:
        cfg = get_email_config()
        html_body = render_template(
            "security_alert.html",
            {
                "APP_NAME": cfg.app_name,
                "USER_NAME": full_name or "Farmer",
                "EVENT_TITLE": event_title,
                "EVENT_DETAILS": event_details,
                "EVENT_TIME": event_time_utc,
            },
        )
        text_body = f"{cfg.app_name} Security Alert: {event_title}. {event_details} (Time: {event_time_utc})"
        return self.send_email(
            db,
            recipient_email=recipient_email,
            subject=f"{cfg.app_name} Security Alert: {event_title}",
            html_body=html_body,
            text_body=text_body,
            email_type="security_alert",
            user_id=user_id,
            idempotency_key=idempotency_key,
        )

    def send_application_notification_email(
        self,
        db: Session,
        *,
        user_id: int,
        full_name: str,
        recipient_email: str,
        category_label: str,
        title: str,
        body: str,
        action_label: str = "Open AgriVoice AI",
        action_url: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> EmailSendResult:
        cfg = get_email_config()
        url = action_url or cfg.app_url
        html_body = render_template(
            "notification_email.html",
            {
                "APP_NAME": cfg.app_name,
                "USER_NAME": full_name or "Farmer",
                "CATEGORY_LABEL": category_label,
                "NOTIFICATION_TITLE": title,
                "NOTIFICATION_BODY": body,
                "ACTION_LABEL": action_label,
                "ACTION_URL": url,
            },
        )
        text_body = f"{cfg.app_name} ({category_label}) - {title}: {body}"
        return self.send_email(
            db,
            recipient_email=recipient_email,
            subject=f"{cfg.app_name}: {title}",
            html_body=html_body,
            text_body=text_body,
            email_type="app_notification",
            user_id=user_id,
            idempotency_key=idempotency_key,
        )
