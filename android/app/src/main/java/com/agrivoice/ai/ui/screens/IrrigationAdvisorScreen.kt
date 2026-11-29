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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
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
import com.agrivoice.ai.ui.viewmodel.IrrigationUiState
import com.agrivoice.ai.ui.viewmodel.parseIrrigationVoiceQuery
import com.agrivoice.ai.voice.VoiceInputManager
import com.agrivoice.ai.voice.VoiceListenState
import com.agrivoice.ai.voice.VoiceOutputManager

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun IrrigationAdvisorScreen(
    languageCode: String,
    voiceSpeed: Float,
    defaultCrop: String,
    defaultLocation: String,
    defaultSoil: String,
    defaultMethod: String,
    uiState: IrrigationUiState,
    voiceInputManager: VoiceInputManager,
    voiceOutputManager: VoiceOutputManager,
    onRequestAdvice: (
        crop: String,
        soilType: String,
        method: String,
        stage: String,
        locationName: String
    ) -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val strings = LocalizedStrings.forLanguage(languageCode)
    val langSpec = LanguageRegistry.findByCode(languageCode)
    val listenState by voiceInputManager.state.collectAsState()

    var crop by rememberSaveable { mutableStateOf(defaultCrop) }
    var soil by rememberSaveable { mutableStateOf(defaultSoil) }
    var method by rememberSaveable { mutableStateOf(defaultMethod) }
    var stage by rememberSaveable { mutableStateOf("Flowering / Boll Formation") }
    var location by rememberSaveable { mutableStateOf(defaultLocation) }
    var voiceStatusMsg by remember { mutableStateOf<String?>(null) }

    val micPermLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) voiceInputManager.startListening(langSpec.bcp47Locale)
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
            val parsed = parseIrrigationVoiceQuery(spoken)
            parsed.crop?.let { crop = it }
            parsed.soil?.let { soil = it }
            parsed.method?.let { method = it }
            parsed.stage?.let { stage = it }
            voiceStatusMsg = "Heard: \"$spoken\""
            onRequestAdvice(crop, soil, method, stage, location)
        }
    }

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
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedButton(
                    onClick = {
                        val ok = ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                        if (ok) voiceInputManager.startListening(langSpec.bcp47Locale)
                        else micPermLauncher.launch(Manifest.permission.RECORD_AUDIO)
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Icon(Icons.Default.Mic, contentDescription = null)
                    Spacer(modifier = Modifier.width(6.dp))
                    Text(if (listenState is VoiceListenState.Listening) "Listening..." else "Speak Crop & Irrigation Details")
                }
            }

            voiceStatusMsg?.let { StatusBanner(text = it) }
            if (listenState is VoiceListenState.Error) {
                StatusBanner(text = (listenState as VoiceListenState.Error).message, isWarning = true)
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
                AgriSectionCard(
                    containerColor = if (adv.sufficientInfo) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.tertiaryContainer
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text("Recommendation", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        IconButton(
                            onClick = {
                                val speech = "${adv.recommendation}. ${adv.nextWindow}. ${adv.estimatedWaterNote}"
                                voiceOutputManager.speak(speech, langSpec.bcp47Locale, voiceSpeed)
                            }
                        ) {
                            Icon(Icons.AutoMirrored.Filled.VolumeUp, contentDescription = "Listen", tint = MaterialTheme.colorScheme.primary)
                        }
                    }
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
