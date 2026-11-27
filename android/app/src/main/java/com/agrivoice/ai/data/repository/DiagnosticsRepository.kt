package com.agrivoice.ai.data.repository

import android.os.SystemClock
import android.util.Log
import com.agrivoice.ai.data.local.UserPreferencesStore
import com.agrivoice.ai.data.remote.ApiClientProvider
import com.agrivoice.ai.data.remote.ConnectivityObserver
import com.agrivoice.ai.data.remote.ReadinessResponseDto
import com.agrivoice.ai.diagnostics.CrashMonitor

data class DiagnosticsSnapshot(
    val isInternetConnected: Boolean,
    val isBackendReachable: Boolean,
    val backendResponseTimeMs: Long?,
    val databaseStatus: String,
    val aiServiceStatus: String,
    val weatherServiceStatus: String,
    val marketServiceStatus: String,
    val emailServiceStatus: String,
    val authTokenValid: Boolean,
    val lastSyncEpochMs: Long,
    val backendUrl: String,
    val errorDetail: String? = null,
    val deviceSummary: String = "",
    val recentFailureCount: Int = 0
)

interface DiagnosticsGateway {
    suspend fun runDiagnostics(): DiagnosticsSnapshot
}

class DiagnosticsRepository(
    private val apiProvider: ApiClientProvider,
    private val prefsStore: UserPreferencesStore,
    private val connectivityObserver: ConnectivityObserver
) : DiagnosticsGateway {
    companion object {
        private const val TAG = "DiagnosticsRepository"
    }

    override suspend fun runDiagnostics(): DiagnosticsSnapshot {
        val snap = prefsStore.getSnapshot()
        val internetOnline = connectivityObserver.isOnline.value

        if (!internetOnline && !snap.backendBaseUrl.contains("10.0.2.2")) {
            return DiagnosticsSnapshot(
                isInternetConnected = false,
                isBackendReachable = false,
                backendResponseTimeMs = null,
                databaseStatus = "Unavailable (No Internet)",
                aiServiceStatus = "Unavailable (No Internet)",
                weatherServiceStatus = "Unavailable (No Internet)",
                marketServiceStatus = "Unavailable (No Internet)",
                emailServiceStatus = "Unavailable (No Internet)",
                authTokenValid = snap.authToken.isNotBlank(),
                lastSyncEpochMs = snap.lastSyncEpochMs,
                backendUrl = snap.backendBaseUrl,
                errorDetail = "Device reports no active internet connection.",
                deviceSummary = CrashMonitor.deviceSummary(),
                recentFailureCount = CrashMonitor.recentFailureCount()
            )
        }

        val startMs = SystemClock.elapsedRealtime()
        return try {
            val api = apiProvider.service()
            val readyResp = api.readinessCheck()
            val latency = SystemClock.elapsedRealtime() - startMs
            val body: ReadinessResponseDto? = readyResp.body()

            val authOk = if (snap.authToken.isNotBlank()) {
                try {
                    api.getMyProfile()
                    true
                } catch (e: Exception) {
                    Log.w(TAG, "Auth token validation check failed", e)
                    false
                }
            } else {
                false
            }

            if (body != null) {
                DiagnosticsSnapshot(
                    isInternetConnected = internetOnline,
                    isBackendReachable = readyResp.isSuccessful,
                    backendResponseTimeMs = latency,
                    databaseStatus = body.checks.database,
                    aiServiceStatus = body.checks.aiProvider,
                    weatherServiceStatus = body.checks.weatherProvider,
                    marketServiceStatus = body.checks.marketProvider,
                    emailServiceStatus = body.checks.emailProvider,
                    authTokenValid = authOk,
                    lastSyncEpochMs = snap.lastSyncEpochMs,
                    backendUrl = snap.backendBaseUrl,
                    errorDetail = if (readyResp.isSuccessful) null else "Backend reported status: ${body.status}",
                    deviceSummary = CrashMonitor.deviceSummary(),
                    recentFailureCount = CrashMonitor.recentFailureCount()
                )
            } else {
                DiagnosticsSnapshot(
                    isInternetConnected = internetOnline,
                    isBackendReachable = false,
                    backendResponseTimeMs = latency,
                    databaseStatus = "Unknown (HTTP ${readyResp.code()})",
                    aiServiceStatus = "Unknown",
                    weatherServiceStatus = "Unknown",
                    marketServiceStatus = "Unknown",
                    emailServiceStatus = "Unknown",
                    authTokenValid = authOk,
                    lastSyncEpochMs = snap.lastSyncEpochMs,
                    backendUrl = snap.backendBaseUrl,
                    errorDetail = "Backend returned HTTP ${readyResp.code()}",
                    deviceSummary = CrashMonitor.deviceSummary(),
                    recentFailureCount = CrashMonitor.recentFailureCount()
                )
            }
        } catch (e: Exception) {
            Log.w(TAG, "Diagnostics readiness check failed", e)
            CrashMonitor.recordBreadcrumb("NETWORK_FAILURE", TAG, e.javaClass.simpleName)
            DiagnosticsSnapshot(
                isInternetConnected = internetOnline,
                isBackendReachable = false,
                backendResponseTimeMs = null,
                databaseStatus = "Unreachable",
                aiServiceStatus = "Unreachable",
                weatherServiceStatus = "Unreachable",
                marketServiceStatus = "Unreachable",
                emailServiceStatus = "Unreachable",
                authTokenValid = false,
                lastSyncEpochMs = snap.lastSyncEpochMs,
                backendUrl = snap.backendBaseUrl,
                errorDetail = e.message ?: "Unable to connect to backend server.",
                deviceSummary = CrashMonitor.deviceSummary(),
                recentFailureCount = CrashMonitor.recentFailureCount()
            )
        }
    }
}
