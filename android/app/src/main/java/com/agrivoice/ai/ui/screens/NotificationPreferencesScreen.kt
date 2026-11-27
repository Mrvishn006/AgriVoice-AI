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
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.ui.viewmodel.EmailUiState

@Composable
fun NotificationPreferencesScreen(
    uiState: EmailUiState,
    onLoadPreferences: () -> Unit,
    onSavePreferences: (advisories: Boolean, announcements: Boolean, features: Boolean, accountUpdates: Boolean) -> Unit,
    onClearMessages: () -> Unit,
    onBack: () -> Unit
) {
    var advisories by remember(uiState.preferences) { mutableStateOf(uiState.preferences.advisoriesEnabled) }
    var announcements by remember(uiState.preferences) { mutableStateOf(uiState.preferences.announcementsEnabled) }
    var features by remember(uiState.preferences) { mutableStateOf(uiState.preferences.featureUpdatesEnabled) }
    var accountUpdates by remember(uiState.preferences) { mutableStateOf(uiState.preferences.accountUpdatesEnabled) }

    LaunchedEffect(Unit) {
        onClearMessages()
        onLoadPreferences()
    }

    Scaffold(
        topBar = { AgriTopBar(title = "Email Notification Preferences", onBack = onBack) }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (uiState.isLoading) CircularProgressIndicator()
            uiState.successMessage?.let { StatusBanner(text = it) }
            uiState.errorMessage?.let { StatusBanner(text = it, isError = true) }

            AgriSectionCard(containerColor = MaterialTheme.colorScheme.primaryContainer) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("Security & Account Alerts", fontWeight = FontWeight.Bold)
                        Text(
                            "New logins, PIN resets, and email changes are always enabled to keep your account safe.",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                    Switch(checked = true, onCheckedChange = null, enabled = false)
                }
            }

            AgriSectionCard {
                Text("Optional Email Categories", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(10.dp))

                PreferenceToggleRow(
                    title = "Agricultural Advisories",
                    subtitle = "Seasonal weather warnings, pest alerts, and crop tips",
                    checked = advisories,
                    onCheckedChange = { advisories = it }
                )
                PreferenceToggleRow(
                    title = "App Announcements",
                    subtitle = "Important AgriVoice AI service notices",
                    checked = announcements,
                    onCheckedChange = { announcements = it }
                )
                PreferenceToggleRow(
                    title = "New Feature Updates",
                    subtitle = "New language support and Crop Doctor enhancements",
                    checked = features,
                    onCheckedChange = { features = it }
                )
                PreferenceToggleRow(
                    title = "Account & Service Updates",
                    subtitle = "Non-security account summaries and service reminders",
                    checked = accountUpdates,
                    onCheckedChange = { accountUpdates = it }
                )

                Spacer(modifier = Modifier.height(12.dp))
                Button(
                    onClick = { onSavePreferences(advisories, announcements, features, accountUpdates) },
                    enabled = !uiState.isLoading,
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth().height(48.dp)
                ) {
                    Text("Save Email Preferences")
                }
            }
        }
    }
}

@Composable
private fun PreferenceToggleRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 6.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
            Text(title, fontWeight = FontWeight.SemiBold)
            Text(subtitle, style = MaterialTheme.typography.bodySmall)
        }
        Switch(checked = checked, onCheckedChange = onCheckedChange)
    }
}
