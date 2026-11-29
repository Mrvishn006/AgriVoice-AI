package com.agrivoice.ai.ui.screens

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.viewmodel.MandiUiState
import com.agrivoice.ai.ui.viewmodel.parseMandiVoiceQuery
import com.agrivoice.ai.voice.VoiceInputManager
import com.agrivoice.ai.voice.VoiceListenState
import com.agrivoice.ai.voice.VoiceOutputManager
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun MandiPricesScreen(
    languageCode: String,
    voiceSpeed: Float,
    uiState: MandiUiState,
    voiceInputManager: VoiceInputManager,
    voiceOutputManager: VoiceOutputManager,
    onSearch: (commodity: String?, state: String?, market: String?) -> Unit,
    onCompare: (commodity: String, state: String?) -> Unit = { _, _ -> },
    onRefreshLive: (commodity: String?, state: String?, market: String?) -> Unit = { c, s, m -> onSearch(c, s, m) },
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val strings = LocalizedStrings.forLanguage(languageCode)
    val langSpec = LanguageRegistry.findByCode(languageCode)
    val listenState by voiceInputManager.state.collectAsState()

    var commodity by rememberSaveable { mutableStateOf("") }
    var selectedState by rememberSaveable { mutableStateOf("") }
    var market by rememberSaveable { mutableStateOf("") }
    var voicePromptMsg by remember { mutableStateOf<String?>(null) }

    val micPermLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) voiceInputManager.startListening(langSpec.bcp47Locale)
    }

    LaunchedEffect(Unit) {
        if (uiState.data == null) {
            onSearch(null, null, null)
        }
    }

    DisposableEffect(Unit) {
        onDispose {
            voiceInputManager.destroyRecognizer()
            voiceOutputManager.stop()
        }
    }

    LaunchedEffect(listenState) {
        if (listenState is VoiceListenState.Result) {
            val spoken = (listenState as VoiceListenState.Result).text
            voiceInputManager.resetToIdle()
            val parsed = parseMandiVoiceQuery(spoken)
            if (parsed.commodity == null && parsed.state == null && parsed.market == null) {
                voicePromptMsg = "Heard \"$spoken\". Please mention a crop or market (e.g., \"Cotton prices in Warangal\")."
            } else {
                voicePromptMsg = "Voice search: \"$spoken\""
                parsed.commodity?.let { commodity = it }
                parsed.state?.let { selectedState = it }
                parsed.market?.let { market = it }
                onSearch(
                    (parsed.commodity ?: commodity).ifBlank { null },
                    (parsed.state ?: selectedState).ifBlank { null },
                    (parsed.market ?: market).ifBlank { null }
                )
            }
        }
    }

    Scaffold(
        topBar = { AgriTopBar(title = strings.mandiPricesTitle, onBack = onBack) }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                OutlinedTextField(
                    value = commodity,
                    onValueChange = { commodity = it },
                    label = { Text("Crop / Commodity (e.g., Cotton, Paddy, Chilli)") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    shape = RoundedCornerShape(14.dp)
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = market,
                    onValueChange = { market = it },
                    label = { Text("Nearby Market / Mandi (optional)") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    shape = RoundedCornerShape(14.dp)
                )
                Spacer(modifier = Modifier.height(8.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("All", "Cotton", "Paddy", "Chilli", "Wheat", "Tomato", "Maize").forEach { chip ->
                        AssistChip(
                            onClick = {
                                commodity = if (chip == "All") "" else chip
                                onSearch(commodity.ifBlank { null }, selectedState.ifBlank { null }, market.ifBlank { null })
                            },
                            label = { Text(chip) }
                        )
                    }
                }
                Spacer(modifier = Modifier.height(6.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("" to "All States", "Andhra Pradesh" to "AP", "Telangana" to "Telangana", "Madhya Pradesh" to "MP", "Punjab" to "Punjab").forEach { (stateVal, label) ->
                        FilterChip(
                            selected = selectedState == stateVal,
                            onClick = {
                                selectedState = stateVal
                                onSearch(commodity.ifBlank { null }, selectedState.ifBlank { null }, market.ifBlank { null })
                            },
                            label = { Text(label) }
                        )
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    Button(
                        onClick = { onSearch(commodity.ifBlank { null }, selectedState.ifBlank { null }, market.ifBlank { null }) },
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
                    ) {
                        Text("Check Prices")
                    }
                    OutlinedButton(
                        onClick = {
                            val cropToCompare = commodity.ifBlank { uiState.data?.items?.firstOrNull()?.commodity.orEmpty() }
                            onCompare(cropToCompare, selectedState.ifBlank { null })
                        },
                        enabled = !uiState.isComparing,
                        modifier = Modifier.weight(1f)
                    ) {
                        Text(if (uiState.isComparing) "Comparing..." else "Compare Mandis")
                    }
                }
                Spacer(modifier = Modifier.height(4.dp))
                OutlinedButton(
                    onClick = { onRefreshLive(commodity.ifBlank { null }, selectedState.ifBlank { null }, market.ifBlank { null }) },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Refresh Live Official Feed")
                }
                Spacer(modifier = Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    OutlinedButton(
                        onClick = {
                            val ok = ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                            if (ok) voiceInputManager.startListening(langSpec.bcp47Locale)
                            else micPermLauncher.launch(Manifest.permission.RECORD_AUDIO)
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Icon(Icons.Default.Mic, contentDescription = null)
                        Spacer(modifier = Modifier.width(6.dp))
                        Text(if (listenState is VoiceListenState.Listening) "Listening..." else "Voice Search")
                    }
                    OutlinedButton(
                        onClick = {
                            val items = uiState.data?.items.orEmpty()
                            val speech = if (items.isEmpty()) {
                                "No matching mandi price records are available right now."
                            } else {
                                val top = items.first()
                                "${if (top.isDemo) "Demonstration reference price only: " else "Live price: "}${top.commodity} in ${top.marketName}, ${top.state} is ${top.modalPriceInr.toInt()} rupees per ${top.unit}."
                            }
                            voiceOutputManager.speak(speech, langSpec.bcp47Locale, voiceSpeed)
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Icon(Icons.AutoMirrored.Filled.VolumeUp, contentDescription = null)
                        Spacer(modifier = Modifier.width(6.dp))
                        Text("Read Prices")
                    }
                }
            }

            voicePromptMsg?.let { msg ->
                item { StatusBanner(text = msg) }
            }
            if (listenState is VoiceListenState.Error) {
                item { StatusBanner(text = (listenState as VoiceListenState.Error).message, isWarning = true) }
            }

            if (uiState.isLoading) {
                item { CircularProgressIndicator() }
            }

            if (uiState.fromCache) {
                val cachedTime = uiState.cachedAtEpochMs?.let {
                    SimpleDateFormat("dd MMM HH:mm", Locale.getDefault()).format(Date(it))
                } ?: "earlier"
                item {
                    StatusBanner(
                        text = "${uiState.cacheNotice ?: strings.offlineBanner} (Cached at $cachedTime — prices may be outdated)",
                        isWarning = true
                    )
                }
            }

            uiState.errorMessage?.let { err ->
                item {
                    StatusBanner(text = err, isError = true)
                    Spacer(modifier = Modifier.height(6.dp))
                    Button(
                        onClick = { onSearch(commodity.ifBlank { null }, selectedState.ifBlank { null }, market.ifBlank { null }) },
                        colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
                    ) {
                        Text("Retry")
                    }
                }
            }

            uiState.comparison?.let { cmp ->
                item {
                    AgriSectionCard {
                        Text(
                            "Mandi Comparison: ${cmp.commodity}${cmp.state?.let { " ($it)" } ?: ""}",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            "Highest: ${cmp.highestModalMarket ?: "N/A"} (₹${cmp.highestModalPriceInr?.toInt() ?: 0}/qtl) • Spread: ₹${cmp.priceSpreadInr.toInt()}/qtl",
                            style = MaterialTheme.typography.bodyMedium
                        )
                        Text("${cmp.status} • ${cmp.dataSource}", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }

            uiState.data?.let { data ->
                item {
                    StatusBanner(
                        text = if (data.isDemo) "${strings.demoPriceBanner}\n${data.notice}" else "${data.status}: ${data.notice}",
                        isWarning = data.isDemo || !data.isLive
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "Status: ${data.status} • Source: ${data.dataSource} • Updated: ${data.lastUpdated.take(19)}",
                        style = MaterialTheme.typography.bodySmall
                    )
                }

                if (data.items.isEmpty()) {
                    item {
                        AgriSectionCard {
                            Text("No market price records available for the selected filter.")
                        }
                    }
                } else {
                    items(data.items) { item ->
                        val perKg = item.pricePerKgInr ?: (item.modalPriceInr / 100.0)
                        AgriSectionCard {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = "${item.commodity}${item.variety?.let { " ($it)" } ?: ""}${item.grade?.let { " • $it" } ?: ""}",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                    Text("${item.marketName}, ${item.district}, ${item.state}")
                                    Text(
                                        text = "${item.sourceStatus} • Date: ${item.priceDate}",
                                        style = MaterialTheme.typography.bodySmall
                                    )
                                }
                                Column(horizontalAlignment = Alignment.End) {
                                    Text(
                                        text = "₹${item.modalPriceInr.toInt()}/${item.unit}",
                                        style = MaterialTheme.typography.titleLarge,
                                        fontWeight = FontWeight.Bold,
                                        color = MaterialTheme.colorScheme.primary
                                    )
                                    Text(
                                        text = "₹${"%.2f".format(perKg)}/kg",
                                        style = MaterialTheme.typography.bodySmall,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                    Text(
                                        text = "Min ₹${item.minPriceInr.toInt()} - Max ₹${item.maxPriceInr.toInt()}",
                                        style = MaterialTheme.typography.bodySmall
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
