package com.agrivoice.ai.data.repository

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.SystemClock
import android.util.Log
import androidx.core.content.ContextCompat
import com.agrivoice.ai.data.local.UserPreferencesStore
import com.agrivoice.ai.data.remote.ApiClientProvider
import com.agrivoice.ai.data.remote.ConnectivityObserver
import com.agrivoice.ai.data.remote.ReadinessResponseDto
import com.agrivoice.ai.diagnostics.CrashMonitor
import com.agrivoice.ai.ml.OfflineCropDoctorGateway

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
    val recentFailureCount: Int = 0,
    val onnxModelStatus: String = "Checking...",
    val permissionsSummary: String = ""
)

interface DiagnosticsGateway {
    suspend fun runDiagnostics(): DiagnosticsSnapshot
}

class DiagnosticsRepository(
    private val apiProvider: ApiClientProvider,
    private val prefsStore: UserPreferencesStore,
    private val connectivityObserver: ConnectivityObserver,
    private val offlineClassifier: OfflineCropDoctorGateway? = null,
    private val appContext: Context? = null
) : DiagnosticsGateway {
    companion object {
        private const val TAG = "DiagnosticsRepository"
    }

    private fun buildModelStatusSummary(): String {
        val st = offlineClassifier?.getStatus() ?: return "Offline model gateway unavailable"
        return if (st.modelLoaded) {
            val lat = st.lastInferenceMs?.let { ", last ${"%.1f".format(it)} ms" }.orEmpty()
            "Ready (${st.numClasses} classes, v${st.version}$lat)"
        } else {
            "Not loaded (${st.loadError ?: "assets missing"})"
        }
    }

    private fun buildPermissionSummary(): String {
        val ctx = appContext ?: return "Unknown"
        fun has(p: String) = ContextCompat.checkSelfPermission(ctx, p) == PackageManager.PERMISSION_GRANTED
        val mic = if (has(Manifest.permission.RECORD_AUDIO)) "Mic:OK" else "Mic:Denied"
        val cam = if (has(Manifest.permission.CAMERA)) "Cam:OK" else "Cam:Denied"
        val loc = if (has(Manifest.permission.ACCESS_FINE_LOCATION) || has(Manifest.permission.ACCESS_COARSE_LOCATION)) "GPS:OK" else "GPS:Denied"
        return "$mic | $cam | $loc"
    }

    override suspend fun runDiagnostics(): DiagnosticsSnapshot {
        val snap = prefsStore.getSnapshot()
        val internetOnline = connectivityObserver.isOnline.value
        val modelStatus = buildModelStatusSummary()
        val permStatus = buildPermissionSummary()
        val isLocalServer = snap.backendBaseUrl.contains("10.0.2.2") ||
            snap.backendBaseUrl.contains("127.0.0.1") ||
            snap.backendBaseUrl.contains("localhost") ||
            snap.backendBaseUrl.contains("192.168.")

        if (!internetOnline && !isLocalServer) {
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
                errorDetail = "Device reports no validated internet connection.",
                deviceSummary = CrashMonitor.deviceSummary(),
                recentFailureCount = CrashMonitor.recentFailureCount(),
                onnxModelStatus = modelStatus,
                permissionsSummary = permStatus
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
                    recentFailureCount = CrashMonitor.recentFailureCount(),
                    onnxModelStatus = modelStatus,
                    permissionsSummary = permStatus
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
                    recentFailureCount = CrashMonitor.recentFailureCount(),
                    onnxModelStatus = modelStatus,
                    permissionsSummary = permStatus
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
                recentFailureCount = CrashMonitor.recentFailureCount(),
                onnxModelStatus = modelStatus,
                permissionsSummary = permStatus
            )
        }
    }
}
