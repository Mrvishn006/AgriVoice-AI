package com.agrivoice.ai

import com.agrivoice.ai.data.local.ConversationEntity
import com.agrivoice.ai.data.local.UserPrefsSnapshot
import com.agrivoice.ai.data.remote.AssistantAskResponseDto
import com.agrivoice.ai.data.remote.CropDoctorResponseDto
import com.agrivoice.ai.data.remote.NetworkErrorCategory
import com.agrivoice.ai.data.remote.NetworkErrorClassifier
import com.agrivoice.ai.data.remote.PossibleCauseDto
import com.agrivoice.ai.data.remote.SpeechTranscribeResponseDto
import com.agrivoice.ai.data.repository.CropDoctorGateway
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.VoiceAssistantGateway
import com.agrivoice.ai.ui.viewmodel.CropDoctorViewModel
import com.agrivoice.ai.ui.viewmodel.parseIrrigationVoiceQuery
import com.agrivoice.ai.ui.viewmodel.parseMandiVoiceQuery
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

@OptIn(ExperimentalCoroutinesApi::class)
class ComprehensiveFeatureTests {

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun onboardingAndThemePreferencesDoNotResetLanguageOrLocationDefaults() {
        val fresh = UserPrefsSnapshot()
        assertFalse(fresh.onboardingCompleted)
        assertFalse(fresh.permissionsReviewed)
        assertEquals("system", fresh.themeMode)
        assertFalse(fresh.hasSavedLocation)

        val completed = fresh.copy(
            onboardingCompleted = true,
            permissionsReviewed = true,
            preferredLanguage = "hi",
            themeMode = "dark"
        )
        assertTrue(completed.onboardingCompleted)
        assertTrue(completed.permissionsReviewed)
        assertEquals("hi", completed.preferredLanguage)
        assertEquals("dark", completed.themeMode)
    }

    @Test
    fun networkErrorClassifierDistinguishesOfflinePlaceholderAndServerErrors() {
        val offline = NetworkErrorClassifier.classify(ConnectException(), isInternetOnline = false, backendUrl = "https://api.example.org/")
        assertEquals(NetworkErrorCategory.INTERNET_UNAVAILABLE, offline.category)

        val placeholder = NetworkErrorClassifier.classify(ConnectException(), isInternetOnline = true, backendUrl = "https://api.agrivoice.example.com/")
        assertEquals(NetworkErrorCategory.PLACEHOLDER_OR_DEV_URL, placeholder.category)
        assertFalse(placeholder.retryable)

        val dns = NetworkErrorClassifier.classify(UnknownHostException("bad.host"), isInternetOnline = true, backendUrl = "https://myserver.example.net/")
        assertEquals(NetworkErrorCategory.UNKNOWN_HOST, dns.category)

        val refused = NetworkErrorClassifier.classify(ConnectException("refused"), isInternetOnline = true, backendUrl = "http://10.0.2.2:8000/")
        assertEquals(NetworkErrorCategory.BACKEND_UNREACHABLE, refused.category)

        val timeout = NetworkErrorClassifier.classify(SocketTimeoutException(), isInternetOnline = true, backendUrl = "http://192.168.1.10:8000/")
        assertEquals(NetworkErrorCategory.TIMEOUT, timeout.category)
    }

    @Test
    fun mandiAndIrrigationVoiceParsersExtractMultilingualEntities() {
        val mandiEn = parseMandiVoiceQuery("Show me today's cotton prices near Warangal")
        assertEquals("Cotton", mandiEn.commodity)
        assertEquals("Warangal", mandiEn.market)
        assertEquals("Telangana", mandiEn.state)

        val mandiHi = parseMandiVoiceQuery("गूंटूर में धान का भाव बताओ")
        assertEquals("Paddy", mandiHi.commodity)
        assertEquals("Guntur", mandiHi.market)
        assertEquals("Andhra Pradesh", mandiHi.state)

        val irrTe = parseIrrigationVoiceQuery("నల్ల రేగడి నేలలో డ్రిప్ తో పత్తి పంటకు నీరు")
        assertEquals("Cotton", irrTe.crop)
        assertEquals("Black cotton soil", irrTe.soil)
        assertEquals("Drip", irrTe.method)
    }

    @Test
    fun cropDoctorVoiceConsultationPreservesUploadedAnalysisContext() = runTest {
        var capturedCropCtx: Map<String, Any>? = null
        val fakeCrop = object : CropDoctorGateway {
            override suspend fun analyzeImage(
                imageFile: File,
                cropType: String?,
                cropAgeDays: Int?,
                symptoms: String?,
                affectedArea: String?,
                languageCode: String
            ): DataOutcome<CropDoctorResponseDto> {
                return DataOutcome.Success(
                    CropDoctorResponseDto(
                        analysisId = 10L,
                        cropType = "Cotton",
                        cropAgeDays = 40,
                        possibleCauses = listOf(PossibleCauseDto("Nitrogen deficiency", "Possible", "Lower leaf yellowing")),
                        confidenceLevel = "medium",
                        confidenceScore = 0.6f,
                        followUpQuestions = listOf("Are old leaves yellow?"),
                        safeNextSteps = listOf("Check drainage and consult KVK."),
                        preventionGuidance = listOf("Split nitrogen doses."),
                        recommendExpert = false,
                        disclaimer = "Preliminary triage only.",
                        providerUsed = "gemini_vision",
                        isLiveAi = true,
                        createdAt = "2026-11-27T12:00:00Z"
                    )
                )
            }

            override suspend fun getHistory(): DataOutcome<List<CropDoctorResponseDto>> = DataOutcome.Success(emptyList())
        }

        val fakeVoice = object : VoiceAssistantGateway {
            override fun observeMessages(): Flow<List<ConversationEntity>> = MutableStateFlow(emptyList())
            override suspend fun syncFromServer(): DataOutcome<Unit> = DataOutcome.Success(Unit)
            override suspend fun ask(
                question: String,
                languageCode: String,
                inputMode: String,
                cropContext: Map<String, Any>?
            ): DataOutcome<AssistantAskResponseDto> {
                capturedCropCtx = cropContext
                return DataOutcome.Success(
                    AssistantAskResponseDto(
                        sessionId = "cd-1",
                        languageCode = languageCode,
                        bcp47Locale = "$languageCode-IN",
                        answerText = "For Cotton, nitrogen deficiency is a possible cause.",
                        intent = "crop_health",
                        followUpQuestions = emptyList(),
                        confidenceNote = "Crop consultation",
                        providerUsed = "rule_based_crop_consultation",
                        isLiveAi = false,
                        createdAt = "2026-11-27T12:01:00Z"
                    )
                )
            }
            override suspend fun transcribeAudioClip(audioFile: File, languageCode: String): DataOutcome<SpeechTranscribeResponseDto> =
                DataOutcome.Failure("Unused")
            override suspend fun clearHistory(): DataOutcome<Unit> = DataOutcome.Success(Unit)
        }

        val vm = CropDoctorViewModel(fakeCrop, fakeVoice)
        val tmp = File.createTempFile("leaf", ".jpg").apply { writeBytes(byteArrayOf(1, 2, 3)) }
        try {
            vm.analyzeCropPhoto(tmp, "Cotton", "40", "Yellow leaves", "1 acre", "en")
            advanceUntilIdle()
            assertNotNull(vm.uiState.value.result)

            vm.askConsultationQuestion("What disease does my plant have?", "en")
            advanceUntilIdle()

            assertNotNull(capturedCropCtx)
            assertEquals("Cotton", capturedCropCtx!!["crop_type"])
            assertEquals(2, vm.uiState.value.consultationMessages.size)
            assertNotNull(vm.uiState.value.latestConsultToSpeak)

            vm.consumeConsultationSpeech()
            assertNull(vm.uiState.value.latestConsultToSpeak)
        } finally {
            tmp.delete()
        }
    }

    @Test
    fun teluguMandiVoiceQueryAndOfflineCropDoctorFlow() = runTest {
        val parsed = parseMandiVoiceQuery("Warangal lo patti dhara entha?")
        assertEquals("Cotton", parsed.commodity)
        assertEquals("Warangal", parsed.market)
        assertEquals("Telangana", parsed.state)

        val fakeCrop = object : CropDoctorGateway {
            override suspend fun analyzeImage(
                imageFile: File,
                cropType: String?,
                cropAgeDays: Int?,
                symptoms: String?,
                affectedArea: String?,
                languageCode: String
            ): DataOutcome<CropDoctorResponseDto> = DataOutcome.Failure("Offline")

            override suspend fun analyzeOffline(
                imageFile: File,
                cropType: String?,
                cropAgeDays: Int?,
                symptoms: String?,
                languageCode: String
            ): DataOutcome<CropDoctorResponseDto> = DataOutcome.Success(
                CropDoctorResponseDto(
                    analysisId = -1L,
                    cropType = "Chilli",
                    cropAgeDays = 30,
                    possibleCauses = listOf(PossibleCauseDto("Chilli — Cercospora Leaf Spot", "Calibrated 81%", "Frogeye spots")),
                    confidenceLevel = "high",
                    confidenceScore = 0.81f,
                    isUncertain = false,
                    followUpQuestions = listOf("Are lesions spreading after rain?"),
                    safeNextSteps = listOf("Remove bad lower leaves and consult KVK."),
                    preventionGuidance = listOf("Maintain spacing."),
                    recommendExpert = true,
                    disclaimer = "Preliminary offline AI triage only",
                    providerUsed = "android_offline_onnx_mobilenetv3",
                    isLiveAi = false,
                    createdAt = "2026-11-27T12:00:00Z"
                )
            )

            override suspend fun getHistory(): DataOutcome<List<CropDoctorResponseDto>> = DataOutcome.Success(emptyList())
        }

        val vm = CropDoctorViewModel(fakeCrop)
        val tmp = File.createTempFile("chilli_leaf", ".jpg").apply { writeBytes(byteArrayOf(1, 2, 3)) }
        try {
            vm.analyzeCropPhoto(tmp, "Chilli", "30", "Spots", "Patch", "te", offlineOnly = true)
            advanceUntilIdle()
            val res = vm.uiState.value.result
            assertNotNull(res)
            assertEquals("android_offline_onnx_mobilenetv3", res?.providerUsed)
            assertEquals("Chilli", res?.cropType)
            assertFalse(res?.isUncertain == true)
        } finally {
            tmp.delete()
        }
    }
}
