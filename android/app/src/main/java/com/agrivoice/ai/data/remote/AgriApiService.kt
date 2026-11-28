package com.agrivoice.ai.data.remote

import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query

interface AgriApiService {

    @GET("health")
    suspend fun healthCheck(): HealthResponseDto

    @GET("health/ready")
    suspend fun readinessCheck(): Response<ReadinessResponseDto>

    @POST("api/v1/auth/register")
    suspend fun register(@Body request: RegisterRequestDto): AuthResponseDto

    @POST("api/v1/auth/login")
    suspend fun login(@Body request: LoginRequestDto): AuthResponseDto

    @POST("api/v1/auth/refresh")
    suspend fun refreshToken(): AuthResponseDto

    @GET("api/v1/profile/languages")
    suspend fun getSupportedLanguages(): List<LanguageInfoDto>

    @GET("api/v1/profile/me")
    suspend fun getMyProfile(): UserProfileDto

    @PUT("api/v1/profile/me")
    suspend fun updateMyProfile(@Body request: ProfileUpdateRequestDto): UserProfileDto

    @DELETE("api/v1/profile/me")
    suspend fun deleteMyAccount(): Map<String, String>

    @GET("api/v1/crops")
    suspend fun getCrops(): List<CropInfoDto>

    @GET("api/v1/alerts")
    suspend fun getAlerts(@Query("unread_only") unreadOnly: Boolean = false): List<UserAlertDto>

    @POST("api/v1/alerts/sync-weather")
    suspend fun syncWeatherAlerts(
        @Query("lat") lat: Double,
        @Query("lon") lon: Double,
        @Query("location_name") locationName: String
    ): List<UserAlertDto>

    @PATCH("api/v1/alerts/{alert_id}/read")
    suspend fun markAlertRead(@Path("alert_id") alertId: Long): UserAlertDto

    @Multipart
    @POST("api/v1/voice/transcribe")
    suspend fun transcribeVoiceAudio(
        @Part audio: MultipartBody.Part,
        @Part("language_code") languageCode: RequestBody
    ): SpeechTranscribeResponseDto

    @POST("api/v1/assistant/ask")
    suspend fun askAssistant(@Body request: AssistantAskRequestDto): AssistantAskResponseDto

    @GET("api/v1/assistant/history")
    suspend fun getConversationHistory(@Query("limit") limit: Int = 100): List<ConversationItemDto>

    @DELETE("api/v1/assistant/history")
    suspend fun clearConversationHistory(): ClearHistoryResponseDto

    @Multipart
    @POST("api/v1/crop-doctor/analyze")
    suspend fun analyzeCropPhoto(
        @Part image: MultipartBody.Part,
        @Part("crop_type") cropType: RequestBody?,
        @Part("crop_age_days") cropAgeDays: RequestBody?,
        @Part("symptoms") symptoms: RequestBody?,
        @Part("affected_area") affectedArea: RequestBody?,
        @Part("language_code") languageCode: RequestBody
    ): CropDoctorResponseDto

    @GET("api/v1/crop-doctor/history")
    suspend fun getCropDoctorHistory(@Query("limit") limit: Int = 20): List<CropDoctorResponseDto>

    @DELETE("api/v1/crop-doctor/history/{analysis_id}")
    suspend fun deleteCropDoctorRecord(@Path("analysis_id") analysisId: Long): Map<String, Any>

    @GET("api/v1/weather/geocode")
    suspend fun geocodeLocation(@Query("query") query: String): List<GeocodedLocationItemDto>

    @GET("api/v1/weather")
    suspend fun getWeather(
        @Query("lat") lat: Double,
        @Query("lon") lon: Double,
        @Query("location_name") locationName: String? = null
    ): WeatherResponseDto

    @GET("api/v1/mandi/prices")
    suspend fun getMandiPrices(
        @Query("commodity") commodity: String? = null,
        @Query("state") state: String? = null,
        @Query("market") market: String? = null,
        @Query("refresh") refresh: Boolean = false
    ): MandiPriceResponseDto

    @GET("api/v1/mandi/compare")
    suspend fun compareMandiPrices(
        @Query("commodity") commodity: String,
        @Query("state") state: String? = null,
        @Query("limit") limit: Int = 10
    ): MandiCompareResponseDto

    @POST("api/v1/irrigation/advise")
    suspend fun adviseIrrigation(@Body request: IrrigationAdviceRequestDto): IrrigationAdviceResponseDto

    @GET("api/v1/knowledge")
    suspend fun getKnowledge(
        @Query("category") category: String? = null,
        @Query("query") query: String? = null,
        @Query("lang") lang: String = "en"
    ): List<KnowledgeArticleDto>

    @GET("api/v1/schemes")
    suspend fun getSchemes(
        @Query("category") category: String? = null,
        @Query("query") query: String? = null
    ): List<GovernmentSchemeDto>

    @GET("api/v1/email/status")
    suspend fun getEmailStatus(): EmailStatusResponseDto

    @POST("api/v1/email/verification/request")
    suspend fun requestEmailVerification(@Body request: EmailVerificationRequestDto): EmailActionResponseDto

    @POST("api/v1/email/verification/resend")
    suspend fun resendEmailVerification(@Body request: EmailVerificationRequestDto): EmailActionResponseDto

    @POST("api/v1/email/verification/verify")
    suspend fun verifyEmailOtp(@Body request: EmailVerificationVerifyDto): EmailActionResponseDto

    @POST("api/v1/email/login-otp/request")
    suspend fun requestLoginOtp(@Body request: LoginOtpRequestDto): EmailActionResponseDto

    @POST("api/v1/email/login-otp/verify")
    suspend fun verifyLoginOtp(@Body request: LoginOtpVerifyDto): AuthResponseDto

    @POST("api/v1/email/password-reset/request")
    suspend fun requestPasswordReset(@Body request: PasswordResetRequestDto): EmailActionResponseDto

    @POST("api/v1/email/password-reset/confirm")
    suspend fun confirmPasswordReset(@Body request: PasswordResetConfirmDto): EmailActionResponseDto

    @GET("api/v1/email/notifications/preferences")
    suspend fun getNotificationPreferences(): NotificationPreferencesDto

    @PUT("api/v1/email/notifications/preferences")
    suspend fun updateNotificationPreferences(@Body request: NotificationPreferencesUpdateDto): NotificationPreferencesDto
}
