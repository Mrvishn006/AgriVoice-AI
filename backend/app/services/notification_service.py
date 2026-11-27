from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.db.models import EmailNotificationLog, User, UserNotificationPreference
from app.services.email_service import EmailSendResult, EmailService

CATEGORY_FIELD_MAP = {
    "advisory": ("advisories_enabled", "Agricultural Advisory"),
    "announcement": ("announcements_enabled", "App Announcement"),
    "feature_update": ("feature_updates_enabled", "New Feature Update"),
    "account_update": ("account_updates_enabled", "Account Update"),
    "service_update": ("account_updates_enabled", "Service Update"),
}


class NotificationService:
    """Manages email notification preferences, deduplicated security alerts, and app advisories."""

    def __init__(self, email_service: Optional[EmailService] = None) -> None:
        self.email_service = email_service or EmailService()

    @staticmethod
    def get_or_create_preferences(db: Session, user_id: int) -> UserNotificationPreference:
        pref = (
            db.query(UserNotificationPreference)
            .filter(UserNotificationPreference.user_id == user_id)
            .first()
        )
        if pref is None:
            pref = UserNotificationPreference(
                user_id=user_id,
                advisories_enabled=True,
                announcements_enabled=True,
                feature_updates_enabled=True,
                account_updates_enabled=True,
                security_alerts_enabled=True,
            )
            db.add(pref)
            db.commit()
            db.refresh(pref)
        return pref

    @staticmethod
    def update_preferences(
        db: Session,
        *,
        user_id: int,
        advisories_enabled: Optional[bool] = None,
        announcements_enabled: Optional[bool] = None,
        feature_updates_enabled: Optional[bool] = None,
        account_updates_enabled: Optional[bool] = None,
    ) -> UserNotificationPreference:
        pref = NotificationService.get_or_create_preferences(db, user_id)
        if advisories_enabled is not None:
            pref.advisories_enabled = advisories_enabled
        if announcements_enabled is not None:
            pref.announcements_enabled = announcements_enabled
        if feature_updates_enabled is not None:
            pref.feature_updates_enabled = feature_updates_enabled
        if account_updates_enabled is not None:
            pref.account_updates_enabled = account_updates_enabled
        # Essential security emails must remain enabled
        pref.security_alerts_enabled = True
        db.commit()
        db.refresh(pref)
        return pref

    def send_security_notification(
        self,
        db: Session,
        *,
        user: User,
        event_code: str,
        event_title: str,
        event_details: str,
        target_email: Optional[str] = None,
    ) -> Optional[EmailSendResult]:
        recipient = (target_email or user.email or "").strip().lower()
        if not recipient:
            return None

        # Deduplicate identical security notification within 2 minutes
        now = datetime.now(timezone.utc)
        bucket = int(now.timestamp() // 120)
        idem_key = f"sec-{user.id}-{event_code}-{recipient}-{bucket}"

        recent = (
            db.query(EmailNotificationLog)
            .filter(EmailNotificationLog.idempotency_key == idem_key)
            .first()
        )
        if recent is not None:
            return None

        # Enforce mandatory security alert preference flag
        self.get_or_create_preferences(db, user.id)

        return self.email_service.send_security_alert_email(
            db,
            user_id=user.id,
            full_name=user.full_name,
            recipient_email=recipient,
            event_title=event_title,
            event_details=event_details,
            event_time_utc=now.strftime("%Y-%m-%d %H:%M:%S UTC"),
            idempotency_key=idem_key,
        )

    def send_application_notification(
        self,
        db: Session,
        *,
        user: User,
        category: str,
        title: str,
        body: str,
        action_label: str = "Open AgriVoice AI",
        action_url: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Optional[EmailSendResult]:
        if not user.email or not user.email_verified:
            return None

        pref = self.get_or_create_preferences(db, user.id)
        field_name, category_label = CATEGORY_FIELD_MAP.get(
            category, ("advisories_enabled", "Agricultural Notification")
        )
        if not getattr(pref, field_name, True):
            return None

        return self.email_service.send_application_notification_email(
            db,
            user_id=user.id,
            full_name=user.full_name,
            recipient_email=user.email,
            category_label=category_label,
            title=title,
            body=body,
            action_label=action_label,
            action_url=action_url,
            idempotency_key=idempotency_key,
        )
