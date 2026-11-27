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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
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
import com.agrivoice.ai.ui.viewmodel.KnowledgeUiState
import com.agrivoice.ai.voice.VoiceInputManager
import com.agrivoice.ai.voice.VoiceListenState
import com.agrivoice.ai.voice.VoiceOutputManager

private val KNOWLEDGE_CATEGORIES = listOf(
    "all" to "All",
    "seed_selection" to "Seed Selection",
    "soil_preparation" to "Soil Prep",
    "fertilizer_management" to "Fertilizers",
    "crop_cultivation" to "Cultivation",
    "pest_prevention" to "Pest Prevention",
    "harvesting" to "Harvesting",
    "post_harvest" to "Post-Harvest"
)

@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
fun FarmingKnowledgeScreen(
    languageCode: String,
    voiceSpeed: Float,
    uiState: KnowledgeUiState,
    voiceInputManager: VoiceInputManager,
    voiceOutputManager: VoiceOutputManager,
    onLoad: (category: String?, query: String?, languageCode: String) -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val strings = LocalizedStrings.forLanguage(languageCode)
    val langSpec = LanguageRegistry.findByCode(languageCode)
    val listenState by voiceInputManager.state.collectAsState()

    var selectedCategory by remember { mutableStateOf("all") }
    var search by remember { mutableStateOf("") }

    val micPermLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) voiceInputManager.startListening(langSpec.bcp47Locale)
    }

    DisposableEffect(Unit) {
        onDispose {
            voiceInputManager.destroyRecognizer()
            voiceOutputManager.stop()
        }
    }

    LaunchedEffect(languageCode) {
        onLoad(selectedCategory, search, languageCode)
    }

    LaunchedEffect(listenState) {
        if (listenState is VoiceListenState.Result) {
            val spoken = (listenState as VoiceListenState.Result).text
            search = spoken
            voiceInputManager.resetToIdle()
            onLoad(selectedCategory, spoken, languageCode)
        }
    }

    Scaffold(
        topBar = { AgriTopBar(title = "${strings.knowledgeTitle} (${langSpec.nativeName})", onBack = onBack) }
    ) { innerPadding ->
        PullToRefreshBox(
            isRefreshing = uiState.isLoading,
            onRefresh = { onLoad(selectedCategory, search, languageCode) },
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
            item {
                OutlinedTextField(
                    value = search,
                    onValueChange = {
                        search = it
                        onLoad(selectedCategory, it, languageCode)
                    },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Search or tap mic (e.g., germination, IPM, urea)") },
                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                    trailingIcon = {
                        IconButton(
                            onClick = {
                                val ok = ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                                if (ok) voiceInputManager.startListening(langSpec.bcp47Locale)
                                else micPermLauncher.launch(Manifest.permission.RECORD_AUDIO)
                            }
                        ) {
                            Icon(Icons.Default.Mic, contentDescription = "Voice search", tint = MaterialTheme.colorScheme.primary)
                        }
                    },
                    singleLine = true,
                    shape = RoundedCornerShape(14.dp)
                )
                Spacer(modifier = Modifier.height(8.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    KNOWLEDGE_CATEGORIES.forEach { (key, label) ->
                        FilterChip(
                            selected = selectedCategory == key,
                            onClick = {
                                selectedCategory = key
                                onLoad(key, search, languageCode)
                            },
                            label = { Text(label) }
                        )
                    }
                }
            }

            if (uiState.fromCache) {
                item {
                    StatusBanner(
                        text = uiState.cacheNotice ?: strings.offlineBanner,
                        isWarning = true
                    )
                }
            }
            if (uiState.isLoading) {
                item { CircularProgressIndicator() }
            }
            uiState.errorMessage?.let { err ->
                item { StatusBanner(text = err, isError = true) }
            }

            items(uiState.articles, key = { it.id }) { art ->
                AgriSectionCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = art.categoryLabel,
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.primary
                        )
                        IconButton(
                            onClick = {
                                val speech = "${art.title}. ${art.summary}. ${art.keySteps.joinToString(". ")}"
                                voiceOutputManager.speak(speech, langSpec.bcp47Locale, voiceSpeed)
                            }
                        ) {
                            Icon(Icons.AutoMirrored.Filled.VolumeUp, contentDescription = "Listen", tint = MaterialTheme.colorScheme.primary)
                        }
                    }
                    Text(art.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(art.summary, style = MaterialTheme.typography.bodyMedium)
                    Spacer(modifier = Modifier.height(8.dp))
                    art.keySteps.forEach { step ->
                        Text("• $step", style = MaterialTheme.typography.bodyMedium)
                        Spacer(modifier = Modifier.height(3.dp))
                    }
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(
                        text = "Crops: ${art.cropsApplicable.joinToString(", ")}",
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "Source: ${art.source} • Updated: ${art.updatedAt}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
        }
    }
}
