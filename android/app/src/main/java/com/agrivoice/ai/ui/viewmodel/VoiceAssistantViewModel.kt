package com.agrivoice.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.agrivoice.ai.data.local.ConversationEntity
import com.agrivoice.ai.data.remote.AssistantAskResponseDto
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.VoiceAssistantGateway
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import java.io.File

data class VoiceAssistantUiState(
    val isLoading: Boolean = false,
    val isTranscribingAudio: Boolean = false,
    val errorMessage: String? = null,
    val latestAnswerToSpeak: AssistantAskResponseDto? = null
)

class VoiceAssistantViewModel(
    private val repository: VoiceAssistantGateway
) : ViewModel() {

    val messages: StateFlow<List<ConversationEntity>> = repository.observeMessages().stateIn(
        scope = viewModelScope,
        started = SharingStarted.Eagerly,
        initialValue = emptyList()
    )

    private val _uiState = MutableStateFlow(VoiceAssistantUiState())
    val uiState: StateFlow<VoiceAssistantUiState> = _uiState.asStateFlow()

    private var requestSeq = 0L

    fun syncHistoryFromServer() {
        viewModelScope.launch {
            repository.syncFromServer()
        }
    }

    fun sendQuestion(question: String, languageCode: String, inputMode: String = "voice") {
        if (_uiState.value.isLoading) return // Prevent duplicate concurrent requests
        val clean = question.trim()
        if (clean.isEmpty()) {
            _uiState.value = _uiState.value.copy(errorMessage = "Please speak or type a question.")
            return
        }
        val reqId = ++requestSeq
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            when (val res = repository.ask(clean, languageCode, inputMode)) {
                is DataOutcome.Success -> {
                    if (reqId == requestSeq) {
                        _uiState.value = VoiceAssistantUiState(
                            isLoading = false,
                            errorMessage = null,
                            latestAnswerToSpeak = res.data
                        )
                    }
                }
                is DataOutcome.Failure -> {
                    if (reqId == requestSeq) {
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            errorMessage = res.message
                        )
                    }
                }
            }
        }
    }

    fun transcribeAudioFallback(audioFile: File, languageCode: String) {
        if (_uiState.value.isTranscribingAudio || _uiState.value.isLoading) return
        val reqId = ++requestSeq
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isTranscribingAudio = true, errorMessage = null)
            when (val res = repository.transcribeAudioClip(audioFile, languageCode)) {
                is DataOutcome.Success -> {
                    if (reqId == requestSeq) {
                        _uiState.value = _uiState.value.copy(isTranscribingAudio = false)
                        sendQuestion(res.data.transcript, languageCode, "voice")
                    }
                }
                is DataOutcome.Failure -> {
                    if (reqId == requestSeq) {
                        _uiState.value = _uiState.value.copy(
                            isTranscribingAudio = false,
                            errorMessage = res.message
                        )
                    }
                }
            }
        }
    }

    fun clearHistory() {
        requestSeq++
        viewModelScope.launch {
            repository.clearHistory()
            _uiState.value = VoiceAssistantUiState()
        }
    }

    fun consumeSpokenEvent() {
        _uiState.value = _uiState.value.copy(latestAnswerToSpeak = null)
    }

    fun dismissError() {
        _uiState.value = _uiState.value.copy(errorMessage = null)
    }
}
