package com.agrivoice.ai

import com.agrivoice.ai.data.remote.ApiClientProvider
import com.agrivoice.ai.data.remote.parseRetryAfterMillis
import com.agrivoice.ai.data.remote.withExponentialBackoff
import com.agrivoice.ai.diagnostics.CrashMonitor
import kotlinx.coroutines.test.runTest
import okhttp3.Headers
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response

class NetworkRetryAndCrashMonitorTest {

    private fun httpException(code: Int, retryAfter: String? = null): HttpException {
        val headersBuilder = Headers.Builder()
        if (retryAfter != null) headersBuilder.add("Retry-After", retryAfter)
        val resp = Response.error<String>(
            code,
            "{}".toResponseBody("application/json".toMediaType())
        )
        val raw = okhttp3.Response.Builder()
            .code(code)
            .message("Error")
            .protocol(okhttp3.Protocol.HTTP_1_1)
            .request(okhttp3.Request.Builder().url("https://api.agrivoice.example.com/test").build())
            .headers(headersBuilder.build())
            .body("{}".toResponseBody("application/json".toMediaType()))
            .build()
        return HttpException(Response.error<String>(resp.errorBody()!!, raw))
    }

    @Test
    fun parseRetryAfterClampsAndValidates() {
        assertEquals(2000L, parseRetryAfterMillis("2"))
        assertEquals(15_000L, parseRetryAfterMillis("120"))
        assertNull(parseRetryAfterMillis("0"))
        assertNull(parseRetryAfterMillis("invalid-date"))
        assertNull(parseRetryAfterMillis(null))
    }

    @Test
    fun backoffRetries503And429ButNeverRetries401() = runTest {
        var transientAttempts = 0
        val ok = withExponentialBackoff(tag = "Test", maxRetries = 2, baseDelayMs = 1L, maxDelayMs = 5L) {
            transientAttempts++
            if (transientAttempts < 2) throw httpException(503)
            "recovered"
        }
        assertEquals("recovered", ok)
        assertEquals(2, transientAttempts)

        var authAttempts = 0
        var authThrown = false
        try {
            withExponentialBackoff(tag = "TestAuth", maxRetries = 2, baseDelayMs = 1L, maxDelayMs = 5L) {
                authAttempts++
                throw httpException(401)
            }
        } catch (ex: HttpException) {
            authThrown = (ex.code() == 401)
        }
        assertTrue(authThrown)
        assertEquals(1, authAttempts)
    }

    @Test
    fun releaseRequiresHttpsAndBlocksPlaceholderUrls() {
        assertTrue(ApiClientProvider.isAllowedEndpointUrl("https://api.my-farm-domain.in/", isDebugBuild = false))
        assertFalse(ApiClientProvider.isAllowedEndpointUrl("http://10.0.2.2:8000/", isDebugBuild = false))
        assertTrue(ApiClientProvider.isAllowedEndpointUrl("http://10.0.2.2:8000/", isDebugBuild = true))
        assertTrue(ApiClientProvider.isPlaceholderBackendUrl("https://api.agrivoice.example.com/"))
        assertFalse(ApiClientProvider.isPlaceholderBackendUrl("https://api.my-farm-domain.in/"))
    }

    @Test
    fun crashMonitorScrubsTokensPhonesAndEmails() {
        val raw = "Auth failed for Bearer eyJhbGciOi.payload.sig phone 9876543210 email farmer@example.com"
        val cleaned = CrashMonitor.scrubSensitiveData(raw)
        assertFalse(cleaned.contains("eyJhbGciOi"))
        assertFalse(cleaned.contains("9876543210"))
        assertFalse(cleaned.contains("farmer@example.com"))
        assertTrue(cleaned.contains("[REDACTED]"))
        assertTrue(cleaned.contains("[PHONE_REDACTED]"))
        assertTrue(cleaned.contains("[EMAIL_REDACTED]"))
    }
}
