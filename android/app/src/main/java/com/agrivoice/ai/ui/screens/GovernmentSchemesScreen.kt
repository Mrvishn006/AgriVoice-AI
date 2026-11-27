package com.agrivoice.ai.ui.screens

import android.content.Intent
import android.net.Uri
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
import androidx.compose.material.icons.automirrored.filled.OpenInNew
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.viewmodel.SchemesUiState
import com.agrivoice.ai.voice.VoiceOutputManager

private val SCHEME_CATEGORIES = listOf(
    "all" to "All",
    "Income Support" to "Income Support",
    "Crop Insurance" to "Crop Insurance",
    "Credit" to "Credit / KCC",
    "Soil" to "Soil Health",
    "Irrigation" to "Irrigation",
    "Market Access" to "e-NAM Market"
)

@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
fun GovernmentSchemesScreen(
    languageCode: String,
    voiceSpeed: Float,
    uiState: SchemesUiState,
    voiceOutputManager: VoiceOutputManager,
    onLoad: (category: String?, query: String?) -> Unit,
    onAskAboutScheme: (schemeName: String) -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val strings = LocalizedStrings.forLanguage(languageCode)
    val langSpec = LanguageRegistry.findByCode(languageCode)
    var search by remember { mutableStateOf("") }
    var selectedCategory by remember { mutableStateOf("all") }
    var linkError by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        if (uiState.schemes.isEmpty()) onLoad(null, null)
    }

    DisposableEffect(Unit) {
        onDispose { voiceOutputManager.stop() }
    }

    Scaffold(
        topBar = { AgriTopBar(title = strings.schemesTitle, onBack = onBack) }
    ) { innerPadding ->
        PullToRefreshBox(
            isRefreshing = uiState.isLoading,
            onRefresh = { onLoad(selectedCategory, search) },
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
                        onLoad(selectedCategory, it)
                    },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Search PM-KISAN, PMFBY, KCC, Soil Health...") },
                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                    singleLine = true,
                    shape = RoundedCornerShape(14.dp)
                )
                Spacer(modifier = Modifier.height(8.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SCHEME_CATEGORIES.forEach { (catKey, label) ->
                        FilterChip(
                            selected = selectedCategory == catKey,
                            onClick = {
                                selectedCategory = catKey
                                onLoad(catKey, search)
                            },
                            label = { Text(label) }
                        )
                    }
                }
            }

            linkError?.let { err ->
                item { StatusBanner(text = err, isWarning = true) }
            }
            if (uiState.fromCache) {
                item { StatusBanner(text = uiState.cacheNotice ?: strings.offlineBanner, isWarning = true) }
            }
            if (uiState.isLoading) {
                item { CircularProgressIndicator() }
            }
            uiState.errorMessage?.let { err ->
                item { StatusBanner(text = err, isError = true) }
            }

            items(uiState.schemes, key = { it.id }) { scheme ->
                AgriSectionCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "${scheme.category} • Last Verified: ${scheme.lastVerified}",
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.weight(1f)
                        )
                        IconButton(
                            onClick = {
                                val speech = "${scheme.name}. ${scheme.summary}. Benefits: ${scheme.benefits.joinToString(". ")}"
                                voiceOutputManager.speak(speech, langSpec.bcp47Locale, voiceSpeed)
                            }
                        ) {
                            Icon(Icons.AutoMirrored.Filled.VolumeUp, contentDescription = "Listen", tint = MaterialTheme.colorScheme.primary)
                        }
                    }
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(scheme.name, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Text(scheme.ministryOrState, style = MaterialTheme.typography.bodySmall)
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(scheme.summary, style = MaterialTheme.typography.bodyMedium)

                    Spacer(modifier = Modifier.height(8.dp))
                    Text("Eligibility", fontWeight = FontWeight.Bold)
                    scheme.eligibility.forEach { Text("• $it", style = MaterialTheme.typography.bodyMedium) }

                    Spacer(modifier = Modifier.height(6.dp))
                    Text("Benefits", fontWeight = FontWeight.Bold)
                    scheme.benefits.forEach { Text("• $it", style = MaterialTheme.typography.bodyMedium) }

                    Spacer(modifier = Modifier.height(6.dp))
                    Text("Required Documents", fontWeight = FontWeight.Bold)
                    scheme.requiredDocuments.forEach { Text("• $it", style = MaterialTheme.typography.bodyMedium) }

                    Spacer(modifier = Modifier.height(6.dp))
                    Text("How to Apply", fontWeight = FontWeight.Bold)
                    scheme.applicationSteps.forEachIndexed { i, step ->
                        Text("${i + 1}. $step", style = MaterialTheme.typography.bodyMedium)
                    }

                    Spacer(modifier = Modifier.height(10.dp))
                    OutlinedButton(
                        onClick = {
                            try {
                                linkError = null
                                val intent = Intent(Intent.ACTION_VIEW, Uri.parse(scheme.officialUrl))
                                context.startActivity(intent)
                            } catch (e: Exception) {
                                android.util.Log.w("GovernmentSchemesScreen", "Unable to open scheme URL ${scheme.officialUrl}", e)
                                linkError = "No web browser app available to open ${scheme.officialUrl}."
                            }
                        },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Icon(Icons.AutoMirrored.Filled.OpenInNew, contentDescription = null)
                        Text("  Open Official Portal (${scheme.officialUrl})")
                    }
                    Spacer(modifier = Modifier.height(6.dp))
                    OutlinedButton(
                        onClick = { onAskAboutScheme(scheme.shortName) },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Icon(Icons.Default.Mic, contentDescription = null)
                        Spacer(modifier = Modifier.width(6.dp))
                        Text("Ask Voice Assistant About ${scheme.shortName}")
                    }
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "Eligibility requires official document & land record verification on the government portal.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
        }
    }
}
