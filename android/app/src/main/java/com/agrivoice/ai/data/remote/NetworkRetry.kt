package com.agrivoice.ai.data.remote

import android.util.Log
import com.agrivoice.ai.diagnostics.CrashMonitor
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import retrofit2.HttpException
import java.io.IOException
import kotlin.math.min
import kotlin.random.Random

internal fun parseRetryAfterMillis(headerValue: String?, maxClampMs: Long = 15_000L): Long? {
    val clean = headerValue?.trim()?.takeIf { it.isNotEmpty() } ?: return null
    val seconds = clean.toLongOrNull() ?: return null
    if (seconds <= 0L) return null
    return min(maxClampMs, seconds * 1000L)
}

/**
 * Retries transient network / 5xx / 429 failures using exponential backoff with jitter
 * and honors HTTP Retry-After headers when present.
 * Never retries 4xx client errors (400/401/403/404/422) and propagates CancellationException.
 */
suspend fun <T> withExponentialBackoff(
    tag: String = "NetworkRetry",
    maxRetries: Int = 2,
    baseDelayMs: Long = 400L,
    maxDelayMs: Long = 3000L,
    block: suspend () -> T
): T {
    var attempt = 0
    while (true) {
        try {
            return block()
        } catch (ce: CancellationException) {
            throw ce
        } catch (httpEx: HttpException) {
            val code = httpEx.code()
            val retryable = (code == 429 || code in 500..599)
            if (!retryable || attempt >= maxRetries) {
                CrashMonitor.recordBreadcrumb("API_ERROR", tag, "HTTP $code failed (attempt=${attempt + 1})")
                throw httpEx
            }
            val retryAfterMs = parseRetryAfterMillis(httpEx.response()?.headers()?.get("Retry-After"))
            val exp = baseDelayMs * (1L shl attempt)
            val jitter = Random.nextLong(0L, 200L)
            val waitMs = retryAfterMs ?: min(maxDelayMs, exp + jitter)
            Log.w(tag, "HTTP $code on attempt ${attempt + 1}; retrying in ${waitMs}ms")
            delay(waitMs)
            attempt++
        } catch (ioEx: IOException) {
            if (attempt >= maxRetries) {
                CrashMonitor.recordBreadcrumb("NETWORK_FAILURE", tag, ioEx.javaClass.simpleName)
                throw ioEx
            }
            val exp = baseDelayMs * (1L shl attempt)
            val jitter = Random.nextLong(0L, 200L)
            val waitMs = min(maxDelayMs, exp + jitter)
            Log.w(tag, "IO error on attempt ${attempt + 1}; retrying in ${waitMs}ms: ${ioEx.message}")
            delay(waitMs)
            attempt++
        }
    }
}
