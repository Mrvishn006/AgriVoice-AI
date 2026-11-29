package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Error
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.BuildConfig
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.ErrorRed
import com.agrivoice.ai.ui.theme.HarvestAmber
import com.agrivoice.ai.ui.viewmodel.DiagnosticsUiState
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

private enum class DiagHealth { OK, WARN, FAIL }

@Composable
fun DiagnosticsScreen(
    uiState: DiagnosticsUiState,
    onRefresh: () -> Unit,
    onBack: () -> Unit
) {
    LaunchedEffect(Unit) {
        onRefresh()
    }

    Scaffold(
        topBar = {
            AgriTopBar(
                title = "Connection & Service Diagnostics",
                onBack = onBack,
                actions = {
                    IconButton(onClick = onRefresh) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh Diagnostics", tint = Color.White)
                    }
                }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (uiState.isChecking) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    CircularProgressIndicator(strokeWidth = 2.dp)
                    Text("Running real-time dependency checks...")
                }
            }

            val s = uiState.snapshot
            if (s != null) {
                if (s.backendUrl.contains("10.0.2.2") || s.backendUrl.contains("localhost") || s.backendUrl.contains("127.0.0.1")) {
                    StatusBanner(
                        text = "Development Server URL active (${s.backendUrl}). For physical phones or production, configure a reachable LAN/HTTPS server URL in Profile & Settings.",
                        isWarning = true
                    )
                }
                s.errorDetail?.let { err ->
                    StatusBanner(text = err, isError = true)
                }

                AgriSectionCard {
                    DiagRow(
                        label = "1. Internet Connection",
                        value = if (s.isInternetConnected) "Connected" else "Offline",
                        health = if (s.isInternetConnected) DiagHealth.OK else DiagHealth.FAIL
                    )
                    DiagRow(
                        label = "2. Backend Connection",
                        value = if (s.isBackendReachable) "Reachable (${s.backendUrl})" else "Unreachable (${s.backendUrl})",
                        health = if (s.isBackendReachable) DiagHealth.OK else DiagHealth.FAIL
                    )
                    DiagRow(
                        label = "3. Database Status",
                        value = s.databaseStatus,
                        health = if (s.databaseStatus == "ok") DiagHealth.OK else DiagHealth.FAIL
                    )
                    DiagRow(
                        label = "4. AI Service Status",
                        value = s.aiServiceStatus,
                        health = when {
                            s.aiServiceStatus.startsWith("configured:") -> DiagHealth.OK
                            s.aiServiceStatus.startsWith("fallback") -> DiagHealth.WARN
                            else -> DiagHealth.FAIL
                        }
                    )
                    DiagRow(
                        label = "5. Weather Service (Open-Meteo)",
                        value = s.weatherServiceStatus,
                        health = if (s.weatherServiceStatus == "reachable") DiagHealth.OK else DiagHealth.WARN
                    )
                    DiagRow(
                        label = "6. Market Data Service",
                        value = s.marketServiceStatus,
                        health = when (s.marketServiceStatus) {
                            "live_agmarknet" -> DiagHealth.OK
                            "demo_reference_only" -> DiagHealth.WARN
                            else -> DiagHealth.FAIL
                        }
                    )
                    DiagRow(
                        label = "7. Auth Session",
                        value = if (s.authTokenValid) "Valid JWT" else "Unauthenticated / Expired",
                        health = if (s.authTokenValid) DiagHealth.OK else DiagHealth.WARN
                    )
                    val syncText = if (s.lastSyncEpochMs > 0L) {
                        SimpleDateFormat("dd MMM yyyy, HH:mm:ss", Locale.getDefault()).format(Date(s.lastSyncEpochMs))
                    } else {
                        "No sync recorded yet"
                    }
                    DiagRow(
                        label = "8. Last Successful Sync",
                        value = syncText,
                        health = if (s.lastSyncEpochMs > 0L) DiagHealth.OK else DiagHealth.WARN
                    )
                    DiagRow(
                        label = "9. API Response Time",
                        value = s.backendResponseTimeMs?.let { "${it} ms" } ?: "N/A",
                        health = when {
                            s.backendResponseTimeMs == null -> DiagHealth.FAIL
                            s.backendResponseTimeMs < 1200L -> DiagHealth.OK
                            else -> DiagHealth.WARN
                        }
                    )
                    DiagRow(
                        label = "10. Application Version",
                        value = "v${BuildConfig.VERSION_NAME} (${BuildConfig.BUILD_TYPE})",
                        health = DiagHealth.OK
                    )
                    if (s.deviceSummary.isNotBlank()) {
                        DiagRow(
                            label = "11. Device & Android OS",
                            value = s.deviceSummary,
                            health = DiagHealth.OK
                        )
                    }
                    DiagRow(
                        label = "12. Recorded Failure Breadcrumbs",
                        value = "${s.recentFailureCount} non-PII diagnostic event(s) stored locally",
                        health = if (s.recentFailureCount == 0) DiagHealth.OK else DiagHealth.WARN
                    )
                    DiagRow(
                        label = "13. On-Device ONNX Model",
                        value = s.onnxModelStatus,
                        health = if (s.onnxModelStatus.startsWith("Ready")) DiagHealth.OK else DiagHealth.WARN
                    )
                    if (s.permissionsSummary.isNotBlank()) {
                        DiagRow(
                            label = "14. Device Permissions",
                            value = s.permissionsSummary,
                            health = DiagHealth.OK
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(6.dp))
            Button(
                onClick = onRefresh,
                enabled = !uiState.isChecking,
                colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                modifier = Modifier.fillMaxWidth().height(50.dp)
            ) {
                Text("Run Live Diagnostics Again")
            }
        }
    }
}

@Composable
private fun DiagRow(
    label: String,
    value: String,
    health: DiagHealth
) {
    val (icon, color) = when (health) {
        DiagHealth.OK -> Icons.Default.CheckCircle to AgriGreenPrimary
        DiagHealth.WARN -> Icons.Default.Warning to HarvestAmber
        DiagHealth.FAIL -> Icons.Default.Error to ErrorRed
    }
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 8.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
            Text(label, fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.bodyMedium)
            Text(value, style = MaterialTheme.typography.bodySmall)
        }
        Icon(icon, contentDescription = health.name, tint = color)
    }
}
