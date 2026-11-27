package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.data.local.UserPrefsSnapshot
import com.agrivoice.ai.data.remote.CropInfoDto
import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.ErrorRed

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ProfileSettingsScreen(
    prefs: UserPrefsSnapshot,
    crops: List<CropInfoDto>,
    isOnline: Boolean,
    pendingSyncCount: Int,
    statusMessage: String?,
    onOpenLanguageSelector: () -> Unit,
    onOpenEmailVerification: () -> Unit,
    onOpenEmailOtpLogin: () -> Unit,
    onOpenPasswordReset: () -> Unit,
    onOpenNotificationPreferences: () -> Unit,
    onOpenDiagnostics: () -> Unit,
    onSaveProfile: (name: String, district: String, state: String, primaryCrop: String, soil: String, irrigation: String) -> Unit,
    onSaveVoiceSettings: (autoSpeak: Boolean, speed: Float) -> Unit,
    onSelectThemeMode: (mode: String) -> Unit,
    onToggleNotifications: (Boolean) -> Unit,
    onSaveBackendUrl: (url: String) -> Unit,
    onRegisterOrLogin: (phone: String, pin: String, fullName: String) -> Unit,
    onLogout: () -> Unit,
    onDeleteAccount: () -> Unit,
    onClearHistory: () -> Unit,
    onSyncNow: () -> Unit,
    onDismissStatus: () -> Unit,
    onBack: () -> Unit
) {
    val strings = LocalizedStrings.forLanguage(prefs.preferredLanguage)
    val langSpec = LanguageRegistry.findByCode(prefs.preferredLanguage)

    var fullName by remember(prefs.fullName) { mutableStateOf(prefs.fullName) }
    var district by remember(prefs.district) { mutableStateOf(prefs.district) }
    var state by remember(prefs.state) { mutableStateOf(prefs.state) }
    var primaryCrop by remember(prefs.primaryCrop) { mutableStateOf(prefs.primaryCrop) }
    var soil by remember(prefs.soilType) { mutableStateOf(prefs.soilType) }
    var method by remember(prefs.irrigationMethod) { mutableStateOf(prefs.irrigationMethod) }
    var autoSpeak by remember(prefs.autoSpeakResponses) { mutableStateOf(prefs.autoSpeakResponses) }
    var speed by remember(prefs.voiceSpeed) { mutableFloatStateOf(prefs.voiceSpeed) }
    var notifications by remember(prefs.notificationsEnabled) { mutableStateOf(prefs.notificationsEnabled) }
    var backendUrl by remember(prefs.backendBaseUrl) { mutableStateOf(prefs.backendBaseUrl) }

    var phoneInput by remember(prefs.phoneNumber) { mutableStateOf(prefs.phoneNumber) }
    var pinInput by remember { mutableStateOf("") }
    var confirmDelete by remember { mutableStateOf(false) }

    val cropOptions = remember(crops) {
        if (crops.isNotEmpty()) crops.map { it.nameEn }
        else listOf("Cotton", "Paddy (Rice)", "Chilli", "Wheat", "Tomato", "Maize (Corn)")
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("Delete Account?") },
            text = { Text("This deletes your AgriVoice farmer profile, conversation history, and crop analysis records from the server and device.") },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirmDelete = false
                        onDeleteAccount()
                    }
                ) {
                    Text("Delete", color = ErrorRed)
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmDelete = false }) { Text("Cancel") }
            }
        )
    }

    Scaffold(
        topBar = { AgriTopBar(title = strings.profileSettingsTitle, onBack = onBack) }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (!isOnline) {
                StatusBanner(text = strings.offlineBanner, isWarning = true)
            }
            if (pendingSyncCount > 0) {
                AgriSectionCard {
                    Text("$pendingSyncCount pending change(s) queued for sync.")
                    Spacer(modifier = Modifier.height(6.dp))
                    OutlinedButton(onClick = onSyncNow, modifier = Modifier.fillMaxWidth()) {
                        Text("Sync Now")
                    }
                }
            }

            statusMessage?.let { msg ->
                StatusBanner(text = msg)
                OutlinedButton(onClick = onDismissStatus) { Text("OK") }
            }

            // Theme Appearance (System / Light / Dark)
            AgriSectionCard {
                Text("App Appearance Theme", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(6.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("system" to "System Default", "light" to "Light Mode", "dark" to "Dark Mode").forEach { (modeKey, modeLabel) ->
                        FilterChip(
                            selected = prefs.themeMode == modeKey,
                            onClick = { onSelectThemeMode(modeKey) },
                            label = { Text(modeLabel) }
                        )
                    }
                }
            }

            // Language Card
            AgriSectionCard {
                Text("Preferred Language", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(6.dp))
                Text("${langSpec.nativeName} (${langSpec.englishName})")
                Text(langSpec.supportNote, style = MaterialTheme.typography.bodySmall)
                Spacer(modifier = Modifier.height(10.dp))
                OutlinedButton(onClick = onOpenLanguageSelector, modifier = Modifier.fillMaxWidth()) {
                    Text("Change Language")
                }
            }

            // Voice & Notification Settings
            AgriSectionCard {
                Text("Voice & Alert Preferences", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Read AI answers aloud automatically", modifier = Modifier.weight(1f))
                    Switch(checked = autoSpeak, onCheckedChange = { autoSpeak = it })
                }
                Spacer(modifier = Modifier.height(6.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Weather & irrigation farm alerts", modifier = Modifier.weight(1f))
                    Switch(
                        checked = notifications,
                        onCheckedChange = {
                            notifications = it
                            onToggleNotifications(it)
                        }
                    )
                }
                Spacer(modifier = Modifier.height(8.dp))
                Text("Speaking Speed: ${String.format("%.2fx", speed)}")
                Slider(
                    value = speed,
                    onValueChange = { speed = it },
                    valueRange = 0.7f..1.3f
                )
                Button(
                    onClick = { onSaveVoiceSettings(autoSpeak, speed) },
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Save Voice Settings")
                }
            }

            // Farmer Profile & Primary Crop
            AgriSectionCard {
                Text("Farmer & Field Details", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(value = fullName, onValueChange = { fullName = it }, label = { Text("Name") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(value = district, onValueChange = { district = it }, label = { Text("District / Location") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(value = state, onValueChange = { state = it }, label = { Text("State") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                Spacer(modifier = Modifier.height(8.dp))
                Text("Primary Crop", style = MaterialTheme.typography.labelLarge)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    cropOptions.forEach { cropName ->
                        FilterChip(
                            selected = primaryCrop.equals(cropName, ignoreCase = true),
                            onClick = { primaryCrop = cropName },
                            label = { Text(cropName) }
                        )
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(value = soil, onValueChange = { soil = it }, label = { Text("Soil Type") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(value = method, onValueChange = { method = it }, label = { Text("Irrigation Method") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                Spacer(modifier = Modifier.height(10.dp))
                Button(
                    onClick = { onSaveProfile(fullName, district, state, primaryCrop, soil, method) },
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Save Farm Profile")
                }
            }

            // Account Authentication (Login / Register / Logout / Delete)
            AgriSectionCard {
                Text("Farmer Account", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    if (prefs.authToken.isNotBlank()) "Signed in (User ID #${prefs.userId}, Phone: ${prefs.phoneNumber.ifBlank { "Device Session" }})"
                    else "Not currently signed in.",
                    style = MaterialTheme.typography.bodySmall
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = phoneInput,
                    onValueChange = { phoneInput = it },
                    label = { Text("Phone Number") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = pinInput,
                    onValueChange = { pinInput = it },
                    label = { Text("4+ Digit PIN") },
                    visualTransformation = PasswordVisualTransformation(),
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(8.dp))
                Button(
                    onClick = { onRegisterOrLogin(phoneInput, pinInput, fullName) },
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Register / Sign In with Phone & PIN")
                }
                if (prefs.authToken.isNotBlank()) {
                    Spacer(modifier = Modifier.height(6.dp))
                    OutlinedButton(onClick = onLogout, modifier = Modifier.fillMaxWidth()) {
                        Text("Log Out")
                    }
                }
                Spacer(modifier = Modifier.height(6.dp))
                OutlinedButton(onClick = onOpenEmailOtpLogin, modifier = Modifier.fillMaxWidth()) {
                    Text("Sign In with Email OTP")
                }
                Spacer(modifier = Modifier.height(6.dp))
                OutlinedButton(onClick = onOpenPasswordReset, modifier = Modifier.fillMaxWidth()) {
                    Text("Forgot / Reset PIN via Email")
                }
            }

            // Email Verification & Email Notifications
            AgriSectionCard {
                Text("Email Verification & Alerts", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    text = if (prefs.email.isNotBlank()) {
                        "${prefs.email} • ${if (prefs.emailVerified) "Verified" else "Not Verified"}"
                    } else {
                        "No email linked yet. Verify an email for OTP login, PIN reset & advisories."
                    },
                    style = MaterialTheme.typography.bodySmall
                )
                Spacer(modifier = Modifier.height(10.dp))
                Button(
                    onClick = onOpenEmailVerification,
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(if (prefs.emailVerified) "Manage Verified Email" else "Verify Email with OTP")
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedButton(onClick = onOpenNotificationPreferences, modifier = Modifier.fillMaxWidth()) {
                    Text("Email Notification Preferences")
                }
            }

            // Backend Connection
            AgriSectionCard {
                Text("Backend Server Connection", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(6.dp))
                Text("Use http://10.0.2.2:8000/ for Android Emulator or your PC LAN IP for a physical phone.", style = MaterialTheme.typography.bodySmall)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = backendUrl,
                    onValueChange = { backendUrl = it },
                    label = { Text("FastAPI Base URL") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(8.dp))
                if (backendUrl.contains("10.0.2.2") || backendUrl.contains("localhost") || backendUrl.contains("127.0.0.1")) {
                    Text(
                        text = "Development URL active: works on emulator or local ADB reverse, not on remote phones.",
                        style = MaterialTheme.typography.bodySmall,
                        color = ErrorRed
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                }
                OutlinedButton(
                    onClick = { onSaveBackendUrl(backendUrl) },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Update & Test Server Connection")
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedButton(
                    onClick = onOpenDiagnostics,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Connection & Service Diagnostics")
                }
            }

            // Privacy & Data Control
            AgriSectionCard {
                Text("Privacy & Data Control", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    "Your crop photos and optional GPS location are used only to provide requested advice and are never shared without consent.",
                    style = MaterialTheme.typography.bodyMedium
                )
                Spacer(modifier = Modifier.height(10.dp))
                OutlinedButton(
                    onClick = onClearHistory,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(strings.clearHistoryLabel, color = ErrorRed)
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedButton(
                    onClick = { confirmDelete = true },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Delete My Account & Data", color = ErrorRed)
                }
            }
        }
    }
}
