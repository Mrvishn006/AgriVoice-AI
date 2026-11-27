from dataclasses import dataclass
from app.core.config import get_settings


@dataclass(frozen=True)
class EmailConfig:
    """Centralized email configuration derived from environment settings."""

    resend_api_key: str
    email_from: str
    app_name: str
    app_url: str
    otp_expiry_minutes: int
    otp_resend_cooldown_seconds: int
    otp_max_attempts: int
    password_reset_expiry_minutes: int
    timeout_seconds: int
    max_retries: int

    @property
    def is_configured(self) -> bool:
        return bool(self.resend_api_key.strip() and self.email_from.strip())


def get_email_config() -> EmailConfig:
    s = get_settings()
    return EmailConfig(
        resend_api_key=s.RESEND_API_KEY.strip(),
        email_from=s.EMAIL_FROM.strip(),
        app_name=s.APP_NAME.strip() or "AgriVoice AI",
        app_url=s.APP_URL.strip() or "https://agrivoice.example.com",
        otp_expiry_minutes=max(1, s.OTP_EXPIRY_MINUTES),
        otp_resend_cooldown_seconds=max(10, s.OTP_RESEND_COOLDOWN_SECONDS),
        otp_max_attempts=max(1, s.OTP_MAX_ATTEMPTS),
        password_reset_expiry_minutes=max(5, s.PASSWORD_RESET_EXPIRY_MINUTES),
        timeout_seconds=max(3, s.EMAIL_HTTP_TIMEOUT_SECONDS),
        max_retries=max(0, s.EMAIL_MAX_RETRIES),
    )
