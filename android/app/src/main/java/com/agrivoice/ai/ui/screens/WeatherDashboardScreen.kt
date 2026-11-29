package com.agrivoice.ai.ui.screens

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MyLocation
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.agrivoice.ai.data.remote.GeocodedLocationItemDto
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.ui.viewmodel.WeatherUiState
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@Composable
fun WeatherDashboardScreen(
    languageCode: String,
    savedLocationName: String,
    savedLat: Double?,
    savedLon: Double?,
    uiState: WeatherUiState,
    onUseDeviceLocation: () -> Unit,
    onSearchLocations: (String) -> Unit,
    onSelectSearchedLocation: (GeocodedLocationItemDto) -> Unit,
    onLoadWeather: (lat: Double, lon: Double, locationName: String?) -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val strings = LocalizedStrings.forLanguage(languageCode)
    var searchQuery by rememberSaveable { mutableStateOf("") }
    var localDeniedMsg by remember { mutableStateOf<String?>(null) }

    val locationLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { perms ->
        val grantedAny = perms.values.any { it }
        if (grantedAny) {
            localDeniedMsg = null
            onUseDeviceLocation()
        } else {
            localDeniedMsg = "Location permission denied. You can retry access or search your village, town, district, or PIN code below."
        }
    }

    LaunchedEffect(savedLat, savedLon) {
        if (savedLat != null && savedLon != null && uiState.weather == null && !uiState.isLoading) {
            onLoadWeather(savedLat, savedLon, savedLocationName.ifBlank { null })
        }
    }

    Scaffold(
        topBar = {
            AgriTopBar(
                title = strings.weatherSummaryTitle,
                onBack = onBack,
                actions = {
                    if (savedLat != null && savedLon != null) {
                        IconButton(
                            onClick = {
                                val w = uiState.weather
                                onLoadWeather(
                                    w?.latitude ?: savedLat,
                                    w?.longitude ?: savedLon,
                                    w?.locationName ?: savedLocationName.ifBlank { null }
                                )
                            }
                        ) {
                            Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = Color.White)
                        }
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
            // Active Device GPS / Fused Location Button
            Button(
                onClick = {
                    val fine = ContextCompat.checkSelfPermission(
                        context,
                        Manifest.permission.ACCESS_FINE_LOCATION
                    ) == PackageManager.PERMISSION_GRANTED
                    val coarse = ContextCompat.checkSelfPermission(
                        context,
                        Manifest.permission.ACCESS_COARSE_LOCATION
                    ) == PackageManager.PERMISSION_GRANTED
                    if (fine || coarse) {
                        localDeniedMsg = null
                        onUseDeviceLocation()
                    } else {
                        locationLauncher.launch(
                            arrayOf(
                                Manifest.permission.ACCESS_FINE_LOCATION,
                                Manifest.permission.ACCESS_COARSE_LOCATION
                            )
                        )
                    }
                },
                enabled = !uiState.isLocating,
                colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary),
                modifier = Modifier.fillMaxWidth().height(50.dp)
            ) {
                if (uiState.isLocating) {
                    CircularProgressIndicator(strokeWidth = 2.dp, color = Color.White)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Detecting Your Location...")
                } else {
                    Icon(Icons.Default.MyLocation, contentDescription = null)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Use My Location")
                }
            }

            localDeniedMsg?.let { msg ->
                StatusBanner(text = msg, isWarning = true)
            }

            uiState.locationNotice?.let { notice ->
                StatusBanner(
                    text = notice,
                    isWarning = uiState.permissionDenied || uiState.gpsDisabled
                )
            }

            if (uiState.permissionDenied || localDeniedMsg != null) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    OutlinedButton(
                        onClick = {
                            locationLauncher.launch(
                                arrayOf(
                                    Manifest.permission.ACCESS_FINE_LOCATION,
                                    Manifest.permission.ACCESS_COARSE_LOCATION
                                )
                            )
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Retry Location")
                    }
                    OutlinedButton(
                        onClick = {
                            val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).apply {
                                data = Uri.fromParts("package", context.packageName, null)
                            }
                            context.startActivity(intent)
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("App Settings")
                    }
                }
            } else if (uiState.gpsDisabled) {
                OutlinedButton(
                    onClick = { context.startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)) },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Open Phone Location Settings")
                }
            }

            // Manual Location Search (Village, Town, District, PIN)
            AgriSectionCard {
                Text(
                    "Or Search Your Village, Town, District, or PIN",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    OutlinedTextField(
                        value = searchQuery,
                        onValueChange = { searchQuery = it },
                        label = { Text("Enter village, town, district...") },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        shape = RoundedCornerShape(12.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    IconButton(
                        enabled = !uiState.isSearchingLocations,
                        onClick = { onSearchLocations(searchQuery) }
                    ) {
                        Icon(Icons.Default.Search, contentDescription = "Search Location", tint = AgriGreenPrimary)
                    }
                }
                if (uiState.isSearchingLocations) {
                    Spacer(modifier = Modifier.height(6.dp))
                    CircularProgressIndicator(strokeWidth = 2.dp)
                }
                uiState.searchError?.let { err ->
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(err, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                }
                uiState.searchResults.forEach { loc ->
                    Spacer(modifier = Modifier.height(6.dp))
                    OutlinedButton(
                        onClick = {
                            searchQuery = loc.displayLabel()
                            onSelectSearchedLocation(loc)
                        },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("${loc.displayLabel()} (${String.format(Locale.US, "%.2f, %.2f", loc.latitude, loc.longitude)})")
                    }
                }
            }

            if (uiState.isLoading) {
                CircularProgressIndicator()
            }

            if (uiState.fromCache) {
                val cachedTime = uiState.cachedAtEpochMs?.let {
                    SimpleDateFormat("dd MMM yyyy, HH:mm", Locale.getDefault()).format(Date(it))
                } ?: "earlier"
                StatusBanner(
                    text = "${strings.offlineBanner} (Cached at $cachedTime — showing last successful weather)",
                    isWarning = true
                )
            }

            uiState.errorMessage?.let { err ->
                StatusBanner(text = err, isError = true)
                if (savedLat != null && savedLon != null) {
                    Button(
                        onClick = { onLoadWeather(savedLat, savedLon, savedLocationName.ifBlank { null }) },
                        colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
                    ) {
                        Text("Retry Weather Fetch")
                    }
                }
            }

            if (uiState.weather == null && !uiState.isLoading && !uiState.isLocating && uiState.errorMessage == null) {
                AgriSectionCard {
                    Text(
                        "No farm location selected yet.",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        "Tap \"Use My Location\" above or search your village/district to fetch real Open-Meteo weather for your exact farm.",
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
            }

            uiState.weather?.let { w ->
                AgriSectionCard(containerColor = MaterialTheme.colorScheme.primaryContainer) {
                    Text(w.locationName, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
                    Text(
                        text = String.format(Locale.US, "Coordinates: %.4f, %.4f", w.latitude, w.longitude),
                        style = MaterialTheme.typography.bodySmall
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    Text("${w.temperatureC}°C • ${w.condition}", style = MaterialTheme.typography.titleLarge)
                    w.apparentTemperatureC?.let { feels ->
                        Text("Feels like: ${feels}°C", style = MaterialTheme.typography.bodyMedium)
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("Humidity: ${w.humidityPct.toInt()}%")
                        val dir = w.windDirectionCardinal?.let { " ($it)" } ?: ""
                        Text("Wind: ${w.windSpeedKmh} km/h$dir")
                    }
                    Spacer(modifier = Modifier.height(4.dp))
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("Rainfall: ${w.rainfallMm} mm")
                        Text("Rain Chance: ${w.precipitationProbabilityPct?.let { "${it.toInt()}%" } ?: "N/A"}")
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "Status: ${if (w.isLive && !uiState.fromCache) "LIVE API" else "CACHED"} • Source: ${w.dataSource}",
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "Last Updated: ${w.lastUpdated}",
                        style = MaterialTheme.typography.bodySmall
                    )
                }

                if (w.hourlyForecast.isNotEmpty()) {
                    Text("Hourly Forecast (Next 12h)", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(w.hourlyForecast) { hr ->
                            AgriSectionCard(modifier = Modifier.width(126.dp)) {
                                Text(hr.time.takeLast(5), fontWeight = FontWeight.Bold)
                                Text("${hr.temperatureC}°C", style = MaterialTheme.typography.titleMedium)
                                Text(hr.condition, style = MaterialTheme.typography.bodySmall, maxLines = 1)
                                hr.precipitationProbabilityPct?.let { prob ->
                                    Text("Rain ${prob.toInt()}%", style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }
                }

                Text("Farming Weather Alerts", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                w.farmingAlerts.forEach { alert ->
                    StatusBanner(
                        text = "${alert.title}: ${alert.message}",
                        isWarning = alert.severity != "info"
                    )
                }

                Text("5-Day Daily Forecast", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                w.forecast.forEach { day ->
                    AgriSectionCard {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column {
                                Text(day.date, fontWeight = FontWeight.Bold)
                                Text(day.condition, style = MaterialTheme.typography.bodyMedium)
                            }
                            Column(horizontalAlignment = Alignment.End) {
                                Text("${day.tempMinC.toInt()}° / ${day.tempMaxC.toInt()}°C", fontWeight = FontWeight.SemiBold)
                                val probTxt = day.precipitationProbabilityMaxPct?.let { " (${it.toInt()}%)" } ?: ""
                                Text("Rain: ${day.rainMm} mm$probTxt", style = MaterialTheme.typography.bodyMedium)
                            }
                        }
                    }
                }
            }
        }
    }
}
