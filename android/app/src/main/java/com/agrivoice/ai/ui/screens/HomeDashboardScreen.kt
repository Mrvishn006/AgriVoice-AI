package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.MenuBook
import androidx.compose.material.icons.filled.AccountBalance
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Cloud
import androidx.compose.material.icons.filled.Language
import androidx.compose.material.icons.filled.MonitorHeart
import androidx.compose.material.icons.filled.NotificationsActive
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Storefront
import androidx.compose.material.icons.filled.Sync
import androidx.compose.material.icons.filled.WaterDrop
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.data.local.AlertCacheEntity
import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.AnimatedMicButton
import com.agrivoice.ai.ui.components.ModuleTileCard
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenMedium
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.ui.theme.HarvestAmber
import com.agrivoice.ai.ui.theme.SkyBlueAccent
import com.agrivoice.ai.ui.viewmodel.MandiUiState
import com.agrivoice.ai.ui.viewmodel.WeatherUiState

@Composable
fun HomeDashboardScreen(
    languageCode: String,
    farmerName: String,
    district: String,
    hasSavedLocation: Boolean,
    primaryCrop: String,
    isOnline: Boolean,
    pendingSyncCount: Int,
    alerts: List<AlertCacheEntity>,
    weatherState: WeatherUiState,
    mandiState: MandiUiState = MandiUiState(),
    onRefreshWeather: () -> Unit,
    onRefreshMandi: () -> Unit = {},
    onSyncNow: () -> Unit,
    onMarkAlertRead: (Long) -> Unit,
    onOpenVoiceAssistant: () -> Unit,
    onOpenCropDoctor: () -> Unit,
    onOpenWeather: () -> Unit,
    onOpenMandi: () -> Unit,
    onOpenIrrigation: () -> Unit,
    onOpenKnowledge: () -> Unit,
    onOpenSchemes: () -> Unit,
    onOpenLanguages: () -> Unit,
    onOpenDiagnostics: () -> Unit,
    onOpenProfile: () -> Unit
) {
    val strings = LocalizedStrings.forLanguage(languageCode)
    val langSpec = LanguageRegistry.findByCode(languageCode)

    LaunchedEffect(hasSavedLocation, district) {
        if (hasSavedLocation && weatherState.weather == null && !weatherState.isLoading) {
            onRefreshWeather()
        }
    }

    LaunchedEffect(primaryCrop) {
        if (mandiState.data == null && !mandiState.isLoading) {
            onRefreshMandi()
        }
    }

    Scaffold(
        topBar = {
            AgriTopBar(
                title = strings.appName,
                actions = {
                    IconButton(onClick = {
                        onRefreshWeather()
                        onRefreshMandi()
                    }) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh Dashboard", tint = Color.White)
                    }
                    IconButton(onClick = onOpenDiagnostics) {
                        Icon(Icons.Default.MonitorHeart, contentDescription = "Diagnostics", tint = Color.White)
                    }
                    IconButton(onClick = onOpenLanguages) {
                        Icon(Icons.Default.Language, contentDescription = "Language", tint = Color.White)
                    }
                    IconButton(onClick = onOpenProfile) {
                        Icon(Icons.Default.Person, contentDescription = "Profile", tint = Color.White)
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
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (!isOnline) {
                StatusBanner(text = strings.offlineBanner, isWarning = true)
            }
            if (pendingSyncCount > 0) {
                AgriSectionCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            "$pendingSyncCount offline update(s) waiting to sync",
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.weight(1f)
                        )
                        TextButton(onClick = onSyncNow) {
                            Icon(Icons.Default.Sync, contentDescription = null)
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Sync Now")
                        }
                    }
                }
            }

            // Hero Greeting & Prominent Tap and Speak Mic
            AgriSectionCard(containerColor = MaterialTheme.colorScheme.primaryContainer) {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Text(
                        text = listOf(langSpec.nativeName, farmerName, district.ifBlank { "Location not set" })
                            .joinToString(" • "),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                        fontWeight = FontWeight.SemiBold
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                    AssistChip(
                        onClick = onOpenProfile,
                        label = { Text("Primary Crop: $primaryCrop") }
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(
                        text = strings.homeGreeting,
                        style = MaterialTheme.typography.headlineMedium,
                        textAlign = TextAlign.Center,
                        fontWeight = FontWeight.Bold
                    )
                    Spacer(modifier = Modifier.height(14.dp))
                    AnimatedMicButton(
                        isListening = false,
                        label = strings.tapAndSpeak,
                        onClick = onOpenVoiceAssistant,
                        size = 104.dp
                    )
                }
            }

            // Weather Summary Card
            AgriSectionCard {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f)) {
                        Icon(Icons.Default.Cloud, contentDescription = null, tint = SkyBlueAccent)
                        Spacer(modifier = Modifier.width(10.dp))
                        Column {
                            Text(
                                text = strings.weatherSummaryTitle,
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            val w = weatherState.weather
                            if (w != null) {
                                Text(
                                    text = "${w.locationName}: ${w.temperatureC}°C • ${w.condition} • Rain ${w.rainfallMm} mm",
                                    style = MaterialTheme.typography.bodyMedium
                                )
                                Text(
                                    text = if (weatherState.fromCache) "Cached • ${w.lastUpdated.take(16)}"
                                    else "Live • ${w.lastUpdated.take(16)}",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = if (weatherState.fromCache) HarvestAmber else AgriGreenMedium
                                )
                            } else if (weatherState.isLoading) {
                                Text("Loading weather...", style = MaterialTheme.typography.bodyMedium)
                            } else if (!hasSavedLocation) {
                                Text(
                                    text = "Tap Details -> Use My Location to get local weather",
                                    style = MaterialTheme.typography.bodyMedium
                                )
                            } else {
                                Text(
                                    text = weatherState.errorMessage ?: "Tap to view forecast for ${district.ifBlank { "your location" }}",
                                    style = MaterialTheme.typography.bodyMedium
                                )
                            }
                        }
                    }
                    TextButton(onClick = onOpenWeather) {
                        Text("Details")
                    }
                }
            }

            // Mandi Summary Card
            AgriSectionCard {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f)) {
                        Icon(Icons.Default.Storefront, contentDescription = null, tint = HarvestAmber)
                        Spacer(modifier = Modifier.width(10.dp))
                        Column {
                            Text(
                                text = strings.mandiPricesTitle,
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            val topMandi = mandiState.data?.items?.firstOrNull()
                            if (topMandi != null) {
                                Text(
                                    text = "${topMandi.commodity} (${topMandi.marketName}): ₹${topMandi.modalPriceInr.toInt()}/${topMandi.unit}",
                                    style = MaterialTheme.typography.bodyMedium
                                )
                                Text(
                                    text = "${if (mandiState.fromCache) "Cached" else topMandi.sourceStatus} • ${topMandi.priceDate}",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = if (mandiState.fromCache || topMandi.isDemo) HarvestAmber else AgriGreenMedium
                                )
                            } else if (mandiState.isLoading) {
                                Text("Checking mandi feed...", style = MaterialTheme.typography.bodyMedium)
                            } else {
                                Text(
                                    text = mandiState.errorMessage ?: "Tap Prices to view official AGMARKNET rates",
                                    style = MaterialTheme.typography.bodyMedium
                                )
                            }
                        }
                    }
                    TextButton(onClick = onOpenMandi) {
                        Text("Prices")
                    }
                }
            }

            // Active Agricultural Alerts
            val unreadAlerts = alerts.filter { !it.isRead }.take(2)
            if (unreadAlerts.isNotEmpty()) {
                AgriSectionCard {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Default.NotificationsActive, contentDescription = null, tint = HarvestAmber)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            "Farm Alerts (${unreadAlerts.size})",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                    }
                    Spacer(modifier = Modifier.height(6.dp))
                    unreadAlerts.forEach { alert ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(alert.title, fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.bodyMedium)
                                Text(alert.message, style = MaterialTheme.typography.bodySmall)
                            }
                            TextButton(onClick = { onMarkAlertRead(alert.id) }) {
                                Text("Dismiss")
                            }
                        }
                    }
                }
            }

            // Core Modules Grid (2 columns)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                ModuleTileCard(
                    title = strings.cropDoctorTitle,
                    subtitle = strings.cropDoctorSubtitle,
                    icon = Icons.Default.CameraAlt,
                    accentColor = AgriGreenPrimary,
                    onClick = onOpenCropDoctor,
                    modifier = Modifier.weight(1f)
                )
                ModuleTileCard(
                    title = strings.mandiPricesTitle,
                    subtitle = strings.mandiPricesSubtitle,
                    icon = Icons.Default.Storefront,
                    accentColor = HarvestAmber,
                    onClick = onOpenMandi,
                    modifier = Modifier.weight(1f)
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                ModuleTileCard(
                    title = strings.irrigationTitle,
                    subtitle = strings.irrigationSubtitle,
                    icon = Icons.Default.WaterDrop,
                    accentColor = SkyBlueAccent,
                    onClick = onOpenIrrigation,
                    modifier = Modifier.weight(1f)
                )
                ModuleTileCard(
                    title = strings.knowledgeTitle,
                    subtitle = strings.knowledgeSubtitle,
                    icon = Icons.AutoMirrored.Filled.MenuBook,
                    accentColor = AgriGreenMedium,
                    onClick = onOpenKnowledge,
                    modifier = Modifier.weight(1f)
                )
            }

            ModuleTileCard(
                title = strings.schemesTitle,
                subtitle = strings.schemesSubtitle,
                icon = Icons.Default.AccountBalance,
                accentColor = AgriGreenPrimary,
                onClick = onOpenSchemes,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}
