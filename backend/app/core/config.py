from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    APP_NAME: str = "AgriVoice AI"
    APP_ENV: str = "development"
    APP_URL: str = "https://agrivoice.example.com"
    CORS_ORIGINS: str = "*"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Security
    SECRET_KEY: str = "dev-insecure-change-me-in-production-agrivoice-ai-secret"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days

    # Database (MySQL in production; SQLite default for zero-config local dev)
    DATABASE_URL: str = "sqlite:///./agrivoice_dev.db"

    # Transactional Email (Resend - server-side only)
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = ""
    OTP_EXPIRY_MINUTES: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_MAX_ATTEMPTS: int = 5
    PASSWORD_RESET_EXPIRY_MINUTES: int = 15
    EMAIL_HTTP_TIMEOUT_SECONDS: int = 10
    EMAIL_MAX_RETRIES: int = 2

    # AI Provider Config (never exposed to Android client)
    AI_PROVIDER: str = "auto"  # auto | gemini | openai | sarvam | rule_based
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    SARVAM_API_KEY: str = ""

    # Speech & Vision ML Provider Config
    SPEECH_PROVIDER: str = "auto"  # auto | sarvam | azure | google | openai | elevenlabs | none
    SARVAM_TTS_MODEL: str = "bulbul:v2"
    SARVAM_TTS_SPEAKER: str = "anushka"
    OPENAI_TTS_MODEL: str = "tts-1"
    GOOGLE_TTS_API_KEY: str = ""
    AZURE_SPEECH_KEY: str = ""
    AZURE_SPEECH_REGION: str = "centralindia"
    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_VOICE_ID: str = "EXAVITQu4vr4xnSDxMaL"
    HF_API_TOKEN: str = ""
    HF_PLANT_DISEASE_MODEL: str = "linkanjarad/mobilenet_v2_1.0_224-plant-disease-identification"

    # Weather Config (Open-Meteo works live without API key)
    OPENWEATHER_API_KEY: str = ""
    WEATHER_CACHE_TTL_MINUTES: int = 30

    # Mandi / Agmarknet Config
    DATA_GOV_API_KEY: str = ""
    DATA_GOV_MANDI_RESOURCE_ID: str = "9ef84268-d588-465a-a308-a864a43d0070"
    DATA_GOV_VARIETY_RESOURCE_ID: str = "35985678-0d79-46b4-9ed6-6f13308a1d24"
    # Official Open Government Data (OGD) India portal public evaluation key (catalog docs)
    DATA_GOV_PUBLIC_DOC_KEY: str = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
    DATA_GOV_USE_PUBLIC_FALLBACK: bool = True
    CEDA_API_KEY: str = ""
    MANDI_CACHE_TTL_MINUTES: int = 180
    ENABLE_MANDI_BACKGROUND_SYNC: bool = False

    # File Uploads & Privacy Retention
    UPLOAD_DIR: str = "./uploads"
    MAX_IMAGE_SIZE_MB: int = 10
    IMAGE_RETENTION_DAYS: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def is_mysql(self) -> bool:
        return self.DATABASE_URL.startswith("mysql")

    @property
    def is_email_configured(self) -> bool:
        return bool(self.RESEND_API_KEY.strip() and self.EMAIL_FROM.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        return origins or ["*"]

    def production_config_issues(self) -> list[str]:
        """Return non-secret configuration gaps that must be fixed before public production launch."""
        issues: list[str] = []
        if "change-me" in self.SECRET_KEY or len(self.SECRET_KEY) < 32:
            issues.append("SECRET_KEY uses insecure default or is shorter than 32 characters")
        if "example.com" in self.APP_URL.lower():
            issues.append("APP_URL uses placeholder domain (example.com)")
        if not self.is_mysql and self.APP_ENV.lower() == "production":
            issues.append("DATABASE_URL is not configured for MySQL in production mode")
        if self.APP_ENV.lower() == "production" and self.cors_origin_list == ["*"]:
            issues.append("CORS_ORIGINS is wildcard '*' in production mode")
        return issues


@lru_cache
def get_settings() -> Settings:
    return Settings()
