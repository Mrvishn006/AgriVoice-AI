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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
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
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.viewmodel.MandiUiState
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun MandiPricesScreen(
    languageCode: String,
    uiState: MandiUiState,
    onSearch: (commodity: String?, state: String?, market: String?) -> Unit,
    onBack: () -> Unit
) {
    val strings = LocalizedStrings.forLanguage(languageCode)
    var commodity by remember { mutableStateOf("") }
    var selectedState by remember { mutableStateOf("") }
    var market by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        if (uiState.data == null) {
            onSearch(null, null, null)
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
                Button(
                    onClick = { onSearch(commodity.ifBlank { null }, selectedState.ifBlank { null }, market.ifBlank { null }) },
                    modifier = Modifier.fillMaxWidth(),
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
                ) {
                    Text("Check Mandi Prices")
                }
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
                        text = "${strings.offlineBanner} (Cached at $cachedTime — prices may be outdated)",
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

            uiState.data?.let { data ->
                item {
                    StatusBanner(
                        text = if (data.isDemo) "${strings.demoPriceBanner}\n${data.notice}" else data.notice,
                        isWarning = data.isDemo || !data.isLive
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "Source: ${data.dataSource} • Updated: ${data.lastUpdated.take(19)}",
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
                        AgriSectionCard {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = "${item.commodity}${item.variety?.let { " ($it)" } ?: ""}",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                    Text("${item.marketName}, ${item.district}, ${item.state}")
                                    Text(
                                        text = if (item.isDemo) "Demo Reference • Date: ${item.priceDate}" else "Live • Date: ${item.priceDate}",
                                        style = MaterialTheme.typography.bodySmall
                                    )
                                }
                                Column(horizontalAlignment = Alignment.End) {
                                    Text(
                                        text = "₹${item.modalPriceInr.toInt()}/${item.unit}",
                                        style = MaterialTheme.typography.titleLarge,
                                        fontWeight = FontWeight.Bold,
                                        color = AgriGreenPrimary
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
