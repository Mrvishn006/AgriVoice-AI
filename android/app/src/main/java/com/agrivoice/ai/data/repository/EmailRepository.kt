package com.agrivoice.ai.data.repository

import android.util.Log
import com.agrivoice.ai.data.local.UserPreferencesStore
import com.agrivoice.ai.data.remote.ApiClientProvider
import com.agrivoice.ai.data.remote.AuthResponseDto
import com.agrivoice.ai.data.remote.EmailActionResponseDto
import com.agrivoice.ai.data.remote.EmailStatusResponseDto
import com.agrivoice.ai.data.remote.EmailVerificationRequestDto
import com.agrivoice.ai.data.remote.EmailVerificationVerifyDto
import com.agrivoice.ai.data.remote.LoginOtpRequestDto
import com.agrivoice.ai.data.remote.LoginOtpVerifyDto
import com.agrivoice.ai.data.remote.NotificationPreferencesDto
import com.agrivoice.ai.data.remote.NotificationPreferencesUpdateDto
import com.agrivoice.ai.data.remote.PasswordResetConfirmDto
import com.agrivoice.ai.data.remote.PasswordResetRequestDto
import com.google.gson.Gson
import retrofit2.HttpException

interface EmailGateway {
    suspend fun getEmailStatus(): DataOutcome<EmailStatusResponseDto>
    suspend fun requestVerificationOtp(email: String?): DataOutcome<EmailActionResponseDto>
    suspend fun resendVerificationOtp(email: String?): DataOutcome<EmailActionResponseDto>
    suspend fun verifyEmailOtp(email: String?, otpCode: String): DataOutcome<EmailActionResponseDto>
    suspend fun requestLoginOtp(email: String): DataOutcome<EmailActionResponseDto>
    suspend fun verifyLoginOtp(email: String, otpCode: String): DataOutcome<AuthResponseDto>
    suspend fun requestPasswordReset(email: String): DataOutcome<EmailActionResponseDto>
    suspend fun confirmPasswordReset(email: String, resetToken: String, newPin: String): DataOutcome<EmailActionResponseDto>
    suspend fun getNotificationPreferences(): DataOutcome<NotificationPreferencesDto>
    suspend fun updateNotificationPreferences(update: NotificationPreferencesUpdateDto): DataOutcome<NotificationPreferencesDto>
}

class EmailRepository(
    private val apiProvider: ApiClientProvider,
    private val prefsStore: UserPreferencesStore,
    private val authGateway: AuthGateway,
    private val gson: Gson = Gson()
) : EmailGateway {

    private data class ErrorBody(val detail: String? = null)

    private fun parseHttpError(ex: HttpException): String {
        return try {
            val raw = ex.response()?.errorBody()?.string()
            val parsed = if (!raw.isNullOrBlank()) gson.fromJson(raw, ErrorBody::class.java) else null
            parsed?.detail ?: "Request failed (${ex.code()})."
        } catch (e: Exception) {
            Log.w("EmailRepository", "Failed to parse HTTP error body (${ex.code()})", e)
            "Request failed (${ex.code()})."
        }
    }

    override suspend fun getEmailStatus(): DataOutcome<EmailStatusResponseDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) return DataOutcome.Failure("Offline")
            val res = apiProvider.service().getEmailStatus()
            prefsStore.saveEmailStatus(res.email.orEmpty(), res.emailVerified)
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to fetch email status.")
        }
    }

    override suspend fun requestVerificationOtp(email: String?): DataOutcome<EmailActionResponseDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) return DataOutcome.Failure("Connect to server to request verification.")
            val clean = email?.trim()?.takeIf { it.isNotEmpty() }
            val res = apiProvider.service().requestEmailVerification(EmailVerificationRequestDto(clean))
            if (clean != null) {
                prefsStore.saveEmailStatus(clean, res.emailVerified ?: false)
            }
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Network error while requesting OTP.")
        }
    }

    override suspend fun resendVerificationOtp(email: String?): DataOutcome<EmailActionResponseDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) return DataOutcome.Failure("Connect to server to resend OTP.")
            val clean = email?.trim()?.takeIf { it.isNotEmpty() }
            val res = apiProvider.service().resendEmailVerification(EmailVerificationRequestDto(clean))
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Network error while resending OTP.")
        }
    }

    override suspend fun verifyEmailOtp(email: String?, otpCode: String): DataOutcome<EmailActionResponseDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) return DataOutcome.Failure("Connect to server to verify OTP.")
            val cleanEmail = email?.trim()?.takeIf { it.isNotEmpty() }
            val res = apiProvider.service().verifyEmailOtp(EmailVerificationVerifyDto(cleanEmail, otpCode.trim()))
            if (res.emailVerified == true) {
                val savedEmail = cleanEmail ?: prefsStore.getSnapshot().email
                prefsStore.saveEmailStatus(savedEmail, true)
            }
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to verify OTP.")
        }
    }

    override suspend fun requestLoginOtp(email: String): DataOutcome<EmailActionResponseDto> {
        return try {
            val res = apiProvider.service().requestLoginOtp(LoginOtpRequestDto(email.trim()))
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to request login OTP.")
        }
    }

    override suspend fun verifyLoginOtp(email: String, otpCode: String): DataOutcome<AuthResponseDto> {
        return try {
            val res = apiProvider.service().verifyLoginOtp(LoginOtpVerifyDto(email.trim(), otpCode.trim()))
            prefsStore.saveAuthSession(
                token = res.accessToken,
                userId = res.userId,
                fullName = res.fullName,
                phone = prefsStore.getSnapshot().phoneNumber,
                language = res.preferredLanguage,
                email = res.email ?: email.trim(),
                emailVerified = res.emailVerified
            )
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to verify login OTP.")
        }
    }

    override suspend fun requestPasswordReset(email: String): DataOutcome<EmailActionResponseDto> {
        return try {
            val res = apiProvider.service().requestPasswordReset(PasswordResetRequestDto(email.trim()))
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to request password reset.")
        }
    }

    override suspend fun confirmPasswordReset(
        email: String,
        resetToken: String,
        newPin: String
    ): DataOutcome<EmailActionResponseDto> {
        return try {
            val res = apiProvider.service().confirmPasswordReset(
                PasswordResetConfirmDto(email.trim(), resetToken.trim(), newPin.trim())
            )
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to reset PIN.")
        }
    }

    override suspend fun getNotificationPreferences(): DataOutcome<NotificationPreferencesDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) return DataOutcome.Failure("Offline")
            val res = apiProvider.service().getNotificationPreferences()
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to load notification preferences.")
        }
    }

    override suspend fun updateNotificationPreferences(
        update: NotificationPreferencesUpdateDto
    ): DataOutcome<NotificationPreferencesDto> {
        return try {
            if (!authGateway.ensureAuthenticated()) return DataOutcome.Failure("Connect to server to save preferences.")
            val res = apiProvider.service().updateNotificationPreferences(update)
            DataOutcome.Success(res)
        } catch (e: HttpException) {
            DataOutcome.Failure(parseHttpError(e))
        } catch (e: Exception) {
            DataOutcome.Failure(e.message ?: "Unable to update notification preferences.")
        }
    }
}
