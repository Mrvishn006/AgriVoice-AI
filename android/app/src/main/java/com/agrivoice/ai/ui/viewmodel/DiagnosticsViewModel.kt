package com.agrivoice.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.agrivoice.ai.data.repository.DiagnosticsGateway
import com.agrivoice.ai.data.repository.DiagnosticsSnapshot
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class DiagnosticsUiState(
    val isChecking: Boolean = false,
    val snapshot: DiagnosticsSnapshot? = null
)

class DiagnosticsViewModel(
    private val repository: DiagnosticsGateway
) : ViewModel() {

    private val _uiState = MutableStateFlow(DiagnosticsUiState())
    val uiState: StateFlow<DiagnosticsUiState> = _uiState.asStateFlow()

    fun refreshDiagnostics() {
        if (_uiState.value.isChecking) return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isChecking = true)
            val snap = repository.runDiagnostics()
            _uiState.value = DiagnosticsUiState(isChecking = false, snapshot = snap)
        }
    }
}
