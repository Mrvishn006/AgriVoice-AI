package com.agrivoice.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.agrivoice.ai.data.remote.CropDoctorResponseDto
import com.agrivoice.ai.data.repository.CropDoctorGateway
import com.agrivoice.ai.data.repository.DataOutcome
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.io.File

data class CropDoctorUiState(
    val isAnalyzing: Boolean = false,
    val result: CropDoctorResponseDto? = null,
    val history: List<CropDoctorResponseDto> = emptyList(),
    val errorMessage: String? = null
)

class CropDoctorViewModel(
    private val repository: CropDoctorGateway
) : ViewModel() {

    private val _uiState = MutableStateFlow(CropDoctorUiState())
    val uiState: StateFlow<CropDoctorUiState> = _uiState.asStateFlow()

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
        languageCode: String
    ) {
        if (_uiState.value.isAnalyzing) return
        val ageDays = cropAgeDaysText?.trim()?.toIntOrNull()
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isAnalyzing = true, errorMessage = null)
            when (
                val res = repository.analyzeImage(
                    imageFile = imageFile,
                    cropType = cropType,
                    cropAgeDays = ageDays,
                    symptoms = symptoms,
                    affectedArea = affectedArea,
                    languageCode = languageCode
                )
            ) {
                is DataOutcome.Success -> {
                    val updatedHistory = listOf(res.data) + _uiState.value.history
                    _uiState.value = CropDoctorUiState(
                        result = res.data,
                        history = updatedHistory.take(20)
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(
                        isAnalyzing = false,
                        errorMessage = res.message
                    )
                }
            }
        }
    }

    fun clearResult() {
        _uiState.value = _uiState.value.copy(result = null, errorMessage = null)
    }
}
