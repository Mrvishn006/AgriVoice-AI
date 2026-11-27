package com.agrivoice.ai

import com.agrivoice.ai.data.local.ConversationEntity
import com.agrivoice.ai.data.remote.AssistantAskResponseDto
import com.agrivoice.ai.data.remote.SpeechTranscribeResponseDto
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.VoiceAssistantGateway
import com.agrivoice.ai.ui.viewmodel.VoiceAssistantViewModel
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
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import java.io.File

@OptIn(ExperimentalCoroutinesApi::class)
class VoiceAssistantViewModelTest {

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    private class FakeVoiceGateway(
        var failNext: Boolean = false,
        var transcribeAvailable: Boolean = true
    ) : VoiceAssistantGateway {
        private val flow = MutableStateFlow<List<ConversationEntity>>(emptyList())

        override fun observeMessages(): Flow<List<ConversationEntity>> = flow

        override suspend fun syncFromServer(): DataOutcome<Unit> = DataOutcome.Success(Unit)

        override suspend fun ask(
            question: String,
            languageCode: String,
            inputMode: String,
            cropContext: Map<String, Any>?
        ): DataOutcome<AssistantAskResponseDto> {
            if (failNext) return DataOutcome.Failure("Network unreachable")
            val nextId = (flow.value.size + 1).toLong()
            val userMsg = ConversationEntity(
                id = nextId,
                sessionId = "s1",
                role = "user",
                languageCode = languageCode,
                messageText = question,
                inputMode = inputMode
            )
            val botDto = AssistantAskResponseDto(
                sessionId = "s1",
                languageCode = languageCode,
                bcp47Locale = "$languageCode-IN",
                answerText = "Yellow leaves on cotton can have multiple causes.",
                intent = "crop_health",
                followUpQuestions = listOf("Around 45 days (vegetative)"),
                confidenceNote = "Preliminary triage only",
                providerUsed = "rule_based_agronomy",
                isLiveAi = false,
                createdAt = "2026-11-27T10:00:00Z"
            )
            val botMsg = ConversationEntity(
                id = nextId + 1,
                sessionId = "s1",
                role = "assistant",
                languageCode = languageCode,
                messageText = botDto.answerText,
                inputMode = inputMode,
                intent = botDto.intent
            )
            flow.value = flow.value + userMsg + botMsg
            return DataOutcome.Success(botDto)
        }

        override suspend fun transcribeAudioClip(
            audioFile: File,
            languageCode: String
        ): DataOutcome<SpeechTranscribeResponseDto> {
            if (!transcribeAvailable) {
                return DataOutcome.Failure("Cloud STT not configured")
            }
            return DataOutcome.Success(
                SpeechTranscribeResponseDto(
                    transcript = "నా పత్తి ఆకులు పసుపుగా ఉన్నాయి",
                    detectedLanguage = languageCode,
                    confidence = 0.92f,
                    providerUsed = "sarvam_stt",
                    isAvailable = true,
                    message = "OK"
                )
            )
        }

        override suspend fun clearHistory(): DataOutcome<Unit> {
            flow.value = emptyList()
            return DataOutcome.Success(Unit)
        }
    }

    @Test
    fun askQuestionPopulatesConversationAndSpeakEvent() = runTest {
        val gateway = FakeVoiceGateway()
        val vm = VoiceAssistantViewModel(gateway)

        vm.sendQuestion("My cotton leaves are turning yellow.", "en", "voice")
        advanceUntilIdle()

        assertEquals(2, vm.messages.value.size)
        assertNotNull(vm.uiState.value.latestAnswerToSpeak)
        assertNull(vm.uiState.value.errorMessage)

        vm.clearHistory()
        advanceUntilIdle()
        assertEquals(0, vm.messages.value.size)
    }

    @Test
    fun cloudAudioFallbackTranscribesAndAsksAssistant() = runTest {
        val gateway = FakeVoiceGateway(transcribeAvailable = true)
        val vm = VoiceAssistantViewModel(gateway)
        val tmp = File.createTempFile("voice", ".m4a")
        tmp.writeBytes(byteArrayOf(1, 2, 3))
        try {
            vm.transcribeAudioFallback(tmp, "te")
            advanceUntilIdle()
            assertEquals(2, vm.messages.value.size)
            assertEquals("te", vm.messages.value.first().languageCode)
        } finally {
            tmp.delete()
        }
    }

    @Test
    fun blankQuestionAndApiFailureShowFriendlyErrors() = runTest {
        val gateway = FakeVoiceGateway(failNext = true)
        val vm = VoiceAssistantViewModel(gateway)

        vm.sendQuestion("   ", "te", "voice")
        assertNotNull(vm.uiState.value.errorMessage)

        vm.sendQuestion("cotton leaves", "te", "voice")
        advanceUntilIdle()
        assertEquals("Network unreachable", vm.uiState.value.errorMessage)
    }

    @Test
    fun clearHistoryCancelsInFlightSpeakEvent() = runTest {
        val gateway = FakeVoiceGateway()
        val vm = VoiceAssistantViewModel(gateway)

        vm.sendQuestion("What fertilizer for paddy?", "en", "voice")
        // Clear before coroutine advances
        vm.clearHistory()
        advanceUntilIdle()

        assertNull(vm.uiState.value.latestAnswerToSpeak)
        assertEquals(0, vm.messages.value.size)
    }
}
