package com.agrivoice.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.agrivoice.ai.data.remote.NotificationPreferencesDto
import com.agrivoice.ai.data.remote.NotificationPreferencesUpdateDto
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.EmailGateway
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class EmailUiState(
    val isLoading: Boolean = false,
    val isRequestingOtp: Boolean = false,
    val resendCooldownSeconds: Int = 0,
    val email: String = "",
    val emailVerified: Boolean = false,
    val providerConfigured: Boolean = false,
    val otpSent: Boolean = false,
    val loginOtpSent: Boolean = false,
    val loginOtpVerified: Boolean = false,
    val resetTokenSent: Boolean = false,
    val resetCompleted: Boolean = false,
    val preferences: NotificationPreferencesDto = NotificationPreferencesDto(
        advisoriesEnabled = true,
        announcementsEnabled = true,
        featureUpdatesEnabled = true,
        accountUpdatesEnabled = true,
        securityAlertsEnabled = true
    ),
    val successMessage: String? = null,
    val errorMessage: String? = null
)

class EmailViewModel(private val gateway: EmailGateway) : ViewModel() {

    private val _uiState = MutableStateFlow(EmailUiState())
    val uiState: StateFlow<EmailUiState> = _uiState.asStateFlow()

    private var cooldownJob: Job? = null

    private fun startCooldown(seconds: Int) {
        if (seconds <= 0) return
        cooldownJob?.cancel()
        cooldownJob = viewModelScope.launch {
            var remaining = seconds
            while (remaining >= 0) {
                _uiState.value = _uiState.value.copy(resendCooldownSeconds = remaining)
                if (remaining == 0) break
                delay(1000L)
                remaining--
            }
        }
    }

    fun loadEmailStatus() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            when (val res = gateway.getEmailStatus()) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        email = res.data.email.orEmpty(),
                        emailVerified = res.data.emailVerified,
                        providerConfigured = res.data.providerConfigured
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isLoading = false)
                }
            }
        }
    }

    fun requestVerificationOtp(email: String) {
        if (_uiState.value.isRequestingOtp || _uiState.value.resendCooldownSeconds > 0) return
        val clean = email.trim()
        if (!clean.contains("@")) {
            _uiState.value = _uiState.value.copy(errorMessage = "Please enter a valid email address.")
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isRequestingOtp = true, errorMessage = null, successMessage = null)
            when (val res = gateway.requestVerificationOtp(clean)) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isRequestingOtp = false,
                        email = clean,
                        otpSent = true,
                        successMessage = res.data.message
                    )
                    startCooldown(res.data.cooldownSeconds ?: 60)
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isRequestingOtp = false, errorMessage = res.message)
                }
            }
        }
    }

    fun resendVerificationOtp(email: String) {
        if (_uiState.value.isRequestingOtp || _uiState.value.resendCooldownSeconds > 0) return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isRequestingOtp = true, errorMessage = null, successMessage = null)
            when (val res = gateway.resendVerificationOtp(email.trim().ifBlank { null })) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isRequestingOtp = false,
                        otpSent = true,
                        successMessage = res.data.message
                    )
                    startCooldown(res.data.cooldownSeconds ?: 60)
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isRequestingOtp = false, errorMessage = res.message)
                }
            }
        }
    }

    fun verifyEmailOtp(email: String, otpCode: String) {
        if (_uiState.value.isLoading) return
        val cleanOtp = otpCode.trim()
        if (cleanOtp.length != 6 || !cleanOtp.all { it.isDigit() }) {
            _uiState.value = _uiState.value.copy(errorMessage = "Enter the 6-digit numeric OTP.")
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null, successMessage = null)
            when (val res = gateway.verifyEmailOtp(email.trim().ifBlank { null }, cleanOtp)) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        emailVerified = res.data.emailVerified ?: true,
                        successMessage = res.data.message
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isLoading = false, errorMessage = res.message)
                }
            }
        }
    }

    fun requestLoginOtp(email: String) {
        if (_uiState.value.isRequestingOtp || _uiState.value.resendCooldownSeconds > 0) return
        val clean = email.trim()
        if (!clean.contains("@")) {
            _uiState.value = _uiState.value.copy(errorMessage = "Please enter a valid verified email address.")
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isRequestingOtp = true, errorMessage = null, successMessage = null)
            when (val res = gateway.requestLoginOtp(clean)) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isRequestingOtp = false,
                        loginOtpSent = true,
                        successMessage = res.data.message
                    )
                    startCooldown(res.data.cooldownSeconds ?: 60)
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isRequestingOtp = false, errorMessage = res.message)
                }
            }
        }
    }

    fun verifyLoginOtp(email: String, otpCode: String) {
        if (_uiState.value.isLoading) return
        val cleanOtp = otpCode.trim()
        if (cleanOtp.length != 6 || !cleanOtp.all { it.isDigit() }) {
            _uiState.value = _uiState.value.copy(errorMessage = "Enter the 6-digit login OTP.")
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null, successMessage = null)
            when (val res = gateway.verifyLoginOtp(email.trim(), cleanOtp)) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        loginOtpVerified = true,
                        email = res.data.email ?: email.trim(),
                        emailVerified = res.data.emailVerified,
                        successMessage = "Signed in as ${res.data.fullName}."
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isLoading = false, errorMessage = res.message)
                }
            }
        }
    }

    fun requestPasswordReset(email: String) {
        if (_uiState.value.isLoading) return
        val clean = email.trim()
        if (!clean.contains("@")) {
            _uiState.value = _uiState.value.copy(errorMessage = "Please enter your email address.")
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null, successMessage = null)
            when (val res = gateway.requestPasswordReset(clean)) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        resetTokenSent = true,
                        successMessage = res.data.message
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isLoading = false, errorMessage = res.message)
                }
            }
        }
    }

    fun confirmPasswordReset(email: String, resetToken: String, newPin: String) {
        if (_uiState.value.isLoading) return
        if (resetToken.trim().length < 12 || newPin.trim().length < 4) {
            _uiState.value = _uiState.value.copy(errorMessage = "Enter the reset token from your email and a 4+ digit new PIN.")
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null, successMessage = null)
            when (val res = gateway.confirmPasswordReset(email.trim(), resetToken.trim(), newPin.trim())) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        resetCompleted = true,
                        successMessage = res.data.message
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isLoading = false, errorMessage = res.message)
                }
            }
        }
    }

    fun loadNotificationPreferences() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            when (val res = gateway.getNotificationPreferences()) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(isLoading = false, preferences = res.data)
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isLoading = false, errorMessage = res.message)
                }
            }
        }
    }

    fun updateNotificationPreferences(
        advisories: Boolean,
        announcements: Boolean,
        features: Boolean,
        accountUpdates: Boolean
    ) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null, successMessage = null)
            val dto = NotificationPreferencesUpdateDto(
                advisoriesEnabled = advisories,
                announcementsEnabled = announcements,
                featureUpdatesEnabled = features,
                accountUpdatesEnabled = accountUpdates
            )
            when (val res = gateway.updateNotificationPreferences(dto)) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        preferences = res.data,
                        successMessage = "Email notification preferences updated."
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(isLoading = false, errorMessage = res.message)
                }
            }
        }
    }

    fun clearMessages() {
        _uiState.value = _uiState.value.copy(successMessage = null, errorMessage = null)
    }

    fun resetFlowFlags() {
        _uiState.value = _uiState.value.copy(
            loginOtpVerified = false,
            resetCompleted = false,
            successMessage = null,
            errorMessage = null
        )
    }
}
