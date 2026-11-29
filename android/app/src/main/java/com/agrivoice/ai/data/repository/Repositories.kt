package com.agrivoice.ai.data.repository

import android.content.Context
import android.util.Log
import com.agrivoice.ai.BuildConfig
import com.agrivoice.ai.data.local.AgriDatabase
import com.agrivoice.ai.data.local.AlertCacheEntity
import com.agrivoice.ai.data.local.ConversationEntity
import com.agrivoice.ai.data.local.CropAnalysisCacheEntity
import com.agrivoice.ai.data.local.CropCacheEntity
import com.agrivoice.ai.data.local.KnowledgeCacheEntity
import com.agrivoice.ai.data.local.MandiCacheEntity
import com.agrivoice.ai.data.local.PendingSyncEntity
import com.agrivoice.ai.data.local.SchemeCacheEntity
import com.agrivoice.ai.data.local.UserPreferencesStore
import com.agrivoice.ai.data.local.WeatherCacheEntity
import com.agrivoice.ai.ml.OfflineAgronomyEngine
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import com.agrivoice.ai.data.remote.ApiClientProvider
import com.agrivoice.ai.data.remote.AssistantAskRequestDto
import com.agrivoice.ai.data.remote.AssistantAskResponseDto
import com.agrivoice.ai.data.remote.ConnectivityObserver
import com.agrivoice.ai.data.remote.CropDoctorResponseDto
import com.agrivoice.ai.data.remote.CropInfoDto
import com.agrivoice.ai.data.remote.GeocodedLocationItemDto
import com.agrivoice.ai.data.remote.GovernmentSchemeDto
import com.agrivoice.ai.data.remote.IrrigationAdviceRequestDto
import com.agrivoice.ai.data.remote.IrrigationAdviceResponseDto
import com.agrivoice.ai.data.remote.KnowledgeArticleDto
import com.agrivoice.ai.data.remote.LanguageInfoDto
import com.agrivoice.ai.data.remote.LoginRequestDto
import com.agrivoice.ai.data.remote.MandiCompareResponseDto
import com.agrivoice.ai.data.remote.MandiPriceResponseDto
import com.agrivoice.ai.data.remote.NetworkErrorClassifier
import com.agrivoice.ai.data.remote.ProfileUpdateRequestDto
import com.agrivoice.ai.data.remote.RegisterRequestDto
import com.agrivoice.ai.data.remote.SpeechTranscribeResponseDto
import com.agrivoice.ai.data.remote.UserAlertDto
import com.agrivoice.ai.data.remote.UserProfileDto
import com.agrivoice.ai.data.remote.WeatherResponseDto
import com.agrivoice.ai.data.remote.withExponentialBackoff
import com.agrivoice.ai.data.sync.SyncWorker
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import kotlinx.coroutines.flow.Flow
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException
import java.io.File
import java.util.UUID

sealed class DataOutcome<out T> {
    data class Success<T>(
        val data: T,
        val fromCache: Boolean = false,
        val cachedAtEpochMs: Long? = null,
        val cacheNotice: String? = null
    ) : DataOutcome<T>()

    data class Failure(val message: String) : DataOutcome<Nothing>()
}

private suspend fun classifyThrowable(
    throwable: Throwable?,
    connectivityObserver: ConnectivityObserver?,
    prefsStore: UserPreferencesStore?
): String {
    val isOnline = connectivityObserver?.isOnline?.value ?: true
    val url = prefsStore?.getSnapshot()?.backendBaseUrl ?: BuildConfig.DEFAULT_BASE_URL
    return NetworkErrorClassifier.classify(throwable, isOnline, url).userMessage
}

interface AuthGateway {
    val lastAuthFailure: String?
    suspend fun ensureAuthenticated(): Boolean
    suspend fun checkHealthAndRefresh(): Boolean
    suspend fun registerOrLogin(phone: String, pin: String, fullName: String, languageCode: String): DataOutcome<Unit>
    suspend fun fetchRemoteProfile(): DataOutcome<UserProfileDto>
    suspend fun fetchLanguages(): DataOutcome<List<LanguageInfoDto>>
    suspend fun syncProfile(update: ProfileUpdateRequestDto): DataOutcome<Unit>
    suspend fun logout()
    suspend fun deleteAccount(): DataOutcome<Unit>
}

class AuthRepository(
    private val apiProvider: ApiClientProvider,
    private val prefsStore: UserPreferencesStore,
    private val db: AgriDatabase,
    private val gson: Gson = Gson(),
    private val connectivityObserver: ConnectivityObserver? = null
) : AuthGateway {

    @Volatile
    override var lastAuthFailure: String? = null
        private set

    private fun isLocalOrLanUrl(url: String): Boolean {
        val low = url.lowercase()
        return low.contains("10.0.2.2") || low.contains("127.0.0.1") ||
            low.contains("localhost") || low.contains("192.168.") || low.contains("10.")
    }

    override suspend fun ensureAuthenticated(): Boolean {
        val snap = prefsStore.getSnapshot()
        if (snap.authToken.isNotBlank()) {
            lastAuthFailure = null
            return true
        }

        val url = snap.backendBaseUrl.ifBlank { BuildConfig.DEFAULT_BASE_URL }
        if (!BuildConfig.DEBUG && ApiClientProvider.isPlaceholderBackendUrl(url)) {
            lastAuthFailure = "Backend URL is still set to placeholder ($url). Update your server URL in Profile Settings."
            return false
        }
        val hasTransport = connectivityObserver?.hasNetworkTransport?.value ?: true
        val isOnline = connectivityObserver?.isOnline?.value ?: true
        if (!hasTransport && !isLocalOrLanUrl(url)) {
            lastAuthFailure = NetworkErrorClassifier.classify(null, false, url).userMessage
            return false
        }
        if (!isOnline && !isLocalOrLanUrl(url)) {
            lastAuthFailure = NetworkErrorClassifier.classify(null, false, url).userMessage
            return false
        }

        val phone = prefsStore.ensureGuestPhoneNumber()
        val pin = "1234"
        return when (val res = registerOrLogin(phone, pin, snap.fullName.ifBlank { "Farmer" }, snap.preferredLanguage)) {
            is DataOutcome.Success -> {
                lastAuthFailure = null
                true
            }
            is DataOutcome.Failure -> {
                lastAuthFailure = res.message
                false
            }
        }
    }

    override suspend fun checkHealthAndRefresh(): Boolean {
        return try {
            val api = apiProvider.service()
            api.healthCheck()
            val snap = prefsStore.getSnapshot()
            if (snap.authToken.isNotBlank()) {
                try {
                    val refreshed = api.refreshToken()
                    prefsStore.saveAuthSession(
                        token = refreshed.accessToken,
                        userId = refreshed.userId,
                        fullName = refreshed.fullName,
                        phone = snap.phoneNumber,
                        language = refreshed.preferredLanguage,
                        email = refreshed.email.orEmpty(),
                        emailVerified = refreshed.emailVerified
                    )
                } catch (httpEx: HttpException) {
                    if (httpEx.code() == 401) {
                        prefsStore.clearAuth()
                        ensureAuthenticated()
                    }
                }
            }
            true
        } catch (e: Exception) {
            Log.w("AuthRepository", "Startup health/token refresh failed", e)
            false
        }
    }

    override suspend fun registerOrLogin(
        phone: String,
        pin: String,
        fullName: String,
        languageCode: String
    ): DataOutcome<Unit> {
        return try {
            val api = apiProvider.service()
            val response = try {
                api.register(
                    RegisterRequestDto(
                        phoneNumber = phone,
                        pin = pin,
                        fullName = fullName,
                        preferredLanguage = languageCode
                    )
                )
            } catch (httpEx: HttpException) {
                if (httpEx.code() == 409) {
                    api.login(LoginRequestDto(phoneNumber = phone, pin = pin))
                } else {
                    throw httpEx
                }
            }
            prefsStore.saveAuthSession(
                token = response.accessToken,
                userId = response.userId,
                fullName = response.fullName,
                phone = phone,
                language = response.preferredLanguage,
                email = response.email.orEmpty(),
                emailVerified = response.emailVerified
            )
            DataOutcome.Success(Unit)
        } catch (e: HttpException) {
            val msg = if (e.code() == 401) "Invalid phone number or PIN." else classifyThrowable(e, connectivityObserver, prefsStore)
            DataOutcome.Failure(msg)
        } catch (e: Exception) {
            DataOutcome.Failure(classifyThrowable(e, connectivityObserver, prefsStore))
        }
    }

    override suspend fun fetchRemoteProfile(): DataOutcome<UserProfileDto> {
        return try {
            if (!ensureAuthenticated()) return DataOutcome.Failure("Offline")
            val profile = apiProvider.service().getMyProfile()
            prefsStore.setFarmProfile(
                fullName = profile.fullName,
                district = profile.district.orEmpty(),
                state = profile.state.orEmpty(),
                primaryCrop = profile.primaryCrops.firstOrNull() ?: "Cotton",
                soilType = profile.soilType ?: "Black cotton soil",
                irrigationMethod = profile.irrigationMethod ?: "Drip"
            )
            prefsStore.setPreferredLanguage(profile.preferredLanguage)
            prefsStore.saveEmailStatus(profile.email.orEmpty(), profile.emailVerified)
            if (profile.latitude != null && profile.longitude != null) {
                prefsStore.setLocation(profile.district ?: "My Farm", profile.latitude, profile.longitude)
            }
            DataOutcome.Success(profile)
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Failed to load profile.")
        }
    }

    override suspend fun fetchLanguages(): DataOutcome<List<LanguageInfoDto>> {
        return try {
            val langs = apiProvider.service().getSupportedLanguages()
            DataOutcome.Success(langs)
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to load languages from server.")
        }
    }

    override suspend fun syncProfile(update: ProfileUpdateRequestDto): DataOutcome<Unit> {
        return try {
            if (!ensureAuthenticated()) {
                queueProfileUpdate(update)
                return DataOutcome.Failure("Offline mode: changes saved locally and queued for sync.")
            }
            apiProvider.service().updateMyProfile(update)
            DataOutcome.Success(Unit)
        } catch (e: Exception) {
            queueProfileUpdate(update)
            DataOutcome.Failure("Saved locally and queued for sync (${e.message ?: "offline"}).")
        }
    }

    private suspend fun queueProfileUpdate(update: ProfileUpdateRequestDto) {
        db.pendingSyncDao().insert(
            PendingSyncEntity(
                actionType = "profile_update",
                payloadJson = gson.toJson(update)
            )
        )
    }

    override suspend fun logout() {
        prefsStore.clearAuth()
    }

    override suspend fun deleteAccount(): DataOutcome<Unit> {
        return try {
            if (ensureAuthenticated()) {
                apiProvider.service().deleteMyAccount()
            }
            db.conversationDao().clearAll()
            db.alertCacheDao().clearAll()
            db.pendingSyncDao().clearAll()
            prefsStore.resetAllForAccountDeletion()
            DataOutcome.Success(Unit)
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Could not delete remote account while offline.")
        }
    }
}

interface VoiceAssistantGateway {
    fun observeMessages(): Flow<List<ConversationEntity>>
    suspend fun syncFromServer(): DataOutcome<Unit>
    suspend fun ask(
        question: String,
        languageCode: String,
        inputMode: String,
        cropContext: Map<String, Any>? = null
    ): DataOutcome<AssistantAskResponseDto>
    suspend fun transcribeAudioClip(audioFile: File, languageCode: String): DataOutcome<SpeechTranscribeResponseDto>
    suspend fun clearHistory(): DataOutcome<Unit>
}

class VoiceAssistantRepository(
    private val apiProvider: ApiClientProvider,
    private val db: AgriDatabase,
    private val authGateway: AuthGateway,
    private val gson: Gson = Gson(),
    private val connectivityObserver: ConnectivityObserver? = null,
    private val prefsStore: UserPreferencesStore? = null
) : VoiceAssistantGateway {

    private var activeSessionId: String = UUID.randomUUID().toString()

    private fun isSimpleGreeting(text: String): Boolean {
        val clean = text.trim().lowercase().trim('!', '.', '?', ',')
        return clean in setOf(
            "hi", "hii", "hello", "helo", "hey", "namaste", "namaskaram",
            "good morning", "good evening", "నమస్కారం", "హలో", "హాయ్", "नमस्ते", "नमस्कार", "हेलो"
        )
    }

    private fun localGreetingFallback(languageCode: String): AssistantAskResponseDto {
        val (text, followUps, bcp) = when (languageCode.lowercase()) {
            "te" -> Triple(
                "నమస్కారం! నేను అగ్రివాయిస్ AI. పంట ఆరోగ్యం, వాతావరణం, నీటిపారుదల, మండి ధరలు లేదా ప్రభుత్వ పథకాల గురించి అడగండి.",
                listOf("ఈరోజు వాతావరణం ఎలా ఉంది?", "వరి పంటకు ఎంత నీరు అవసరం?"),
                "te-IN"
            )
            "hi" -> Triple(
                "नमस्कार! मैं एग्रीवॉइस AI हूँ। आप मुझसे फसल रोग, मौसम, सिंचाई, मंडी भाव या सरकारी योजनाओं के बारे में पूछ सकते हैं।",
                listOf("आज का मौसम कैसा है?", "धान की फसल को कितना पानी चाहिए?"),
                "hi-IN"
            )
            else -> Triple(
                "Namaskaram! I am AgriVoice AI, your farming companion. Ask me about crop diseases, weather, irrigation, mandi prices, or government schemes.",
                listOf("What is the weather today?", "How much water does paddy need?"),
                "en-IN"
            )
        }
        return AssistantAskResponseDto(
            sessionId = activeSessionId,
            languageCode = languageCode,
            bcp47Locale = bcp,
            answerText = text,
            intent = "general",
            followUpQuestions = followUps,
            confidenceNote = "Local greeting response (connect to AgriVoice server for full AI & live data).",
            providerUsed = "offline_local_greeting",
            isLiveAi = false,
            createdAt = ""
        )
    }

    override fun observeMessages(): Flow<List<ConversationEntity>> = db.conversationDao().observeAll()

    override suspend fun syncFromServer(): DataOutcome<Unit> {
        return try {
            if (!authGateway.ensureAuthenticated()) return DataOutcome.Failure("Offline")
            val hasPendingChat = db.pendingSyncDao().getAll().any { it.actionType == "assistant_question" }
            val remote = apiProvider.service().getConversationHistory(limit = 100)
            if (remote.isNotEmpty() && !hasPendingChat) {
                activeSessionId = remote.last().sessionId
                db.conversationDao().clearAll()
                db.conversationDao().insertAll(
                    remote.mapIndexed { idx, item ->
                        ConversationEntity(
                            id = item.id,
                            sessionId = item.sessionId,
                            role = item.role,
                            languageCode = item.languageCode,
                            messageText = item.messageText,
                            inputMode = item.inputMode,
                            intent = item.intent,
                            followUpQuestionsJson = gson.toJson(item.followUpQuestions),
                            confidenceNote = item.confidenceNote,
                            createdAtEpochMs = System.currentTimeMillis() + idx
                        )
                    }
                )
            }
            DataOutcome.Success(Unit)
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to sync history.")
        }
    }

    override suspend fun ask(
        question: String,
        languageCode: String,
        inputMode: String,
        cropContext: Map<String, Any>?
    ): DataOutcome<AssistantAskResponseDto> {
        val trimmed = question.trim()
        if (trimmed.isEmpty()) {
            return DataOutcome.Failure("Please speak or enter a question first.")
        }
        db.conversationDao().insert(
            ConversationEntity(
                sessionId = activeSessionId,
                role = "user",
                languageCode = languageCode,
                messageText = trimmed,
                inputMode = inputMode
            )
        )

        return try {
            if (!authGateway.ensureAuthenticated()) {
                val localResp = OfflineAgronomyEngine.answerOffline(trimmed, languageCode, activeSessionId, cropContext)
                    ?: if (isSimpleGreeting(trimmed)) localGreetingFallback(languageCode) else null
                if (localResp != null) {
                    db.conversationDao().insert(
                        ConversationEntity(
                            sessionId = localResp.sessionId,
                            role = "assistant",
                            languageCode = localResp.languageCode,
                            messageText = localResp.answerText,
                            inputMode = inputMode,
                            intent = localResp.intent,
                            followUpQuestionsJson = gson.toJson(localResp.followUpQuestions),
                            confidenceNote = localResp.confidenceNote
                        )
                    )
                    return DataOutcome.Success(localResp, fromCache = true, cacheNotice = localResp.confidenceNote)
                }
                queueQuestionForSync(trimmed, languageCode, inputMode)
                return DataOutcome.Failure(
                    authGateway.lastAuthFailure
                        ?: classifyThrowable(null, connectivityObserver, prefsStore)
                )
            }
            val resp = withExponentialBackoff("VoiceAssistant") {
                apiProvider.service().askAssistant(
                    AssistantAskRequestDto(
                        question = trimmed,
                        languageCode = languageCode,
                        sessionId = activeSessionId,
                        inputMode = inputMode,
                        cropContext = cropContext
                    )
                )
            }
            activeSessionId = resp.sessionId
            db.conversationDao().insert(
                ConversationEntity(
                    sessionId = resp.sessionId,
                    role = "assistant",
                    languageCode = resp.languageCode,
                    messageText = resp.answerText,
                    inputMode = inputMode,
                    intent = resp.intent,
                    followUpQuestionsJson = gson.toJson(resp.followUpQuestions),
                    confidenceNote = resp.confidenceNote
                )
            )
            DataOutcome.Success(resp)
        } catch (e: Exception) {
            val localResp = OfflineAgronomyEngine.answerOffline(trimmed, languageCode, activeSessionId, cropContext)
                ?: if (isSimpleGreeting(trimmed)) localGreetingFallback(languageCode) else null
            if (localResp != null) {
                db.conversationDao().insert(
                    ConversationEntity(
                        sessionId = localResp.sessionId,
                        role = "assistant",
                        languageCode = localResp.languageCode,
                        messageText = localResp.answerText,
                        inputMode = inputMode,
                        intent = localResp.intent,
                        followUpQuestionsJson = gson.toJson(localResp.followUpQuestions),
                        confidenceNote = localResp.confidenceNote
                    )
                )
                return DataOutcome.Success(localResp, fromCache = true, cacheNotice = localResp.confidenceNote)
            }
            queueQuestionForSync(trimmed, languageCode, inputMode)
            DataOutcome.Failure(classifyThrowable(e, connectivityObserver, prefsStore))
        }
    }

    private suspend fun queueQuestionForSync(question: String, languageCode: String, inputMode: String) {
        val req = AssistantAskRequestDto(
            question = question,
            languageCode = languageCode,
            sessionId = activeSessionId,
            inputMode = inputMode
        )
        db.pendingSyncDao().insert(
            PendingSyncEntity(
                actionType = "assistant_question",
                payloadJson = gson.toJson(req)
            )
        )
    }

    override suspend fun transcribeAudioClip(
        audioFile: File,
        languageCode: String
    ): DataOutcome<SpeechTranscribeResponseDto> {
        if (!audioFile.exists() || audioFile.length() == 0L) {
            return DataOutcome.Failure("Recorded audio clip is empty.")
        }
        return try {
            if (!authGateway.ensureAuthenticated()) {
                return DataOutcome.Failure("Server unavailable for cloud speech transcription.")
            }
            val audioPart = MultipartBody.Part.createFormData(
                "audio",
                audioFile.name,
                audioFile.asRequestBody("audio/mp4".toMediaType())
            )
            val langBody = languageCode.toRequestBody("text/plain".toMediaType())
            val res = apiProvider.service().transcribeVoiceAudio(audioPart, langBody)
            if (res.isAvailable && res.transcript.isNotBlank()) {
                DataOutcome.Success(res)
            } else {
                DataOutcome.Failure(res.message)
            }
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Cloud transcription failed.")
        }
    }

    override suspend fun clearHistory(): DataOutcome<Unit> {
        db.conversationDao().clearAll()
        activeSessionId = UUID.randomUUID().toString()
        return try {
            if (authGateway.ensureAuthenticated()) {
                apiProvider.service().clearConversationHistory()
            }
            DataOutcome.Success(Unit)
        } catch (e: Exception) {
            DataOutcome.Failure("Local history cleared; backend sync pending (${e.message}).")
        }
    }
}

interface CropDoctorGateway {
    suspend fun analyzeImage(
        imageFile: File,
        cropType: String?,
        cropAgeDays: Int?,
        symptoms: String?,
        affectedArea: String?,
        languageCode: String
    ): DataOutcome<CropDoctorResponseDto>

    suspend fun getHistory(): DataOutcome<List<CropDoctorResponseDto>>
    suspend fun deleteRecord(analysisId: Long): DataOutcome<Boolean> = DataOutcome.Success(true)
    suspend fun analyzeOffline(
        imageFile: File,
        cropType: String?,
        cropAgeDays: Int?,
        symptoms: String?,
        languageCode: String
    ): DataOutcome<CropDoctorResponseDto> = analyzeImage(imageFile, cropType, cropAgeDays, symptoms, null, languageCode)
}

class CropDoctorRepository(
    private val apiProvider: ApiClientProvider,
    private val authGateway: AuthGateway,
    private val connectivityObserver: ConnectivityObserver? = null,
    private val prefsStore: UserPreferencesStore? = null,
    private val offlineClassifier: com.agrivoice.ai.ml.OfflineCropDoctorGateway? = null,
    private val db: AgriDatabase? = null,
    private val gson: Gson = Gson()
) : CropDoctorGateway {

    private suspend fun cacheAnalysis(dto: CropDoctorResponseDto) {
        db?.cropAnalysisCacheDao()?.upsert(
            CropAnalysisCacheEntity(
                analysisId = dto.analysisId,
                cropType = dto.cropType,
                confidenceLevel = dto.confidenceLevel,
                confidenceScore = dto.confidenceScore,
                providerUsed = dto.providerUsed,
                payloadJson = gson.toJson(dto),
                savedAtEpochMs = System.currentTimeMillis()
            )
        )
    }

    override suspend fun analyzeImage(
        imageFile: File,
        cropType: String?,
        cropAgeDays: Int?,
        symptoms: String?,
        affectedArea: String?,
        languageCode: String
    ): DataOutcome<CropDoctorResponseDto> {
        if (!imageFile.exists() || imageFile.length() == 0L) {
            return DataOutcome.Failure("Selected crop image file is empty or missing.")
        }
        return try {
            if (!authGateway.ensureAuthenticated()) {
                throw IllegalStateException(
                    authGateway.lastAuthFailure
                        ?: classifyThrowable(null, connectivityObserver, prefsStore)
                )
            }
            val reqFile = imageFile.asRequestBody("image/jpeg".toMediaType())
            val imagePart = MultipartBody.Part.createFormData("image", imageFile.name, reqFile)
            val textMedia = "text/plain".toMediaType()
            val resp = apiProvider.service().analyzeCropPhoto(
                image = imagePart,
                cropType = cropType?.takeIf { it.isNotBlank() }?.toRequestBody(textMedia),
                cropAgeDays = cropAgeDays?.toString()?.toRequestBody(textMedia),
                symptoms = symptoms?.takeIf { it.isNotBlank() }?.toRequestBody(textMedia),
                affectedArea = affectedArea?.takeIf { it.isNotBlank() }?.toRequestBody(textMedia),
                languageCode = languageCode.toRequestBody(textMedia)
            )
            cacheAnalysis(resp)
            DataOutcome.Success(resp)
        } catch (e: Exception) {
            val offline = offlineClassifier
            if (offline != null) {
                val res = withContext(Dispatchers.IO) {
                    offline.classifyOffline(
                        imageFile = imageFile,
                        cropType = cropType,
                        cropAgeDays = cropAgeDays,
                        symptoms = symptoms,
                        languageCode = languageCode
                    )
                }
                cacheAnalysis(res)
                return DataOutcome.Success(
                    res,
                    fromCache = true,
                    cacheNotice = "Server unreachable — analyzed offline using on-device MobileNetV3 ONNX model."
                )
            }
            DataOutcome.Failure(classifyThrowable(e, connectivityObserver, prefsStore))
        }
    }

    override suspend fun analyzeOffline(
        imageFile: File,
        cropType: String?,
        cropAgeDays: Int?,
        symptoms: String?,
        languageCode: String
    ): DataOutcome<CropDoctorResponseDto> {
        if (!imageFile.exists() || imageFile.length() == 0L) {
            return DataOutcome.Failure("Selected crop image file is empty or missing.")
        }
        val offline = offlineClassifier
            ?: return DataOutcome.Failure("Offline on-device model unavailable.")
        val res = withContext(Dispatchers.IO) {
            offline.classifyOffline(imageFile, cropType, cropAgeDays, symptoms, languageCode)
        }
        cacheAnalysis(res)
        return DataOutcome.Success(
            res,
            fromCache = true
        )
    }

    override suspend fun getHistory(): DataOutcome<List<CropDoctorResponseDto>> {
        return try {
            if (!authGateway.ensureAuthenticated()) {
                throw IllegalStateException("Offline")
            }
            val remote = apiProvider.service().getCropDoctorHistory()
            db?.cropAnalysisCacheDao()?.upsertAll(
                remote.map {
                    CropAnalysisCacheEntity(
                        analysisId = it.analysisId,
                        cropType = it.cropType,
                        confidenceLevel = it.confidenceLevel,
                        confidenceScore = it.confidenceScore,
                        providerUsed = it.providerUsed,
                        payloadJson = gson.toJson(it),
                        savedAtEpochMs = System.currentTimeMillis()
                    )
                }
            )
            val merged = db?.cropAnalysisCacheDao()?.getRecent(20)
                ?.map { gson.fromJson(it.payloadJson, CropDoctorResponseDto::class.java) }
                ?: remote
            DataOutcome.Success(merged)
        } catch (e: Exception) {
            val cached = db?.cropAnalysisCacheDao()?.getRecent(20).orEmpty()
            if (cached.isNotEmpty()) {
                DataOutcome.Success(
                    cached.map { gson.fromJson(it.payloadJson, CropDoctorResponseDto::class.java) },
                    fromCache = true,
                    cacheNotice = "Showing locally saved Crop Doctor checks."
                )
            } else {
                DataOutcome.Failure(classifyThrowable(e, connectivityObserver, prefsStore))
            }
        }
    }

    override suspend fun deleteRecord(analysisId: Long): DataOutcome<Boolean> {
        db?.cropAnalysisCacheDao()?.deleteById(analysisId)
        if (analysisId <= 0L) {
            return DataOutcome.Success(true)
        }
        return try {
            if (!authGateway.ensureAuthenticated()) {
                return DataOutcome.Success(true)
            }
            apiProvider.service().deleteCropDoctorRecord(analysisId)
            DataOutcome.Success(true)
        } catch (e: Exception) {
            DataOutcome.Failure(classifyThrowable(e, connectivityObserver, prefsStore))
        }
    }
}

interface WeatherGateway {
    suspend fun fetchWeather(lat: Double, lon: Double, locationName: String?): DataOutcome<WeatherResponseDto>
    suspend fun searchLocations(query: String): DataOutcome<List<GeocodedLocationItemDto>>
}

class WeatherRepository(
    private val apiProvider: ApiClientProvider,
    private val db: AgriDatabase,
    private val authGateway: AuthGateway,
    private val gson: Gson = Gson(),
    private val connectivityObserver: ConnectivityObserver? = null,
    private val prefsStore: UserPreferencesStore? = null
) : WeatherGateway {

    override suspend fun fetchWeather(
        lat: Double,
        lon: Double,
        locationName: String?
    ): DataOutcome<WeatherResponseDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) {
                throw IllegalStateException(authGateway.lastAuthFailure ?: "Authentication/server connection failed")
            }
            val resp = withExponentialBackoff("WeatherRepository") {
                apiProvider.service().getWeather(lat, lon, locationName)
            }
            val nowMs = System.currentTimeMillis()
            db.weatherCacheDao().upsert(
                WeatherCacheEntity(
                    id = 1,
                    locationName = resp.locationName,
                    latitude = resp.latitude,
                    longitude = resp.longitude,
                    payloadJson = gson.toJson(resp),
                    savedAtEpochMs = nowMs
                )
            )
            DataOutcome.Success(resp, fromCache = false, cachedAtEpochMs = nowMs)
        } catch (e: Exception) {
            Log.w("WeatherRepository", "Live weather fetch failed, checking Room cache", e)
            val reason = classifyThrowable(e, connectivityObserver, prefsStore)
            val cached = db.weatherCacheDao().getLatest()
            if (cached != null) {
                val dto = gson.fromJson(cached.payloadJson, WeatherResponseDto::class.java)
                DataOutcome.Success(dto, fromCache = true, cachedAtEpochMs = cached.savedAtEpochMs, cacheNotice = reason)
            } else {
                DataOutcome.Failure(reason)
            }
        }
    }

    override suspend fun searchLocations(query: String): DataOutcome<List<GeocodedLocationItemDto>> {
        val clean = query.trim()
        if (clean.length < 2) {
            return DataOutcome.Failure("Enter at least 2 characters to search.")
        }
        return try {
            if (!authGateway.ensureAuthenticated()) {
                return DataOutcome.Failure(authGateway.lastAuthFailure ?: classifyThrowable(null, connectivityObserver, prefsStore))
            }
            val results = withExponentialBackoff("WeatherGeocode") {
                apiProvider.service().geocodeLocation(clean)
            }
            DataOutcome.Success(results)
        } catch (e: Exception) {
            Log.w("WeatherRepository", "Location search failed for '$clean'", e)
            DataOutcome.Failure(classifyThrowable(e, connectivityObserver, prefsStore))
        }
    }
}

interface MandiGateway {
    suspend fun fetchPrices(commodity: String?, state: String?, market: String?): DataOutcome<MandiPriceResponseDto>
    suspend fun fetchPricesWithRefresh(
        commodity: String?,
        state: String?,
        market: String?,
        refresh: Boolean
    ): DataOutcome<MandiPriceResponseDto> = fetchPrices(commodity, state, market)

    suspend fun compareMarkets(commodity: String, state: String? = null): DataOutcome<MandiCompareResponseDto> =
        DataOutcome.Failure("Comparison unavailable")
}

class MandiRepository(
    private val apiProvider: ApiClientProvider,
    private val db: AgriDatabase,
    private val authGateway: AuthGateway,
    private val gson: Gson = Gson(),
    private val connectivityObserver: ConnectivityObserver? = null,
    private val prefsStore: UserPreferencesStore? = null
) : MandiGateway {

    override suspend fun fetchPrices(
        commodity: String?,
        state: String?,
        market: String?
    ): DataOutcome<MandiPriceResponseDto> = fetchPricesWithRefresh(commodity, state, market, refresh = false)

    override suspend fun fetchPricesWithRefresh(
        commodity: String?,
        state: String?,
        market: String?,
        refresh: Boolean
    ): DataOutcome<MandiPriceResponseDto> {
        val key = "${commodity.orEmpty()}|${state.orEmpty()}|${market.orEmpty()}"
        return try {
            if (!authGateway.ensureAuthenticated()) {
                throw IllegalStateException(authGateway.lastAuthFailure ?: "Server connection failed")
            }
            val resp = withExponentialBackoff {
                apiProvider.service().getMandiPrices(
                    commodity = commodity?.takeIf { it.isNotBlank() },
                    state = state?.takeIf { it.isNotBlank() },
                    market = market?.takeIf { it.isNotBlank() },
                    refresh = refresh
                )
            }
            val nowMs = System.currentTimeMillis()
            db.mandiCacheDao().upsert(
                MandiCacheEntity(filterKey = key, payloadJson = gson.toJson(resp), savedAtEpochMs = nowMs)
            )
            DataOutcome.Success(resp, fromCache = false, cachedAtEpochMs = nowMs)
        } catch (e: Exception) {
            val reason = classifyThrowable(e, connectivityObserver, prefsStore)
            val exact = db.mandiCacheDao().getByKey(key)
            if (exact != null) {
                val dto = gson.fromJson(exact.payloadJson, MandiPriceResponseDto::class.java)
                val marked = dto.copy(
                    status = if (dto.isDemo) "DEMO" else "CACHED",
                    isLive = false,
                    items = dto.items.map {
                        it.copy(
                            isLive = false,
                            sourceStatus = if (it.isDemo) "DEMO" else "CACHED"
                        )
                    }
                )
                return DataOutcome.Success(marked, fromCache = true, cachedAtEpochMs = exact.savedAtEpochMs, cacheNotice = reason)
            }
            val allCached = db.mandiCacheDao().getAll()
            val pooledItems = allCached
                .flatMap { entry ->
                    try {
                        gson.fromJson(entry.payloadJson, MandiPriceResponseDto::class.java).items
                    } catch (_: Exception) {
                        emptyList()
                    }
                }
                .distinctBy { "${it.commodity}|${it.variety.orEmpty()}|${it.marketName}|${it.priceDate}" }
                .filter { item ->
                    val cOk = commodity.isNullOrBlank() || item.commodity.contains(commodity, ignoreCase = true)
                    val sOk = state.isNullOrBlank() || item.state.contains(state, ignoreCase = true)
                    val mOk = market.isNullOrBlank() || item.marketName.contains(market, ignoreCase = true) ||
                        item.district.contains(market, ignoreCase = true)
                    cOk && sOk && mOk
                }
                .map {
                    it.copy(
                        isLive = false,
                        sourceStatus = if (it.isDemo) "DEMO" else "CACHED"
                    )
                }
            if (pooledItems.isNotEmpty()) {
                val latestSaved = allCached.maxOf { it.savedAtEpochMs }
                val hasNonDemo = pooledItems.any { !it.isDemo }
                val synthesized = MandiPriceResponseDto(
                    items = pooledItems,
                    isLive = false,
                    isDemo = !hasNonDemo,
                    status = if (hasNonDemo) "CACHED" else "DEMO",
                    dataSource = "Offline Room Cache (${pooledItems.first().dataSource})",
                    notice = "Showing ${pooledItems.size} cached record(s) from offline storage.",
                    lastUpdated = pooledItems.first().priceDate,
                    total = pooledItems.size
                )
                DataOutcome.Success(synthesized, fromCache = true, cachedAtEpochMs = latestSaved, cacheNotice = reason)
            } else {
                DataOutcome.Failure(reason)
            }
        }
    }

    override suspend fun compareMarkets(
        commodity: String,
        state: String?
    ): DataOutcome<MandiCompareResponseDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) {
                throw IllegalStateException(authGateway.lastAuthFailure ?: "Offline")
            }
            val res = withExponentialBackoff {
                apiProvider.service().compareMandiPrices(commodity = commodity, state = state?.takeIf { it.isNotBlank() })
            }
            DataOutcome.Success(res)
        } catch (e: Exception) {
            val allCached = db.mandiCacheDao().getAll()
            val matching = allCached
                .flatMap { entry ->
                    try {
                        gson.fromJson(entry.payloadJson, MandiPriceResponseDto::class.java).items
                    } catch (_: Exception) {
                        emptyList()
                    }
                }
                .distinctBy { "${it.commodity}|${it.variety.orEmpty()}|${it.marketName}|${it.priceDate}" }
                .filter { item ->
                    item.commodity.contains(commodity, ignoreCase = true) &&
                        (state.isNullOrBlank() || item.state.contains(state, ignoreCase = true))
                }
                .sortedByDescending { it.modalPriceInr }
            if (matching.isNotEmpty()) {
                val high = matching.first()
                val low = matching.last()
                DataOutcome.Success(
                    MandiCompareResponseDto(
                        commodity = commodity,
                        state = state,
                        status = "CACHED",
                        dataSource = "Offline Cached Mandi Records",
                        notice = "Offline comparison using ${matching.size} previously cached record(s).",
                        highestModalMarket = high.marketName,
                        highestModalPriceInr = high.modalPriceInr,
                        lowestModalPriceInr = low.modalPriceInr,
                        priceSpreadInr = (high.modalPriceInr - low.modalPriceInr).coerceAtLeast(0.0),
                        markets = matching.take(10),
                        lastUpdated = high.priceDate
                    ),
                    fromCache = true
                )
            } else {
                DataOutcome.Failure(classifyThrowable(e, connectivityObserver, prefsStore))
            }
        }
    }
}

class CropRepository(
    private val apiProvider: ApiClientProvider,
    private val db: AgriDatabase,
    private val authGateway: AuthGateway,
    private val gson: Gson = Gson()
) {
    suspend fun getCrops(): DataOutcome<List<CropInfoDto>> {
        return try {
            if (!authGateway.ensureAuthenticated()) throw IllegalStateException("Offline")
            val crops = withExponentialBackoff { apiProvider.service().getCrops() }
            db.cropCacheDao().upsertAll(
                crops.map {
                    CropCacheEntity(
                        cropKey = it.cropKey,
                        nameEn = it.nameEn,
                        nameTe = it.nameTe,
                        nameHi = it.nameHi,
                        season = it.season,
                        payloadJson = gson.toJson(it)
                    )
                }
            )
            DataOutcome.Success(crops, fromCache = false)
        } catch (e: Exception) {
            val cached = db.cropCacheDao().getAll()
            if (cached.isNotEmpty()) {
                DataOutcome.Success(
                    cached.map { gson.fromJson(it.payloadJson, CropInfoDto::class.java) },
                    fromCache = true
                )
            } else {
                DataOutcome.Failure(e.message ?: "Unable to load crops.")
            }
        }
    }
}

class AlertRepository(
    private val apiProvider: ApiClientProvider,
    private val db: AgriDatabase,
    private val authGateway: AuthGateway
) {
    fun observeAlerts(): Flow<List<AlertCacheEntity>> = db.alertCacheDao().observeAll()

    suspend fun syncAlerts(lat: Double, lon: Double, locationName: String): DataOutcome<List<UserAlertDto>> {
        return try {
            if (!authGateway.ensureAuthenticated()) throw IllegalStateException("Offline")
            val list = apiProvider.service().syncWeatherAlerts(lat, lon, locationName)
            db.alertCacheDao().upsertAll(
                list.map {
                    AlertCacheEntity(
                        id = it.id,
                        alertType = it.alertType,
                        severity = it.severity,
                        title = it.title,
                        message = it.message,
                        languageCode = it.languageCode,
                        isRead = it.isRead,
                        createdAt = it.createdAt
                    )
                }
            )
            DataOutcome.Success(list, fromCache = false)
        } catch (e: Exception) {
            val cached = db.alertCacheDao().getAll()
            if (cached.isNotEmpty()) {
                val mapped = cached.map {
                    UserAlertDto(it.id, it.alertType, it.severity, it.title, it.message, it.languageCode, it.isRead, it.createdAt)
                }
                DataOutcome.Success(mapped, fromCache = true)
            } else {
                DataOutcome.Failure(e.message ?: "No alerts available offline.")
            }
        }
    }

    suspend fun markRead(alertId: Long) {
        db.alertCacheDao().markRead(alertId)
        try {
            if (authGateway.ensureAuthenticated()) {
                apiProvider.service().markAlertRead(alertId)
            }
        } catch (e: Exception) {
            Log.w("AlertRepository", "Failed to sync read status for alert $alertId", e)
        }
    }
}

class IrrigationRepository(
    private val apiProvider: ApiClientProvider,
    private val authGateway: AuthGateway,
    private val connectivityObserver: ConnectivityObserver? = null,
    private val prefsStore: UserPreferencesStore? = null,
    private val db: AgriDatabase? = null,
    private val gson: Gson = Gson()
) {
    suspend fun getAdvice(request: IrrigationAdviceRequestDto): DataOutcome<IrrigationAdviceResponseDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) {
                throw IllegalStateException(
                    authGateway.lastAuthFailure
                        ?: classifyThrowable(null, connectivityObserver, prefsStore)
                )
            }
            val resp = apiProvider.service().adviseIrrigation(request)
            DataOutcome.Success(resp)
        } catch (e: Exception) {
            val cachedWeather = db?.weatherCacheDao()?.getLatest()?.let { entity ->
                try {
                    gson.fromJson(entity.payloadJson, WeatherResponseDto::class.java)
                } catch (_: Exception) {
                    null
                }
            }
            val offlineAdvice = OfflineAgronomyEngine.calculateIrrigationOffline(request, cachedWeather)
            DataOutcome.Success(
                offlineAdvice,
                fromCache = true,
                cacheNotice = "Server unreachable — showing offline soil/stage estimation${if (cachedWeather != null) " using cached weather" else ""}."
            )
        }
    }
}

class KnowledgeRepository(
    private val apiProvider: ApiClientProvider,
    private val db: AgriDatabase,
    private val authGateway: AuthGateway,
    private val gson: Gson = Gson(),
    private val connectivityObserver: ConnectivityObserver? = null,
    private val prefsStore: UserPreferencesStore? = null
) {
    private val strListType = object : TypeToken<List<String>>() {}.type

    suspend fun getArticles(
        category: String?,
        query: String?,
        languageCode: String = "en"
    ): DataOutcome<List<KnowledgeArticleDto>> {
        return try {
            if (!authGateway.ensureAuthenticated()) {
                throw IllegalStateException(authGateway.lastAuthFailure ?: "Backend connection failed")
            }
            val list = withExponentialBackoff {
                apiProvider.service().getKnowledge(
                    category = category?.takeIf { it != "all" },
                    query = query?.takeIf { it.isNotBlank() },
                    lang = languageCode
                )
            }
            if (category.isNullOrBlank() || category == "all") {
                if (query.isNullOrBlank()) {
                    db.knowledgeCacheDao().upsertAll(
                        list.map {
                            KnowledgeCacheEntity(
                                id = it.id,
                                category = it.category,
                                categoryLabel = it.categoryLabel,
                                title = it.title,
                                summary = it.summary,
                                keyStepsJson = gson.toJson(it.keySteps),
                                cropsApplicableJson = gson.toJson(it.cropsApplicable),
                                source = it.source,
                                updatedAt = it.updatedAt
                            )
                        }
                    )
                }
            }
            DataOutcome.Success(list, fromCache = false)
        } catch (e: Exception) {
            val reason = classifyThrowable(e, connectivityObserver, prefsStore)
            val cached = db.knowledgeCacheDao().getAll()
            if (cached.isNotEmpty()) {
                val mapped = cached.map {
                    KnowledgeArticleDto(
                        id = it.id,
                        category = it.category,
                        categoryLabel = it.categoryLabel,
                        title = it.title,
                        summary = it.summary,
                        keySteps = gson.fromJson(it.keyStepsJson, strListType),
                        cropsApplicable = gson.fromJson(it.cropsApplicableJson, strListType),
                        languageCode = languageCode,
                        source = it.source,
                        updatedAt = it.updatedAt
                    )
                }.filter { art ->
                    (category == null || category == "all" || art.category == category) &&
                        (query.isNullOrBlank() || art.title.contains(query, ignoreCase = true) || art.summary.contains(query, ignoreCase = true))
                }
                DataOutcome.Success(mapped, fromCache = true, cacheNotice = reason)
            } else {
                val baseline = OfflineAgronomyEngine.bundledKnowledgeBaseline(languageCode).filter { art ->
                    (category == null || category == "all" || art.category == category) &&
                        (query.isNullOrBlank() || art.title.contains(query, ignoreCase = true) || art.summary.contains(query, ignoreCase = true))
                }
                if (baseline.isNotEmpty()) {
                    DataOutcome.Success(
                        baseline,
                        fromCache = true,
                        cacheNotice = "Offline baseline ICAR references ($reason)"
                    )
                } else {
                    DataOutcome.Failure(reason)
                }
            }
        }
    }
}

class SchemesRepository(
    private val apiProvider: ApiClientProvider,
    private val db: AgriDatabase,
    private val authGateway: AuthGateway,
    private val gson: Gson = Gson(),
    private val connectivityObserver: ConnectivityObserver? = null,
    private val prefsStore: UserPreferencesStore? = null
) {
    suspend fun getSchemes(category: String?, query: String?): DataOutcome<List<GovernmentSchemeDto>> {
        return try {
            if (!authGateway.ensureAuthenticated()) {
                throw IllegalStateException(authGateway.lastAuthFailure ?: "Backend connection failed")
            }
            val list = withExponentialBackoff {
                apiProvider.service().getSchemes(
                    category = category?.takeIf { it != "all" },
                    query = query?.takeIf { it.isNotBlank() }
                )
            }
            if ((category == null || category == "all") && query.isNullOrBlank()) {
                db.schemeCacheDao().upsertAll(
                    list.map {
                        SchemeCacheEntity(
                            id = it.id,
                            name = it.name,
                            shortName = it.shortName,
                            ministryOrState = it.ministryOrState,
                            category = it.category,
                            summary = it.summary,
                            payloadJson = gson.toJson(it),
                            lastVerified = it.lastVerified
                        )
                    }
                )
            }
            DataOutcome.Success(list, fromCache = false)
        } catch (e: Exception) {
            val reason = classifyThrowable(e, connectivityObserver, prefsStore)
            val cached = db.schemeCacheDao().getAll()
            if (cached.isNotEmpty()) {
                val mapped = cached.map {
                    gson.fromJson(it.payloadJson, GovernmentSchemeDto::class.java)
                }.filter { s ->
                    (category == null || category == "all" || s.category.contains(category, ignoreCase = true)) &&
                        (query.isNullOrBlank() || s.name.contains(query, ignoreCase = true) || s.shortName.contains(query, ignoreCase = true))
                }
                DataOutcome.Success(mapped, fromCache = true, cacheNotice = reason)
            } else {
                val baseline = OfflineAgronomyEngine.bundledSchemesBaseline().filter { s ->
                    (category == null || category == "all" || s.category.contains(category, ignoreCase = true)) &&
                        (query.isNullOrBlank() || s.name.contains(query, ignoreCase = true) || s.shortName.contains(query, ignoreCase = true))
                }
                if (baseline.isNotEmpty()) {
                    DataOutcome.Success(
                        baseline,
                        fromCache = true,
                        cacheNotice = "Offline bundled scheme summaries ($reason)"
                    )
                } else {
                    DataOutcome.Failure(reason)
                }
            }
        }
    }
}

class PendingSyncManager(
    private val appContext: Context,
    private val apiProvider: ApiClientProvider,
    private val db: AgriDatabase,
    private val prefsStore: UserPreferencesStore,
    private val authGateway: AuthGateway,
    private val gson: Gson = Gson()
) {
    fun observePendingCount(): Flow<Int> = db.pendingSyncDao().observePendingCount()

    fun scheduleDeferredSync() {
        SyncWorker.enqueueImmediateWhenConnected(appContext)
    }

    suspend fun flushPending(): Int {
        val pending = db.pendingSyncDao().getAll()
        if (pending.isEmpty()) return 0
        if (!authGateway.ensureAuthenticated()) return 0

        var synced = 0
        val api = apiProvider.service()
        for (item in pending) {
            try {
                when (item.actionType) {
                    "profile_update" -> {
                        val dto = gson.fromJson(item.payloadJson, ProfileUpdateRequestDto::class.java)
                        api.updateMyProfile(dto)
                        db.pendingSyncDao().deleteById(item.id)
                        synced++
                    }
                    "assistant_question" -> {
                        val req = gson.fromJson(item.payloadJson, AssistantAskRequestDto::class.java)
                        val resp = api.askAssistant(req)
                        db.conversationDao().insert(
                            ConversationEntity(
                                sessionId = resp.sessionId,
                                role = "assistant",
                                languageCode = resp.languageCode,
                                messageText = resp.answerText,
                                inputMode = req.inputMode,
                                intent = resp.intent,
                                followUpQuestionsJson = gson.toJson(resp.followUpQuestions),
                                confidenceNote = resp.confidenceNote
                            )
                        )
                        db.pendingSyncDao().deleteById(item.id)
                        synced++
                    }
                    else -> db.pendingSyncDao().deleteById(item.id)
                }
            } catch (e: Exception) {
                Log.w("PendingSyncManager", "Failed syncing item ${item.id} (${item.actionType})", e)
                db.pendingSyncDao().incrementRetry(item.id)
            }
        }
        if (synced > 0) {
            prefsStore.setLastSyncEpochMs(System.currentTimeMillis())
        }
        return synced
    }
}
