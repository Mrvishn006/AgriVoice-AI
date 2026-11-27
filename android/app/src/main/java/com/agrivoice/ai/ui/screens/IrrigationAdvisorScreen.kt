package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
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
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.ui.theme.HarvestAmberSoft
import com.agrivoice.ai.ui.viewmodel.IrrigationUiState

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun IrrigationAdvisorScreen(
    languageCode: String,
    defaultCrop: String,
    defaultLocation: String,
    defaultSoil: String,
    defaultMethod: String,
    uiState: IrrigationUiState,
    onRequestAdvice: (
        crop: String,
        soilType: String,
        method: String,
        stage: String,
        locationName: String
    ) -> Unit,
    onBack: () -> Unit
) {
    val strings = LocalizedStrings.forLanguage(languageCode)
    var crop by remember(defaultCrop) { mutableStateOf(defaultCrop) }
    var soil by remember(defaultSoil) { mutableStateOf(defaultSoil) }
    var method by remember(defaultMethod) { mutableStateOf(defaultMethod) }
    var stage by remember { mutableStateOf("Flowering / Boll Formation") }
    var location by remember(defaultLocation) { mutableStateOf(defaultLocation) }

    Scaffold(
        topBar = { AgriTopBar(title = strings.irrigationTitle, onBack = onBack) }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            AgriSectionCard {
                OutlinedTextField(
                    value = crop,
                    onValueChange = { crop = it },
                    label = { Text("Crop Name") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = location,
                    onValueChange = { location = it },
                    label = { Text("Village / District") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(8.dp))
                Text("Soil Type", style = MaterialTheme.typography.labelLarge)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("Black cotton soil", "Red sandy loam", "Alluvial loam", "Clayey").forEach { s ->
                        FilterChip(selected = soil == s, onClick = { soil = s }, label = { Text(s) })
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
                Text("Irrigation Method", style = MaterialTheme.typography.labelLarge)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("Drip", "Sprinkler", "Furrow / Flood").forEach { m ->
                        FilterChip(selected = method == m, onClick = { method = m }, label = { Text(m) })
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = stage,
                    onValueChange = { stage = it },
                    label = { Text("Crop Growth Stage") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(12.dp))
                Button(
                    onClick = { onRequestAdvice(crop, soil, method, stage, location) },
                    enabled = !uiState.isLoading,
                    modifier = Modifier.fillMaxWidth().height(50.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
                ) {
                    Text("Get Smart Irrigation Advice")
                }
            }

            if (uiState.isLoading) CircularProgressIndicator()
            uiState.errorMessage?.let { StatusBanner(text = it, isError = true) }

            uiState.advice?.let { adv ->
                if (!adv.sufficientInfo) {
                    StatusBanner(
                        text = "Insufficient information: ${adv.missingFields.joinToString(", ")}",
                        isWarning = true
                    )
                }
                AgriSectionCard(containerColor = if (adv.sufficientInfo) AgriGreenSoft else HarvestAmberSoft) {
                    Text("Recommendation", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(adv.recommendation, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.SemiBold)
                    Spacer(modifier = Modifier.height(8.dp))
                    Text("Next Window: ${adv.nextWindow}", style = MaterialTheme.typography.bodyMedium)
                    Text("Method Guidance: ${adv.estimatedWaterNote}", style = MaterialTheme.typography.bodyMedium)
                }

                AgriSectionCard {
                    Text("Why This Recommendation Was Made", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Spacer(modifier = Modifier.height(6.dp))
                    adv.reasons.forEach { r ->
                        Text("• $r", style = MaterialTheme.typography.bodyMedium)
                        Spacer(modifier = Modifier.height(4.dp))
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Text("Water-Saving Tips", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Spacer(modifier = Modifier.height(6.dp))
                    adv.waterSavingTips.forEach { t ->
                        Text("• $t", style = MaterialTheme.typography.bodyMedium)
                    }
                }
            }
        }
    }
}
