package com.agrivoice.ai

import com.agrivoice.ai.data.remote.AuthResponseDto
import com.agrivoice.ai.data.remote.EmailActionResponseDto
import com.agrivoice.ai.data.remote.EmailStatusResponseDto
import com.agrivoice.ai.data.remote.NotificationPreferencesDto
import com.agrivoice.ai.data.remote.NotificationPreferencesUpdateDto
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.EmailGateway
import com.agrivoice.ai.ui.viewmodel.EmailViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class EmailViewModelTest {

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    private class FakeEmailGateway(var failVerify: Boolean = false) : EmailGateway {
        override suspend fun getEmailStatus(): DataOutcome<EmailStatusResponseDto> =
            DataOutcome.Success(EmailStatusResponseDto("farmer@example.com", false, true))

        override suspend fun requestVerificationOtp(email: String?): DataOutcome<EmailActionResponseDto> =
            DataOutcome.Success(
                EmailActionResponseDto(
                    status = "queued",
                    message = "Verification code queued.",
                    cooldownSeconds = 3,
                    expiryMinutes = 5,
                    emailVerified = false
                )
            )

        override suspend fun resendVerificationOtp(email: String?): DataOutcome<EmailActionResponseDto> =
            requestVerificationOtp(email)

        override suspend fun verifyEmailOtp(email: String?, otpCode: String): DataOutcome<EmailActionResponseDto> {
            if (failVerify) return DataOutcome.Failure("Incorrect OTP code.")
            return DataOutcome.Success(
                EmailActionResponseDto(status = "verified", message = "Verified!", emailVerified = true)
            )
        }

        override suspend fun requestLoginOtp(email: String): DataOutcome<EmailActionResponseDto> =
            DataOutcome.Success(EmailActionResponseDto(status = "accepted", message = "Sent", cooldownSeconds = 2))

        override suspend fun verifyLoginOtp(email: String, otpCode: String): DataOutcome<AuthResponseDto> =
            DataOutcome.Success(
                AuthResponseDto("jwt-token", "bearer", 1L, "Ramesh", "te", email, true)
            )

        override suspend fun requestPasswordReset(email: String): DataOutcome<EmailActionResponseDto> =
            DataOutcome.Success(EmailActionResponseDto(status = "accepted", message = "Reset instructions sent."))

        override suspend fun confirmPasswordReset(
            email: String,
            resetToken: String,
            newPin: String
        ): DataOutcome<EmailActionResponseDto> =
            DataOutcome.Success(EmailActionResponseDto(status = "reset_complete", message = "PIN updated."))

        override suspend fun getNotificationPreferences(): DataOutcome<NotificationPreferencesDto> =
            DataOutcome.Success(NotificationPreferencesDto(true, true, true, true, true))

        override suspend fun updateNotificationPreferences(
            update: NotificationPreferencesUpdateDto
        ): DataOutcome<NotificationPreferencesDto> =
            DataOutcome.Success(
                NotificationPreferencesDto(
                    advisoriesEnabled = update.advisoriesEnabled ?: true,
                    announcementsEnabled = update.announcementsEnabled ?: true,
                    featureUpdatesEnabled = update.featureUpdatesEnabled ?: true,
                    accountUpdatesEnabled = update.accountUpdatesEnabled ?: true,
                    securityAlertsEnabled = true
                )
            )
    }

    @Test
    fun verificationOtpFlowUpdatesStatusAndCooldown() = runTest {
        val vm = EmailViewModel(FakeEmailGateway())

        vm.requestVerificationOtp("farmer@example.com")
        runCurrent()
        assertTrue(vm.uiState.value.otpSent)
        assertTrue(vm.uiState.value.resendCooldownSeconds > 0)

        // Advance past 3s cooldown
        advanceTimeBy(4000L)
        runCurrent()
        assertEquals(0, vm.uiState.value.resendCooldownSeconds)

        // Short OTP rejected locally
        vm.verifyEmailOtp("farmer@example.com", "12")
        assertNotNull(vm.uiState.value.errorMessage)

        // Valid 6-digit OTP verifies email
        vm.verifyEmailOtp("farmer@example.com", "123456")
        advanceUntilIdle()
        assertTrue(vm.uiState.value.emailVerified)
    }

    @Test
    fun notificationPreferencesPreserveMandatorySecurityAlerts() = runTest {
        val vm = EmailViewModel(FakeEmailGateway())
        vm.updateNotificationPreferences(
            advisories = false,
            announcements = false,
            features = true,
            accountUpdates = false
        )
        advanceUntilIdle()
        assertFalse(vm.uiState.value.preferences.advisoriesEnabled)
        assertTrue(vm.uiState.value.preferences.securityAlertsEnabled)
    }
}
