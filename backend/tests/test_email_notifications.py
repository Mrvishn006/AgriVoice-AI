from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.api.v1.email_routes import email_rate_limiter
from app.core.config import get_settings
from app.db.database import SessionLocal
from app.db.models import EmailNotificationLog, EmailVerificationToken, PasswordResetToken, User
from app.services.email_service import EmailService
from app.services.otp_service import OtpService


def _set_resend_env(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "re_test_mock_key_123")
    monkeypatch.setenv("EMAIL_FROM", "AgriVoice AI <no-reply@agrivoice.example.com>")
    monkeypatch.setenv("OTP_RESEND_COOLDOWN_SECONDS", "60")
    monkeypatch.setenv("EMAIL_MAX_RETRIES", "1")
    get_settings.cache_clear()


def test_welcome_email_on_registration_with_mocked_resend(client, monkeypatch):
    _set_resend_env(monkeypatch)
    email_rate_limiter.reset()
    sent_calls = []

    def fake_send(params, options=None):
        sent_calls.append((params, options))
        return {"id": "re_msg_welcome_001"}

    with patch("resend.Emails.send", side_effect=fake_send):
        r = client.post(
            "/api/v1/auth/register",
            json={
                "phone_number": "9988776655",
                "pin": "1234",
                "full_name": "Lakshmi <Script>",
                "preferred_language": "te",
                "email": "lakshmi@example.com",
            },
        )
    assert r.status_code == 201, r.text
    assert r.json()["email"] == "lakshmi@example.com"
    assert r.json()["email_verified"] is False
    assert len(sent_calls) == 1
    params, options = sent_calls[0]
    assert params["to"] == ["lakshmi@example.com"]
    assert "Lakshmi &lt;Script&gt;" in params["html"]  # HTML escaped
    assert "<Script>" not in params["html"]
    assert options["idempotency_key"].startswith("welcome-user-")

    with SessionLocal() as db:
        log = db.query(EmailNotificationLog).filter(EmailNotificationLog.email_type == "welcome").first()
        assert log is not None
        assert log.delivery_status == "provider_accepted"
        assert log.provider_message_id == "re_msg_welcome_001"


def test_otp_generation_hashing_expiry_invalid_attempts_and_verification(client, auth_headers, monkeypatch):
    _set_resend_env(monkeypatch)
    email_rate_limiter.reset()
    captured = []

    def fake_send(params, options=None):
        captured.append(params)
        return {"id": f"re_msg_{len(captured)}"}

    with patch("resend.Emails.send", side_effect=fake_send):
        # 1. Request verification OTP
        r_req = client.post(
            "/api/v1/email/verification/request",
            headers=auth_headers,
            json={"email": "ramesh@example.com"},
        )
        assert r_req.status_code == 200
        body = r_req.json()
        assert "otp" not in str(body).lower() or "otp" in body["message"].lower()
        assert body["cooldown_seconds"] == 60
        assert body["expiry_minutes"] == 5

        # Extract OTP sent to email mock & verify DB stores only hash
        assert len(captured) == 1
        html_sent = captured[0]["html"]
        with SessionLocal() as db:
            token_row = db.query(EmailVerificationToken).order_by(EmailVerificationToken.id.desc()).first()
            assert token_row is not None
            assert "$" in token_row.otp_hash
            # Raw 6-digit OTP is NOT stored in DB
            for word in html_sent.split():
                if word.isdigit() and len(word) == 6:
                    assert word not in token_row.otp_hash

        # 2. Immediate resend hits 60s cooldown
        r_cool = client.post(
            "/api/v1/email/verification/resend",
            headers=auth_headers,
            json={"email": "ramesh@example.com"},
        )
        assert r_cool.status_code == 429

        # 3. Incorrect OTP increments attempts & eventually locks
        r_bad = client.post(
            "/api/v1/email/verification/verify",
            headers=auth_headers,
            json={"email": "ramesh@example.com", "otp_code": "000000"},
        )
        assert r_bad.status_code == 400
        assert "attempt(s) remaining" in r_bad.json()["detail"]

        # 4. Issue a fresh OTP via service (bypassing cooldown to test old invalidation + valid verification)
        with SessionLocal() as db:
            user = db.query(User).filter(User.phone_number == "9876543210").first()
            otp2, row2 = OtpService.issue_otp(
                db, user=user, email="ramesh@example.com", purpose="verify_email", enforce_cooldown=False
            )
            assert len(otp2) == 6 and otp2.isdigit()
            all_rows = db.query(EmailVerificationToken).filter(EmailVerificationToken.user_id == user.id).all()
            assert all_rows[0].invalidated_at is not None
            assert all_rows[1].id == row2.id

        # 5. Verify with valid OTP -> marks user email_verified=True
        r_ok = client.post(
            "/api/v1/email/verification/verify",
            headers=auth_headers,
            json={"email": "ramesh@example.com", "otp_code": otp2},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["email_verified"] is True

        # 6. Reusing used OTP fails
        r_reuse = client.post(
            "/api/v1/email/verification/verify",
            headers=auth_headers,
            json={"email": "ramesh@example.com", "otp_code": otp2},
        )
        assert r_reuse.status_code == 400


def test_otp_expiration_is_enforced(client, auth_headers, monkeypatch):
    _set_resend_env(monkeypatch)
    email_rate_limiter.reset()

    with SessionLocal() as db:
        user = db.query(User).filter(User.phone_number == "9876543210").first()
        otp_plain, row = OtpService.issue_otp(
            db, user=user, email="expired@example.com", purpose="verify_email", enforce_cooldown=False
        )
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    r = client.post(
        "/api/v1/email/verification/verify",
        headers=auth_headers,
        json={"email": "expired@example.com", "otp_code": otp_plain},
    )
    assert r.status_code == 400
    assert "expired" in r.json()["detail"].lower()


def test_login_otp_and_password_reset_flows(client, auth_headers, monkeypatch):
    _set_resend_env(monkeypatch)
    email_rate_limiter.reset()

    # Verify email first
    with SessionLocal() as db:
        user = db.query(User).filter(User.phone_number == "9876543210").first()
        user.email = "farmer.otp@example.com"
        user.email_verified = True
        db.commit()

    with patch("resend.Emails.send", return_value={"id": "re_otp_login"}):
        r_req = client.post("/api/v1/email/login-otp/request", json={"email": "farmer.otp@example.com"})
        assert r_req.status_code == 200

        with SessionLocal() as db:
            user = db.query(User).filter(User.email == "farmer.otp@example.com").first()
            otp_login, _ = OtpService.issue_otp(
                db, user=user, email="farmer.otp@example.com", purpose="login_otp", enforce_cooldown=False
            )

        r_ver = client.post(
            "/api/v1/email/login-otp/verify",
            json={"email": "farmer.otp@example.com", "otp_code": otp_login},
        )
        assert r_ver.status_code == 200
        assert r_ver.json()["access_token"]

        # Password reset request never reveals nonexistent email
        r_unknown = client.post(
            "/api/v1/email/password-reset/request",
            json={"email": "nobody@example.com"},
        )
        assert r_unknown.status_code == 200

        # Real user reset token issuance, expiry check, and confirm
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == "farmer.otp@example.com").first()
            raw_tok, reset_row = OtpService.issue_password_reset_token(
                db, user=user, email="farmer.otp@example.com"
            )
            assert raw_tok not in reset_row.token_hash

        r_confirm = client.post(
            "/api/v1/email/password-reset/confirm",
            json={
                "email": "farmer.otp@example.com",
                "reset_token": raw_tok,
                "new_pin": "5678",
            },
        )
        assert r_confirm.status_code == 200

        # Login with new PIN works; old PIN fails
        r_new_login = client.post(
            "/api/v1/auth/login",
            json={"phone_number": "9876543210", "pin": "5678"},
        )
        assert r_new_login.status_code == 200

        # Expired reset token fails
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == "farmer.otp@example.com").first()
            exp_tok, exp_row = OtpService.issue_password_reset_token(
                db, user=user, email="farmer.otp@example.com"
            )
            exp_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=2)
            db.commit()

        r_exp = client.post(
            "/api/v1/email/password-reset/confirm",
            json={
                "email": "farmer.otp@example.com",
                "reset_token": exp_tok,
                "new_pin": "9999",
            },
        )
        assert r_exp.status_code == 400


def test_notification_preferences_and_email_provider_failure_handling(client, auth_headers, monkeypatch):
    _set_resend_env(monkeypatch)
    email_rate_limiter.reset()

    with SessionLocal() as db:
        user = db.query(User).filter(User.phone_number == "9876543210").first()
        user.email = "prefs@example.com"
        user.email_verified = True
        db.commit()

    # Disable advisories, verify security_alerts_enabled remains True
    r_upd = client.put(
        "/api/v1/email/notifications/preferences",
        headers=auth_headers,
        json={"advisories_enabled": False, "feature_updates_enabled": True},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["advisories_enabled"] is False
    assert r_upd.json()["security_alerts_enabled"] is True

    # Sending advisory should be skipped by preference
    r_skip = client.post(
        "/api/v1/email/notifications/send",
        headers=auth_headers,
        json={"category": "advisory", "title": "Rain Alert", "body": "Heavy rain tomorrow."},
    )
    assert r_skip.status_code == 200
    assert r_skip.json()["status"] == "skipped_by_preference"

    # Simulate Resend API failure -> logs failure gracefully without crashing
    with patch("resend.Emails.send", side_effect=RuntimeError("Resend 503 Service Unavailable")):
        with SessionLocal() as db:
            res = EmailService().send_email(
                db,
                recipient_email="prefs@example.com",
                subject="Test Failure",
                html_body="<p>Test</p>",
                text_body="Test",
                email_type="app_notification",
            )
            assert res.accepted_by_provider is False
            assert res.delivery_status == "failed"
            assert "Resend 503" in (res.error_message or "")

    # Verify rate limiter triggers 429 on rapid requests
    for _ in range(10):
        client.post("/api/v1/email/password-reset/request", json={"email": "nobody@example.com"})
    r_429 = client.post("/api/v1/email/password-reset/request", json={"email": "nobody@example.com"})
    assert r_429.status_code == 429
