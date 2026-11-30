from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class RegisterRequest(BaseModel):
    phone_number: str = Field(..., min_length=8, max_length=20)
    pin: str = Field(..., min_length=4, max_length=32)
    full_name: str = Field(default="Farmer", min_length=1, max_length=120)
    preferred_language: str = Field(default="te", max_length=16)
    email: Optional[EmailStr] = None
    village: Optional[str] = Field(default=None, max_length=120)
    district: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=100)


class LoginRequest(BaseModel):
    phone_number: Optional[str] = Field(default=None, min_length=8, max_length=20)
    email: Optional[EmailStr] = None
    pin: str = Field(..., min_length=4, max_length=32)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    full_name: str
    preferred_language: str
    email: Optional[str] = None
    email_verified: bool = False


# --- Languages ---
class LanguageInfo(BaseModel):
    code: str
    bcp47_locale: str
    name_en: str
    native_name: str
    is_scheduled_indian: bool
    priority_tested: bool
    ui_localized: bool
    speech_support_note: str


# --- Profile & Preferences ---
class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[EmailStr] = None
    village: Optional[str] = Field(default=None, max_length=120)
    district: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=100)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    preferred_language: Optional[str] = Field(default=None, max_length=16)
    voice_speed: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    auto_speak_responses: Optional[bool] = None
    primary_crops: Optional[list[str]] = None
    soil_type: Optional[str] = Field(default=None, max_length=60)
    irrigation_method: Optional[str] = Field(default=None, max_length=60)
    location_consent: Optional[bool] = None
    camera_consent: Optional[bool] = None
    mic_consent: Optional[bool] = None


class UserProfileResponse(BaseModel):
    user_id: int
    phone_number: str
    email: Optional[str] = None
    email_verified: bool = False
    full_name: str
    village: Optional[str]
    district: Optional[str]
    state: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    preferred_language: str
    voice_speed: float
    auto_speak_responses: bool
    primary_crops: list[str]
    soil_type: Optional[str]
    irrigation_method: Optional[str]
    location_consent: bool
    camera_consent: bool
    mic_consent: bool


# --- Email, OTP, Password Reset & Notifications ---
class EmailVerificationRequest(BaseModel):
    email: Optional[EmailStr] = None


class EmailVerificationVerifyRequest(BaseModel):
    email: Optional[EmailStr] = None
    otp_code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class LoginOtpRequest(BaseModel):
    email: EmailStr


class LoginOtpVerifyRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    email: EmailStr
    reset_token: str = Field(..., min_length=12, max_length=256)
    new_pin: str = Field(..., min_length=4, max_length=32)


class EmailActionResponse(BaseModel):
    status: str
    message: str
    delivery_status: Optional[str] = None
    cooldown_seconds: Optional[int] = None
    expiry_minutes: Optional[int] = None
    email_verified: Optional[bool] = None


class EmailStatusResponse(BaseModel):
    email: Optional[str] = None
    email_verified: bool = False
    provider_configured: bool = False


class NotificationPreferencesResponse(BaseModel):
    advisories_enabled: bool
    announcements_enabled: bool
    feature_updates_enabled: bool
    account_updates_enabled: bool
    security_alerts_enabled: bool = True


class NotificationPreferencesUpdateRequest(BaseModel):
    advisories_enabled: Optional[bool] = None
    announcements_enabled: Optional[bool] = None
    feature_updates_enabled: Optional[bool] = None
    account_updates_enabled: Optional[bool] = None


class SendAppNotificationRequest(BaseModel):
    category: str = Field(
        default="advisory",
        pattern="^(advisory|announcement|feature_update|account_update|service_update)$",
    )
    title: str = Field(..., min_length=3, max_length=180)
    body: str = Field(..., min_length=3, max_length=2000)


# --- Assistant / Voice ---
class AssistantAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    language_code: str = Field(default="auto", max_length=16)
    session_id: Optional[str] = Field(default=None, max_length=64)
    input_mode: str = Field(default="voice", pattern="^(voice|text)$")
    assistant_mode: str = Field(default="auto", pattern="^(auto|agriculture|general)$")
    response_style: str = Field(default="balanced", pattern="^(short|balanced|detailed)$")
    crop_context: Optional[dict[str, Any]] = None


class AssistantAskResponse(BaseModel):
    session_id: str
    language_code: str
    detected_language: str = "en"
    code_switched: bool = False
    bcp47_locale: str
    answer_text: str
    intent: str
    assistant_mode_used: str = "agriculture"
    follow_up_questions: list[str]
    confidence_note: str
    provider_used: str
    data_classification: str = "VERIFIED OFFLINE KNOWLEDGE"
    sources: list[str] = Field(default_factory=list)
    mandi_results: list[dict[str, Any]] = Field(default_factory=list)
    mandi_meta: Optional[dict[str, Any]] = None
    is_live_ai: bool = False
    created_at: datetime


class ConversationSummarizeRequest(BaseModel):
    session_id: Optional[str] = Field(default=None, max_length=64)
    language_code: str = Field(default="en", max_length=16)


class ConversationSummarizeResponse(BaseModel):
    summary: str
    message_count: int
    language_code: str
    provider_used: str


class ConversationItem(BaseModel):
    id: int
    session_id: str
    role: str
    language_code: str
    message_text: str
    input_mode: str
    intent: Optional[str]
    follow_up_questions: list[str]
    confidence_note: Optional[str]
    created_at: datetime


class SpeechTranscribeResponse(BaseModel):
    transcript: str
    detected_language: str
    confidence: Optional[float]
    provider_used: str
    is_available: bool
    message: str


class SpeechSynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=3000)
    language_code: str = Field(default="en", max_length=16)
    voice_id: str = Field(default="vani_warm_te", max_length=64)
    speaking_rate: float = Field(default=0.95, ge=0.6, le=1.5)


class VoiceProfileItem(BaseModel):
    voice_id: str
    display_name: str
    gender: str = "female"
    accent: str
    primary_languages: list[str]
    description: str


class SpeechSynthesizeResponse(BaseModel):
    audio_base64: Optional[str] = None
    mime_type: Optional[str] = None
    language_code: str
    voice_id: str = "vani_warm_te"
    provider_used: str
    is_available: bool
    message: str


# --- Crop Doctor ---
class PossibleCause(BaseModel):
    name: str
    likelihood: str
    reasoning: str


class CropDoctorCandidate(BaseModel):
    class_id: str
    crop: str
    disease_name: str
    confidence: float
    registry_id: Optional[str] = None


class CropDoctorResponse(BaseModel):
    analysis_id: int
    crop_type: Optional[str]
    crop_age_days: Optional[int]
    possible_causes: list[PossibleCause]
    top_candidates: list[CropDoctorCandidate] = Field(default_factory=list)
    confidence_level: str
    confidence_score: float
    is_uncertain: bool = True
    is_healthy: bool = False
    unsupported_crop: bool = False
    uncertainty_reason: Optional[str] = None
    follow_up_questions: list[str]
    safe_next_steps: list[str]
    prevention_guidance: list[str]
    recommend_expert: bool
    disclaimer: str
    provider_used: str
    model_version: Optional[str] = "MobileNetV3-Small ONNX v1.0"
    inference_mode: Optional[str] = None
    image_metadata: dict[str, Any] = Field(default_factory=dict)
    is_live_ai: bool = False
    image_retained: bool = True
    image_quality_note: Optional[str] = None
    created_at: datetime


class CropDoctorSupportedCropItem(BaseModel):
    crop: str
    total_entries: int
    visual_model_classes: int
    advisory_only_classes: int


class DiseaseKnowledgeItem(BaseModel):
    id: str
    crop: str
    disease_name: str
    scientific_name: Optional[str] = None
    common_symptoms: str
    visual_symptoms: str
    causes: str
    favorable_conditions: str
    preventive_measures: list[str]
    safe_management_guidance: str
    references: list[str]
    dataset_source: str
    model_supported: bool


class CropDoctorModelInfoResponse(BaseModel):
    model_available: bool
    architecture: str
    runtime: str
    model_file: Optional[str] = None
    model_size_bytes: int = 0
    num_classes: int = 0
    supported_visual_crops: list[str] = Field(default_factory=list)
    temperature: float = 1.0
    confidence_threshold: float = 0.45
    evaluation_summary: dict[str, Any] = Field(default_factory=dict)
    datasets: list[dict[str, Any]] = Field(default_factory=list)


class CropDoctorHealthResponse(BaseModel):
    status: str
    local_onnx_ready: bool
    registry_diseases_count: int
    cloud_vision_configured: bool


# --- Crops & Alerts ---
class CropInfoItem(BaseModel):
    crop_key: str
    name_en: str
    name_te: Optional[str]
    name_hi: Optional[str]
    season: str
    water_requirement_mm: Optional[str]
    ideal_soil: Optional[str]
    common_diseases: list[str]
    cultivation_summary: Optional[str]


class UserAlertItem(BaseModel):
    id: int
    alert_type: str
    severity: str
    title: str
    message: str
    language_code: str
    is_read: bool
    created_at: datetime


class CreateAlertRequest(BaseModel):
    alert_type: str = Field(default="irrigation", max_length=40)
    severity: str = Field(default="info", max_length=20)
    title: str = Field(..., min_length=2, max_length=180)
    message: str = Field(..., min_length=2, max_length=1000)
    language_code: str = Field(default="en", max_length=16)


# --- Weather ---
class HourlyForecastItem(BaseModel):
    time: str
    temperature_c: float
    precipitation_probability_pct: Optional[float] = None
    precipitation_mm: float = 0.0
    condition: str


class ForecastDay(BaseModel):
    date: str
    temp_max_c: float
    temp_min_c: float
    rain_mm: float
    precipitation_probability_max_pct: Optional[float] = None
    et0_mm: Optional[float] = None
    condition: str


class FarmingAlertItem(BaseModel):
    type: str
    severity: str
    title: str
    message: str


class GeocodedLocationItem(BaseModel):
    name: str
    admin1: Optional[str] = None
    admin2: Optional[str] = None
    country: Optional[str] = None
    latitude: float
    longitude: float


class WeatherResponse(BaseModel):
    location_name: str
    latitude: float
    longitude: float
    temperature_c: float
    apparent_temperature_c: Optional[float] = None
    humidity_pct: float
    wind_speed_kmh: float
    wind_direction_deg: Optional[float] = None
    wind_direction_cardinal: Optional[str] = None
    rainfall_mm: float
    precipitation_probability_pct: Optional[float] = None
    condition: str
    hourly_forecast: list[HourlyForecastItem] = Field(default_factory=list)
    forecast: list[ForecastDay]
    farming_alerts: list[FarmingAlertItem]
    data_source: str
    is_live: bool
    is_cached: bool
    last_updated: str


# --- Mandi ---
class MandiPriceItem(BaseModel):
    commodity: str
    variety: Optional[str] = None
    grade: Optional[str] = None
    market_name: str
    district: str
    state: str
    min_price_inr: float
    max_price_inr: float
    modal_price_inr: float
    price_per_kg_inr: Optional[float] = None
    unit: str
    price_date: str
    data_source: str
    source_status: str = "DEMO"
    is_live: bool
    is_demo: bool


class MandiPriceResponse(BaseModel):
    items: list[MandiPriceItem]
    is_live: bool
    is_demo: bool
    status: str = "DEMO"
    data_source: str
    notice: str
    last_updated: str
    total: int = 0
    page: int = 1
    page_size: int = 25


class MandiCompareResponse(BaseModel):
    commodity: str
    state: Optional[str] = None
    status: str
    data_source: str
    notice: str
    highest_modal_market: Optional[str] = None
    highest_modal_price_inr: Optional[float] = None
    lowest_modal_price_inr: Optional[float] = None
    price_spread_inr: float = 0.0
    markets: list[MandiPriceItem]
    last_updated: str


class MandiCommodityItem(BaseModel):
    commodity: str
    record_count: int
    latest_date: str


class MandiMarketItem(BaseModel):
    market_name: str
    district: str
    state: str
    latest_date: str


class MandiSourceStatusItem(BaseModel):
    name: str
    display_name: str
    requires_personal_key: bool
    public_fallback_active: bool
    configured: bool
    circuit_breaker: dict[str, Any]
    notes: str


class MandiHealthResponse(BaseModel):
    status: str
    live_or_cached_records: int
    demo_records: int
    latest_non_demo_price_date: Optional[str] = None
    last_sync_at: Optional[str] = None
    last_sync_source: Optional[str] = None
    last_sync_error: Optional[str] = None
    circuit_breakers: dict[str, Any]


# --- Irrigation ---
class IrrigationAdviceRequest(BaseModel):
    crop: str = Field(default="", max_length=100)
    soil_type: str = Field(default="", max_length=60)
    irrigation_method: str = Field(default="", max_length=60)
    growth_stage: str = Field(default="vegetative", max_length=60)
    location_name: Optional[str] = Field(default=None, max_length=120)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    language_code: str = Field(default="en", max_length=16)


class IrrigationAdviceResponse(BaseModel):
    recommendation: str
    action_status: str  # irrigate_today | delay_rain_expected | light_irrigation | monitor | insufficient_info
    next_window: str
    estimated_water_note: str
    reasons: list[str]
    weather_considered: Optional[dict[str, Any]]
    water_saving_tips: list[str]
    sufficient_info: bool = True
    missing_fields: list[str] = Field(default_factory=list)
    inputs_used: dict[str, Any] = Field(default_factory=dict)
    formula_method: Optional[str] = None
    calculated_estimate: dict[str, Any] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    data_classification: str = "VERIFIED OFFLINE KNOWLEDGE"


# --- Farming Knowledge ---
class KnowledgeArticle(BaseModel):
    id: str
    category: str
    category_label: str
    title: str
    summary: str
    key_steps: list[str]
    crops_applicable: list[str]
    language_code: str = "en"
    source: str = "ICAR / KVK Agricultural Extension Advisory"
    source_url: str = "https://icar.org.in/"
    data_classification: str = "VERIFIED OFFLINE KNOWLEDGE"
    updated_at: str = "2026-11-01"


# --- Government Schemes ---
class GovernmentScheme(BaseModel):
    id: str
    name: str
    short_name: str
    ministry_or_state: str
    category: str
    summary: str
    eligibility: list[str]
    benefits: list[str]
    required_documents: list[str]
    application_steps: list[str]
    official_url: str
    source_url: Optional[str] = None
    verification_status: Optional[str] = None
    last_verified: str


# --- Bookmarks, Search History & Diagnostics ---
class BookmarkCreateRequest(BaseModel):
    item_id: str = Field(..., min_length=1, max_length=120)
    item_kind: str = Field(..., pattern="^(knowledge|scheme|disease)$")
    title: str = Field(..., min_length=1, max_length=255)


class BookmarkItem(BaseModel):
    id: int
    item_id: str
    item_kind: str
    title: str
    created_at: datetime


class SearchHistoryCreateRequest(BaseModel):
    feature: str = Field(..., pattern="^(mandi|weather|knowledge|schemes)$")
    query_text: str = Field(..., min_length=1, max_length=255)
    filters_json: Optional[dict[str, Any]] = None


class SearchHistoryItem(BaseModel):
    id: int
    feature: str
    query_text: str
    filters_json: Optional[dict[str, Any]] = None
    created_at: datetime


class ServiceDiagnosticItem(BaseModel):
    service_id: str
    service_name: str
    data_source: str
    connection_status: str
    last_successful_request: Optional[str] = None
    last_successful_data_update: Optional[str] = None
    last_error: Optional[str] = None
    api_response_status: Optional[str] = None
    cache_status: str
    records_retrieved: int
    extra_notes: Optional[str] = None
    updated_at: str
