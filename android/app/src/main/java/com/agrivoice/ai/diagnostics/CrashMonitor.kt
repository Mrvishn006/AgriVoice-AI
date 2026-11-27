package com.agrivoice.ai.diagnostics

import android.content.Context
import android.os.Build
import android.util.Log
import com.agrivoice.ai.BuildConfig
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.atomic.AtomicInteger

/**
 * Privacy-safe crash and reliability breadcrumb monitor.
 * Records only non-PII diagnostic events (app version, Android SDK, device model, category).
 * Scrubs Bearer tokens, phone numbers, and email addresses before persisting locally.
 */
object CrashMonitor {

    private const val TAG = "CrashMonitor"
    private const val MAX_LINES = 60
    private val inMemoryFailures = AtomicInteger(0)

    @Volatile
    private var logFile: File? = null

    fun install(context: Context) {
        val dir = context.applicationContext.filesDir
        logFile = File(dir, "diag_breadcrumbs.log")
        val existingLines = runCatching {
            logFile?.takeIf { it.exists() }?.readLines()?.size ?: 0
        }.getOrDefault(0)
        inMemoryFailures.set(existingLines)

        val previousHandler = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
            try {
                recordBreadcrumb(
                    category = "UNCAUGHT_EXCEPTION",
                    source = thread.name,
                    detail = "${throwable.javaClass.simpleName}: ${throwable.message.orEmpty()}"
                )
            } catch (_: Throwable) {
                // Avoid secondary crash in exception handler
            }
            previousHandler?.uncaughtException(thread, throwable)
        }
    }

    fun deviceSummary(): String =
        "${Build.MANUFACTURER} ${Build.MODEL} (Android ${Build.VERSION.RELEASE}, API ${Build.VERSION.SDK_INT})"

    fun recentFailureCount(): Int = inMemoryFailures.get()

    internal fun scrubSensitiveData(raw: String): String {
        return raw
            .replace(Regex("Bearer\\s+[A-Za-z0-9._\\-]+", RegexOption.IGNORE_CASE), "Bearer [REDACTED]")
            .replace(Regex("[A-Za-z0-9._%+\\-]+@[A-Za-z0-9.\\-]+\\.[A-Za-z]{2,}"), "[EMAIL_REDACTED]")
            .replace(Regex("\\b\\d{10,13}\\b"), "[PHONE_REDACTED]")
            .take(180)
    }

    fun recordBreadcrumb(category: String, source: String, detail: String) {
        inMemoryFailures.incrementAndGet()
        val safeDetail = scrubSensitiveData(detail)
        val safeSource = scrubSensitiveData(source)
        val ts = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US).format(Date())
        val line = "$ts | $category | v${BuildConfig.VERSION_NAME} | API ${Build.VERSION.SDK_INT} | $safeSource | $safeDetail"
        try {
            val file = logFile ?: return
            synchronized(this) {
                val lines = if (file.exists()) file.readLines().toMutableList() else mutableListOf()
                lines.add(line)
                if (lines.size > MAX_LINES) {
                    val trimmed = lines.takeLast(MAX_LINES)
                    file.writeText(trimmed.joinToString("\n") + "\n")
                } else {
                    file.appendText(line + "\n")
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "Unable to persist diagnostic breadcrumb", e)
        }
    }
}
