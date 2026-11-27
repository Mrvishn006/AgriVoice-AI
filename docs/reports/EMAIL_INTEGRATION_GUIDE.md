# AgriVoice AI — Resend Email Integration Guide (`EMAIL_INTEGRATION_GUIDE.md`)

This guide explains how to configure, test, and deploy the **Resend** transactional email system integrated into AgriVoice AI (`welcome_email`, `otp_verification`, `login_otp`, `password_reset`, `security_alert`, and `app_notification`).

---

## 1. Create a Resend Account
1. Go to [https://resend.com](https://resend.com) and sign up for a free or paid account.
2. Verify your account email address.

## 2. Generate an API Key
1. In the Resend Dashboard, open **API Keys** -> **Create API Key**.
2. Name it e.g. `agrivoice-backend-prod`.
3. Select **Sending access** (scoped to your verified domain if desired).
4. Copy the generated `re_...` secret key immediately (Resend displays it once).
5. **Never** commit this key to Git or place it inside the Android project. Put it only in `backend/.env`.

## 3. Configure Sender Email (`EMAIL_FROM`)
- Format: `AgriVoice AI <no-reply@yourdomain.com>`
- **Testing without a domain**: Resend provides `onboarding@resend.dev` strictly for sending test emails to the email address that owns your Resend account. For real farmers/users, you must verify a custom domain.

## 4. Verify a Custom Domain in Resend
1. In Resend Dashboard, open **Domains** -> **Add Domain** (for example `mail.yourdomain.com` or `yourdomain.com`).
2. Select your sending region (e.g. `ap-south-1` / closest region).
3. Resend displays DNS records for verification.

## 5. Configure SPF, DKIM, and DMARC
Add the exact DNS records shown by Resend at your DNS provider (Cloudflare, Route 53, GoDaddy, Namecheap):
- **DKIM (TXT)**: `resend._domainkey.<domain>` -> public key provided by Resend (essential for authenticity).
- **SPF (TXT / MX on bounce subdomain `send.<domain>`)**: Authorizes Resend/Amazon SES mail servers to send on behalf of your domain.
- **DMARC (TXT at `_dmarc.<domain>`)**: Start with monitoring policy:
  ```text
  v=DMARC1; p=none; rua=mailto:dmarc@yourdomain.com; pct=100; adkim=s; aspf=s
  ```
  After confirming clean delivery reports, tighten `p=quarantine` or `p=reject`.
- Click **Verify DNS Records** in Resend and wait until status turns **Verified**.

## 6. Configure Backend Environment Variables
Copy `backend/.env.example` to `backend/.env` and set:
```env
APP_NAME="AgriVoice AI"
APP_URL="https://yourdomain.com"
RESEND_API_KEY="re_your_actual_resend_api_key"
EMAIL_FROM="AgriVoice AI <no-reply@yourdomain.com>"
OTP_EXPIRY_MINUTES=5
OTP_RESEND_COOLDOWN_SECONDS=60
OTP_MAX_ATTEMPTS=5
PASSWORD_RESET_EXPIRY_MINUTES=15
EMAIL_HTTP_TIMEOUT_SECONDS=10
EMAIL_MAX_RETRIES=2
```

## 7. Run the Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
On startup, `init_db()` ensures `email_verification_tokens`, `password_reset_tokens`, `email_notification_logs`, `user_notification_preferences`, and the `users.email` / `email_verified` / `email_verified_at` columns exist. For MySQL production databases, you can also run `backend/schema.sql`.

## 8. Send Your First Real Test Email
1. Register or sign in via the Android app or Swagger UI (`http://localhost:8000/docs`).
2. Call `POST /api/v1/email/verification/request` with `{"email": "your-email@example.com"}` (or open **Profile & Settings -> Verify Email with OTP** in the Android app).
3. Check the inbox (and spam folder on first send) for the green-and-white AgriVoice AI 6-digit OTP email.
4. Inspect `email_notification_logs` in MySQL/SQLite to verify `delivery_status = 'provider_accepted'` and the `provider_message_id`.

## 9. Production Deployment Checklist
- Use HTTPS (`https://`) between Android and FastAPI.
- Store `RESEND_API_KEY` and `SECRET_KEY` in a secret manager / environment variables (not `.env` committed to source control).
- Run FastAPI behind a reverse proxy (Nginx / Cloud Run / Gunicorn+Uvicorn workers) with a real MySQL 8.0 database (`DATABASE_URL="mysql+pymysql://..."`).
- Optionally configure Resend Webhooks (`/webhooks/resend` if added later) to upgrade `provider_accepted` logs to `delivered` / `bounced` events.

## 10. Troubleshooting Email Delivery Errors
| Symptom | Cause | Fix |
|---|---|---|
| `delivery_status = skipped_unconfigured` | `RESEND_API_KEY` or `EMAIL_FROM` is empty | Set both in `backend/.env` and restart FastAPI |
| `403 validation_error` from Resend | Sending to external emails using `onboarding@resend.dev` or unverified domain | Verify custom domain + DNS records in Resend |
| `429 Too Many Requests` | OTP resend cooldown (60s) or IP rate limit (10 req/min) | Wait for countdown timer to finish |
| Emails land in Spam | Missing DMARC or brand-new domain | Configure SPF, DKIM, and DMARC and warm up sending volume |

## 11. Resend Free-Tier Limitations
- Resend's free tier includes **100 emails/day** and **3,000 emails/month** (subject to Resend's current pricing terms) and restricts sending without a verified domain to your own account email (`onboarding@resend.dev`).

## 12. Security Best Practices Implemented
- **Hashed Tokens Only**: OTPs and password reset tokens are hashed with HMAC-SHA256 + per-token random salt; plaintext OTPs/tokens are never stored or logged.
- **Brute-Force Protection**: 5-minute OTP expiry, 5 max verification attempts, 60-second resend cooldown, previous OTP invalidation, and sliding-window rate limits.
- **Anti-Enumeration**: Password reset and login OTP requests return neutral responses without disclosing whether an email exists.
- **Mandatory Security Emails**: New sign-ins, PIN changes, and email changes always notify the account owner and cannot be disabled by optional marketing/notification toggles.
- **Zero Secrets in APK**: Resend is called exclusively by the Python FastAPI backend.
