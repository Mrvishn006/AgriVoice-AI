package com.agrivoice.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.agrivoice.ai.data.remote.AssistantAskResponseDto
import com.agrivoice.ai.data.remote.CropDoctorResponseDto
import com.agrivoice.ai.data.repository.CropDoctorGateway
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.VoiceAssistantGateway
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.io.File

data class CropConsultationTurn(
    val isUser: Boolean,
    val text: String,
    val languageCode: String
)

data class CropDoctorUiState(
    val isAnalyzing: Boolean = false,
    val result: CropDoctorResponseDto? = null,
    val history: List<CropDoctorResponseDto> = emptyList(),
    val errorMessage: String? = null,
    val consultationMessages: List<CropConsultationTurn> = emptyList(),
    val isConsulting: Boolean = false,
    val consultationError: String? = null,
    val latestConsultToSpeak: AssistantAskResponseDto? = null
)

class CropDoctorViewModel(
    private val repository: CropDoctorGateway,
    private val voiceGateway: VoiceAssistantGateway? = null
) : ViewModel() {

    private val _uiState = MutableStateFlow(CropDoctorUiState())
    val uiState: StateFlow<CropDoctorUiState> = _uiState.asStateFlow()
    private var consultSeq = 0L

    fun loadHistory() {
        viewModelScope.launch {
            when (val res = repository.getHistory()) {
                is DataOutcome.Success -> _uiState.value = _uiState.value.copy(history = res.data)
                is DataOutcome.Failure -> {}
            }
        }
    }

    fun analyzeCropPhoto(
        imageFile: File,
        cropType: String?,
        cropAgeDaysText: String?,
        symptoms: String?,
        affectedArea: String?,
        languageCode: String,
        offlineOnly: Boolean = false
    ) {
        if (_uiState.value.isAnalyzing) return
        val ageDays = cropAgeDaysText?.trim()?.toIntOrNull()
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isAnalyzing = true, errorMessage = null)
            val outcome = if (offlineOnly) {
                repository.analyzeOffline(
                    imageFile = imageFile,
                    cropType = cropType,
                    cropAgeDays = ageDays,
                    symptoms = symptoms,
                    languageCode = languageCode
                )
            } else {
                repository.analyzeImage(
                    imageFile = imageFile,
                    cropType = cropType,
                    cropAgeDays = ageDays,
                    symptoms = symptoms,
                    affectedArea = affectedArea,
                    languageCode = languageCode
                )
            }
            when (outcome) {
                is DataOutcome.Success -> {
                    val updatedHistory = listOf(outcome.data) + _uiState.value.history
                    _uiState.value = CropDoctorUiState(
                        result = outcome.data,
                        history = updatedHistory.take(20)
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(
                        isAnalyzing = false,
                        errorMessage = outcome.message
                    )
                }
            }
        }
    }

    fun clearResult() {
        consultSeq++
        _uiState.value = _uiState.value.copy(
            result = null,
            errorMessage = null,
            consultationMessages = emptyList(),
            consultationError = null,
            latestConsultToSpeak = null
        )
    }

    fun askConsultationQuestion(question: String, languageCode: String) {
        val clean = question.trim()
        if (clean.isEmpty()) {
            _uiState.value = _uiState.value.copy(consultationError = "Please speak or type a question about your crop photo.")
            return
        }
        val vg = voiceGateway ?: run {
            _uiState.value = _uiState.value.copy(consultationError = "Voice consultation service unavailable.")
            return
        }
        if (_uiState.value.isConsulting) return
        val resSnapshot = _uiState.value.result
        val cropCtx = if (resSnapshot != null) {
            mapOf(
                "crop_type" to (resSnapshot.cropType ?: "Crop"),
                "confidence_level" to resSnapshot.confidenceLevel,
                "possible_causes" to resSnapshot.possibleCauses.map {
                    mapOf("name" to it.name, "likelihood" to it.likelihood, "reasoning" to it.reasoning)
                },
                "safe_next_steps" to resSnapshot.safeNextSteps,
                "prevention_guidance" to resSnapshot.preventionGuidance
            )
        } else null

        val reqId = ++consultSeq
        val withUser = _uiState.value.consultationMessages + CropConsultationTurn(true, clean, languageCode)
        _uiState.value = _uiState.value.copy(
            consultationMessages = withUser,
            isConsulting = true,
            consultationError = null
        )
        viewModelScope.launch {
            when (val res = vg.ask(clean, languageCode, "voice", cropCtx)) {
                is DataOutcome.Success -> {
                    if (reqId == consultSeq) {
                        val withBot = _uiState.value.consultationMessages + CropConsultationTurn(
                            isUser = false,
                            text = res.data.answerText,
                            languageCode = res.data.languageCode
                        )
                        _uiState.value = _uiState.value.copy(
                            isConsulting = false,
                            consultationMessages = withBot,
                            consultationError = null,
                            latestConsultToSpeak = res.data
                        )
                    }
                }
                is DataOutcome.Failure -> {
                    if (reqId == consultSeq) {
                        _uiState.value = _uiState.value.copy(
                            isConsulting = false,
                            consultationError = res.message
                        )
                    }
                }
            }
        }
    }

    fun consumeConsultationSpeech() {
        _uiState.value = _uiState.value.copy(latestConsultToSpeak = null)
    }

    fun deleteRecord(analysisId: Long) {
        viewModelScope.launch {
            when (val res = repository.deleteRecord(analysisId)) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        history = _uiState.value.history.filterNot { it.analysisId == analysisId },
                        result = if (_uiState.value.result?.analysisId == analysisId) null else _uiState.value.result
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(errorMessage = res.message)
                }
            }
        }
    }
}
