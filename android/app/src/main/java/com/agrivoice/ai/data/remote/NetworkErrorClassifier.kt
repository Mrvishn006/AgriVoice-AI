package com.agrivoice.ai.data.remote

import org.json.JSONObject
import retrofit2.HttpException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

enum class NetworkErrorCategory {
    INTERNET_UNAVAILABLE,
    PLACEHOLDER_OR_DEV_URL,
    UNKNOWN_HOST,
    BACKEND_UNREACHABLE,
    TIMEOUT,
    AUTH_EXPIRED,
    RATE_LIMITED,
    VALIDATION_ERROR,
    SERVER_ERROR,
    UNKNOWN
}

data class ClassifiedNetworkError(
    val category: NetworkErrorCategory,
    val userMessage: String,
    val retryable: Boolean
)

object NetworkErrorClassifier {

    fun classify(
        throwable: Throwable?,
        isInternetOnline: Boolean,
        backendUrl: String
    ): ClassifiedNetworkError {
        if (!isInternetOnline) {
            return ClassifiedNetworkError(
                category = NetworkErrorCategory.INTERNET_UNAVAILABLE,
                userMessage = "No internet connection detected. Showing saved offline data where available.",
                retryable = true
            )
        }

        if (backendUrl.contains("api.agrivoice.example.com", ignoreCase = true)) {
            return ClassifiedNetworkError(
                category = NetworkErrorCategory.PLACEHOLDER_OR_DEV_URL,
                userMessage = "Backend URL is still set to placeholder ($backendUrl). Update your server URL in Profile & Settings.",
                retryable = false
            )
        }

        return when (throwable) {
            is HttpException -> classifyHttp(throwable)
            is SocketTimeoutException -> ClassifiedNetworkError(
                category = NetworkErrorCategory.TIMEOUT,
                userMessage = "Request timed out waiting for the AgriVoice server. Check connection speed and tap Retry.",
                retryable = true
            )
            is UnknownHostException -> ClassifiedNetworkError(
                category = NetworkErrorCategory.UNKNOWN_HOST,
                userMessage = "Server host not found for $backendUrl. Check DNS or update Backend Server URL in Profile Settings.",
                retryable = false
            )
            is ConnectException -> ClassifiedNetworkError(
                category = NetworkErrorCategory.BACKEND_UNREACHABLE,
                userMessage = "Cannot reach AgriVoice backend at $backendUrl. Ensure the server is running or update Server URL in Profile Settings.",
                retryable = true
            )
            is IOException -> ClassifiedNetworkError(
                category = NetworkErrorCategory.BACKEND_UNREACHABLE,
                userMessage = "Network connection interrupted reaching $backendUrl (${throwable.message ?: "I/O error"}).",
                retryable = true
            )
            else -> ClassifiedNetworkError(
                category = NetworkErrorCategory.UNKNOWN,
                userMessage = throwable?.message ?: "Unexpected error communicating with AgriVoice server.",
                retryable = true
            )
        }
    }

    private fun classifyHttp(ex: HttpException): ClassifiedNetworkError {
        val code = ex.code()
        val detail = extractFastApiDetail(ex)
        return when (code) {
            401 -> ClassifiedNetworkError(
                category = NetworkErrorCategory.AUTH_EXPIRED,
                userMessage = detail ?: "Session expired or unauthorized (HTTP 401). Please sign in again in Profile Settings.",
                retryable = false
            )
            400, 422 -> ClassifiedNetworkError(
                category = NetworkErrorCategory.VALIDATION_ERROR,
                userMessage = detail ?: "Invalid request input (HTTP $code).",
                retryable = false
            )
            429 -> ClassifiedNetworkError(
                category = NetworkErrorCategory.RATE_LIMITED,
                userMessage = "Too many requests (HTTP 429). Please wait a few seconds and retry.",
                retryable = true
            )
            in 500..599 -> ClassifiedNetworkError(
                category = NetworkErrorCategory.SERVER_ERROR,
                userMessage = detail ?: "AgriVoice server error (HTTP $code). Please retry shortly.",
                retryable = true
            )
            else -> ClassifiedNetworkError(
                category = NetworkErrorCategory.UNKNOWN,
                userMessage = detail ?: "Server returned HTTP $code.",
                retryable = false
            )
        }
    }

    private fun extractFastApiDetail(ex: HttpException): String? {
        return try {
            val raw = ex.response()?.errorBody()?.string()?.takeIf { it.isNotBlank() } ?: return null
            val obj = JSONObject(raw)
            obj.optString("detail").takeIf { it.isNotBlank() }
        } catch (_: Exception) {
            null
        }
    }
}
