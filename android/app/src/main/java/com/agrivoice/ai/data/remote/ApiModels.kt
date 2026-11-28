package com.agrivoice.ai.data.remote

import com.google.gson.annotations.SerializedName

data class RegisterRequestDto(
    @SerializedName("phone_number") val phoneNumber: String,
    @SerializedName("pin") val pin: String,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("preferred_language") val preferredLanguage: String,
    @SerializedName("email") val email: String? = null,
    @SerializedName("village") val village: String? = null,
    @SerializedName("district") val district: String? = null,
    @SerializedName("state") val state: String? = null
)

data class LoginRequestDto(
    @SerializedName("phone_number") val phoneNumber: String,
    @SerializedName("pin") val pin: String
)

data class AuthResponseDto(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String,
    @SerializedName("user_id") val userId: Long,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("preferred_language") val preferredLanguage: String,
    @SerializedName("email") val email: String? = null,
    @SerializedName("email_verified") val emailVerified: Boolean = false
)

data class LanguageInfoDto(
    @SerializedName("code") val code: String,
    @SerializedName("bcp47_locale") val bcp47Locale: String,
    @SerializedName("name_en") val nameEn: String,
    @SerializedName("native_name") val nativeName: String,
    @SerializedName("is_scheduled_indian") val isScheduledIndian: Boolean,
    @SerializedName("priority_tested") val priorityTested: Boolean,
    @SerializedName("ui_localized") val uiLocalized: Boolean,
    @SerializedName("speech_support_note") val speechSupportNote: String
)

data class ProfileUpdateRequestDto(
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("village") val village: String? = null,
    @SerializedName("district") val district: String? = null,
    @SerializedName("state") val state: String? = null,
    @SerializedName("latitude") val latitude: Double? = null,
    @SerializedName("longitude") val longitude: Double? = null,
    @SerializedName("preferred_language") val preferredLanguage: String? = null,
    @SerializedName("voice_speed") val voiceSpeed: Float? = null,
    @SerializedName("auto_speak_responses") val autoSpeakResponses: Boolean? = null,
    @SerializedName("primary_crops") val primaryCrops: List<String>? = null,
    @SerializedName("soil_type") val soilType: String? = null,
    @SerializedName("irrigation_method") val irrigationMethod: String? = null,
    @SerializedName("location_consent") val locationConsent: Boolean? = null,
    @SerializedName("camera_consent") val cameraConsent: Boolean? = null,
    @SerializedName("mic_consent") val micConsent: Boolean? = null
)

data class UserProfileDto(
    @SerializedName("user_id") val userId: Long,
    @SerializedName("phone_number") val phoneNumber: String,
    @SerializedName("email") val email: String? = null,
    @SerializedName("email_verified") val emailVerified: Boolean = false,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("village") val village: String?,
    @SerializedName("district") val district: String?,
    @SerializedName("state") val state: String?,
    @SerializedName("latitude") val latitude: Double?,
    @SerializedName("longitude") val longitude: Double?,
    @SerializedName("preferred_language") val preferredLanguage: String,
    @SerializedName("voice_speed") val voiceSpeed: Float,
    @SerializedName("auto_speak_responses") val autoSpeakResponses: Boolean,
    @SerializedName("primary_crops") val primaryCrops: List<String>,
    @SerializedName("soil_type") val soilType: String?,
    @SerializedName("irrigation_method") val irrigationMethod: String?
)

data class AssistantAskRequestDto(
    @SerializedName("question") val question: String,
    @SerializedName("language_code") val languageCode: String,
    @SerializedName("session_id") val sessionId: String? = null,
    @SerializedName("input_mode") val inputMode: String = "voice",
    @SerializedName("crop_context") val cropContext: Map<String, Any>? = null
)

data class AssistantAskResponseDto(
    @SerializedName("session_id") val sessionId: String,
    @SerializedName("language_code") val languageCode: String,
    @SerializedName("bcp47_locale") val bcp47Locale: String,
    @SerializedName("answer_text") val answerText: String,
    @SerializedName("intent") val intent: String,
    @SerializedName("follow_up_questions") val followUpQuestions: List<String>,
    @SerializedName("confidence_note") val confidenceNote: String,
    @SerializedName("provider_used") val providerUsed: String,
    @SerializedName("is_live_ai") val isLiveAi: Boolean = false,
    @SerializedName("created_at") val createdAt: String
)

data class ConversationItemDto(
    @SerializedName("id") val id: Long,
    @SerializedName("session_id") val sessionId: String,
    @SerializedName("role") val role: String,
    @SerializedName("language_code") val languageCode: String,
    @SerializedName("message_text") val messageText: String,
    @SerializedName("input_mode") val inputMode: String,
    @SerializedName("intent") val intent: String?,
    @SerializedName("follow_up_questions") val followUpQuestions: List<String>,
    @SerializedName("confidence_note") val confidenceNote: String?,
    @SerializedName("created_at") val createdAt: String
)

data class SpeechTranscribeResponseDto(
    @SerializedName("transcript") val transcript: String,
    @SerializedName("detected_language") val detectedLanguage: String,
    @SerializedName("confidence") val confidence: Float?,
    @SerializedName("provider_used") val providerUsed: String,
    @SerializedName("is_available") val isAvailable: Boolean,
    @SerializedName("message") val message: String
)

data class ClearHistoryResponseDto(
    @SerializedName("deleted_messages") val deletedMessages: Int,
    @SerializedName("status") val status: String
)

data class PossibleCauseDto(
    @SerializedName("name") val name: String,
    @SerializedName("likelihood") val likelihood: String,
    @SerializedName("reasoning") val reasoning: String
)

data class CropDoctorCandidateDto(
    @SerializedName("class_id") val classId: String,
    @SerializedName("crop") val crop: String,
    @SerializedName("disease_name") val diseaseName: String,
    @SerializedName("confidence") val confidence: Float,
    @SerializedName("registry_id") val registryId: String? = null
)

data class CropDoctorResponseDto(
    @SerializedName("analysis_id") val analysisId: Long,
    @SerializedName("crop_type") val cropType: String?,
    @SerializedName("crop_age_days") val cropAgeDays: Int?,
    @SerializedName("possible_causes") val possibleCauses: List<PossibleCauseDto>,
    @SerializedName("top_candidates") val topCandidates: List<CropDoctorCandidateDto> = emptyList(),
    @SerializedName("confidence_level") val confidenceLevel: String,
    @SerializedName("confidence_score") val confidenceScore: Float,
    @SerializedName("is_uncertain") val isUncertain: Boolean = false,
    @SerializedName("is_healthy") val isHealthy: Boolean = false,
    @SerializedName("unsupported_crop") val unsupportedCrop: Boolean = false,
    @SerializedName("uncertainty_reason") val uncertaintyReason: String? = null,
    @SerializedName("follow_up_questions") val followUpQuestions: List<String>,
    @SerializedName("safe_next_steps") val safeNextSteps: List<String>,
    @SerializedName("prevention_guidance") val preventionGuidance: List<String>,
    @SerializedName("recommend_expert") val recommendExpert: Boolean,
    @SerializedName("disclaimer") val disclaimer: String,
    @SerializedName("provider_used") val providerUsed: String,
    @SerializedName("is_live_ai") val isLiveAi: Boolean = false,
    @SerializedName("image_retained") val imageRetained: Boolean = true,
    @SerializedName("image_quality_note") val imageQualityNote: String? = null,
    @SerializedName("created_at") val createdAt: String
)

data class CropInfoDto(
    @SerializedName("crop_key") val cropKey: String,
    @SerializedName("name_en") val nameEn: String,
    @SerializedName("name_te") val nameTe: String?,
    @SerializedName("name_hi") val nameHi: String?,
    @SerializedName("season") val season: String,
    @SerializedName("water_requirement_mm") val waterRequirementMm: String?,
    @SerializedName("ideal_soil") val idealSoil: String?,
    @SerializedName("common_diseases") val commonDiseases: List<String>,
    @SerializedName("cultivation_summary") val cultivationSummary: String?
)

data class UserAlertDto(
    @SerializedName("id") val id: Long,
    @SerializedName("alert_type") val alertType: String,
    @SerializedName("severity") val severity: String,
    @SerializedName("title") val title: String,
    @SerializedName("message") val message: String,
    @SerializedName("language_code") val languageCode: String,
    @SerializedName("is_read") val isRead: Boolean,
    @SerializedName("created_at") val createdAt: String
)

data class HourlyForecastItemDto(
    @SerializedName("time") val time: String,
    @SerializedName("temperature_c") val temperatureC: Float,
    @SerializedName("precipitation_probability_pct") val precipitationProbabilityPct: Float? = null,
    @SerializedName("precipitation_mm") val precipitationMm: Float = 0f,
    @SerializedName("condition") val condition: String
)

data class ForecastDayDto(
    @SerializedName("date") val date: String,
    @SerializedName("temp_max_c") val tempMaxC: Float,
    @SerializedName("temp_min_c") val tempMinC: Float,
    @SerializedName("rain_mm") val rainMm: Float,
    @SerializedName("precipitation_probability_max_pct") val precipitationProbabilityMaxPct: Float? = null,
    @SerializedName("condition") val condition: String
)

data class FarmingAlertDto(
    @SerializedName("type") val type: String,
    @SerializedName("severity") val severity: String,
    @SerializedName("title") val title: String,
    @SerializedName("message") val message: String
)

data class GeocodedLocationItemDto(
    @SerializedName("name") val name: String,
    @SerializedName("admin1") val admin1: String? = null,
    @SerializedName("admin2") val admin2: String? = null,
    @SerializedName("country") val country: String? = null,
    @SerializedName("latitude") val latitude: Double,
    @SerializedName("longitude") val longitude: Double
) {
    fun displayLabel(): String = listOfNotNull(name, admin2, admin1).distinct().joinToString(", ")
}

data class WeatherResponseDto(
    @SerializedName("location_name") val locationName: String,
    @SerializedName("latitude") val latitude: Double,
    @SerializedName("longitude") val longitude: Double,
    @SerializedName("temperature_c") val temperatureC: Float,
    @SerializedName("apparent_temperature_c") val apparentTemperatureC: Float? = null,
    @SerializedName("humidity_pct") val humidityPct: Float,
    @SerializedName("wind_speed_kmh") val windSpeedKmh: Float,
    @SerializedName("wind_direction_deg") val windDirectionDeg: Float? = null,
    @SerializedName("wind_direction_cardinal") val windDirectionCardinal: String? = null,
    @SerializedName("rainfall_mm") val rainfallMm: Float,
    @SerializedName("precipitation_probability_pct") val precipitationProbabilityPct: Float? = null,
    @SerializedName("condition") val condition: String,
    @SerializedName("hourly_forecast") val hourlyForecast: List<HourlyForecastItemDto> = emptyList(),
    @SerializedName("forecast") val forecast: List<ForecastDayDto>,
    @SerializedName("farming_alerts") val farmingAlerts: List<FarmingAlertDto>,
    @SerializedName("data_source") val dataSource: String,
    @SerializedName("is_live") val isLive: Boolean,
    @SerializedName("is_cached") val isCached: Boolean,
    @SerializedName("last_updated") val lastUpdated: String
)

data class MandiPriceItemDto(
    @SerializedName("commodity") val commodity: String,
    @SerializedName("variety") val variety: String?,
    @SerializedName("grade") val grade: String? = null,
    @SerializedName("market_name") val marketName: String,
    @SerializedName("district") val district: String,
    @SerializedName("state") val state: String,
    @SerializedName("min_price_inr") val minPriceInr: Double,
    @SerializedName("max_price_inr") val maxPriceInr: Double,
    @SerializedName("modal_price_inr") val modalPriceInr: Double,
    @SerializedName("price_per_kg_inr") val pricePerKgInr: Double? = null,
    @SerializedName("unit") val unit: String,
    @SerializedName("price_date") val priceDate: String,
    @SerializedName("data_source") val dataSource: String,
    @SerializedName("source_status") val sourceStatus: String = "DEMO",
    @SerializedName("is_live") val isLive: Boolean,
    @SerializedName("is_demo") val isDemo: Boolean
)

data class MandiPriceResponseDto(
    @SerializedName("items") val items: List<MandiPriceItemDto>,
    @SerializedName("is_live") val isLive: Boolean,
    @SerializedName("is_demo") val isDemo: Boolean,
    @SerializedName("status") val status: String = "DEMO",
    @SerializedName("data_source") val dataSource: String,
    @SerializedName("notice") val notice: String,
    @SerializedName("last_updated") val lastUpdated: String,
    @SerializedName("total") val total: Int = 0,
    @SerializedName("page") val page: Int = 1,
    @SerializedName("page_size") val pageSize: Int = 25
)

data class MandiCompareResponseDto(
    @SerializedName("commodity") val commodity: String,
    @SerializedName("state") val state: String? = null,
    @SerializedName("status") val status: String,
    @SerializedName("data_source") val dataSource: String,
    @SerializedName("notice") val notice: String,
    @SerializedName("highest_modal_market") val highestModalMarket: String? = null,
    @SerializedName("highest_modal_price_inr") val highestModalPriceInr: Double? = null,
    @SerializedName("lowest_modal_price_inr") val lowestModalPriceInr: Double? = null,
    @SerializedName("price_spread_inr") val priceSpreadInr: Double = 0.0,
    @SerializedName("markets") val markets: List<MandiPriceItemDto> = emptyList(),
    @SerializedName("last_updated") val lastUpdated: String
)

data class IrrigationAdviceRequestDto(
    @SerializedName("crop") val crop: String,
    @SerializedName("soil_type") val soilType: String,
    @SerializedName("irrigation_method") val irrigationMethod: String,
    @SerializedName("growth_stage") val growthStage: String,
    @SerializedName("location_name") val locationName: String?,
    @SerializedName("latitude") val latitude: Double?,
    @SerializedName("longitude") val longitude: Double?,
    @SerializedName("language_code") val languageCode: String
)

data class IrrigationAdviceResponseDto(
    @SerializedName("recommendation") val recommendation: String,
    @SerializedName("action_status") val actionStatus: String,
    @SerializedName("next_window") val nextWindow: String,
    @SerializedName("estimated_water_note") val estimatedWaterNote: String,
    @SerializedName("reasons") val reasons: List<String>,
    @SerializedName("water_saving_tips") val waterSavingTips: List<String>,
    @SerializedName("sufficient_info") val sufficientInfo: Boolean = true,
    @SerializedName("missing_fields") val missingFields: List<String> = emptyList()
)

data class KnowledgeArticleDto(
    @SerializedName("id") val id: String,
    @SerializedName("category") val category: String,
    @SerializedName("category_label") val categoryLabel: String,
    @SerializedName("title") val title: String,
    @SerializedName("summary") val summary: String,
    @SerializedName("key_steps") val keySteps: List<String>,
    @SerializedName("crops_applicable") val cropsApplicable: List<String>,
    @SerializedName("language_code") val languageCode: String = "en",
    @SerializedName("source") val source: String = "ICAR / KVK Agricultural Extension Advisory",
    @SerializedName("updated_at") val updatedAt: String = "2026-11-01"
)

data class GovernmentSchemeDto(
    @SerializedName("id") val id: String,
    @SerializedName("name") val name: String,
    @SerializedName("short_name") val shortName: String,
    @SerializedName("ministry_or_state") val ministryOrState: String,
    @SerializedName("category") val category: String,
    @SerializedName("summary") val summary: String,
    @SerializedName("eligibility") val eligibility: List<String>,
    @SerializedName("benefits") val benefits: List<String>,
    @SerializedName("required_documents") val requiredDocuments: List<String>,
    @SerializedName("application_steps") val applicationSteps: List<String>,
    @SerializedName("official_url") val officialUrl: String,
    @SerializedName("last_verified") val lastVerified: String
)

data class HealthResponseDto(
    @SerializedName("status") val status: String,
    @SerializedName("service") val service: String,
    @SerializedName("version") val version: String = "1.0.0",
    @SerializedName("database_backend") val databaseBackend: String
)

data class ReadinessChecksDto(
    @SerializedName("database") val database: String,
    @SerializedName("storage") val storage: String,
    @SerializedName("ai_provider") val aiProvider: String,
    @SerializedName("weather_provider") val weatherProvider: String,
    @SerializedName("market_provider") val marketProvider: String,
    @SerializedName("email_provider") val emailProvider: String
)

data class ReadinessResponseDto(
    @SerializedName("status") val status: String,
    @SerializedName("version") val version: String,
    @SerializedName("database_backend") val databaseBackend: String,
    @SerializedName("checks") val checks: ReadinessChecksDto,
    @SerializedName("checked_at") val checkedAt: String
)

data class EmailVerificationRequestDto(
    @SerializedName("email") val email: String? = null
)

data class EmailVerificationVerifyDto(
    @SerializedName("email") val email: String? = null,
    @SerializedName("otp_code") val otpCode: String
)

data class LoginOtpRequestDto(
    @SerializedName("email") val email: String
)

data class LoginOtpVerifyDto(
    @SerializedName("email") val email: String,
    @SerializedName("otp_code") val otpCode: String
)

data class PasswordResetRequestDto(
    @SerializedName("email") val email: String
)

data class PasswordResetConfirmDto(
    @SerializedName("email") val email: String,
    @SerializedName("reset_token") val resetToken: String,
    @SerializedName("new_pin") val newPin: String
)

data class EmailActionResponseDto(
    @SerializedName("status") val status: String,
    @SerializedName("message") val message: String,
    @SerializedName("delivery_status") val deliveryStatus: String? = null,
    @SerializedName("cooldown_seconds") val cooldownSeconds: Int? = null,
    @SerializedName("expiry_minutes") val expiryMinutes: Int? = null,
    @SerializedName("email_verified") val emailVerified: Boolean? = null
)

data class EmailStatusResponseDto(
    @SerializedName("email") val email: String? = null,
    @SerializedName("email_verified") val emailVerified: Boolean = false,
    @SerializedName("provider_configured") val providerConfigured: Boolean = false
)

data class NotificationPreferencesDto(
    @SerializedName("advisories_enabled") val advisoriesEnabled: Boolean,
    @SerializedName("announcements_enabled") val announcementsEnabled: Boolean,
    @SerializedName("feature_updates_enabled") val featureUpdatesEnabled: Boolean,
    @SerializedName("account_updates_enabled") val accountUpdatesEnabled: Boolean,
    @SerializedName("security_alerts_enabled") val securityAlertsEnabled: Boolean = true
)

data class NotificationPreferencesUpdateDto(
    @SerializedName("advisories_enabled") val advisoriesEnabled: Boolean? = null,
    @SerializedName("announcements_enabled") val announcementsEnabled: Boolean? = null,
    @SerializedName("feature_updates_enabled") val featureUpdatesEnabled: Boolean? = null,
    @SerializedName("account_updates_enabled") val accountUpdatesEnabled: Boolean? = null
)
