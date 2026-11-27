package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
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
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.data.remote.LanguageInfoDto
import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.localization.SupportedLanguage
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.ui.theme.OutlineSoft
import com.agrivoice.ai.voice.VoiceOutputManager

@Composable
fun LanguageSelectionScreen(
    selectedLanguageCode: String,
    remoteLanguages: List<LanguageInfoDto>,
    voiceOutputManager: VoiceOutputManager,
    showBackButton: Boolean,
    onLoadRemoteLanguages: () -> Unit,
    onSelectLanguage: (String) -> Unit,
    onContinue: () -> Unit,
    onBack: () -> Unit
) {
    val strings = LocalizedStrings.forLanguage(selectedLanguageCode)
    var search by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        onLoadRemoteLanguages()
    }

    val mergedLanguages = remember(remoteLanguages) {
        if (remoteLanguages.isEmpty()) {
            LanguageRegistry.allLanguages
        } else {
            remoteLanguages.map {
                SupportedLanguage(
                    code = it.code,
                    bcp47Locale = it.bcp47Locale,
                    englishName = it.nameEn,
                    nativeName = it.nativeName,
                    isPriorityTested = it.priorityTested,
                    isUiLocalized = it.uiLocalized,
                    supportNote = it.speechSupportNote
                )
            }
        }
    }

    val filtered = remember(search, mergedLanguages) {
        val q = search.trim()
        if (q.isEmpty()) mergedLanguages
        else mergedLanguages.filter {
            it.englishName.contains(q, ignoreCase = true) ||
                it.nativeName.contains(q, ignoreCase = true) ||
                it.code.contains(q, ignoreCase = true)
        }
    }

    val priority = filtered.filter { it.isPriorityTested }
    val configurable = filtered.filterNot { it.isPriorityTested }
    val selectedSpec = LanguageRegistry.findByCode(selectedLanguageCode)
    val selectedVoiceReady = remember(selectedLanguageCode) {
        voiceOutputManager.isLanguageAvailable(selectedSpec.bcp47Locale)
    }

    Scaffold(
        topBar = {
            AgriTopBar(
                title = strings.chooseLanguageTitle,
                onBack = if (showBackButton) onBack else null
            )
        },
        bottomBar = {
            Button(
                onClick = onContinue,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp)
                    .height(54.dp),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
            ) {
                Text(strings.continueLabel, style = MaterialTheme.typography.titleMedium)
            }
        }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            item {
                Spacer(modifier = Modifier.height(6.dp))
                OutlinedTextField(
                    value = search,
                    onValueChange = { search = it },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Search among 22 Indian languages + English") },
                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                    singleLine = true,
                    shape = RoundedCornerShape(14.dp)
                )
                Spacer(modifier = Modifier.height(8.dp))
                if (!selectedVoiceReady) {
                    StatusBanner(
                        text = "Note: Your phone's Text-to-Speech voice pack for ${selectedSpec.englishName} (${selectedSpec.bcp47Locale}) may need downloading in Android Settings -> Text-to-Speech. Text responses will still display in ${selectedSpec.nativeName}.",
                        isWarning = true
                    )
                }
            }

            if (priority.isNotEmpty()) {
                item {
                    Text(
                        text = "Tested Priority Languages",
                        style = MaterialTheme.typography.titleMedium,
                        color = AgriGreenPrimary,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(top = 6.dp)
                    )
                }
                items(priority, key = { it.code }) { lang ->
                    LanguageRowCard(
                        lang = lang,
                        selected = lang.code == selectedLanguageCode,
                        voiceInstalled = voiceOutputManager.isLanguageAvailable(lang.bcp47Locale),
                        onClick = { onSelectLanguage(lang.code) }
                    )
                }
            }

            if (configurable.isNotEmpty()) {
                item {
                    Text(
                        text = "Additional Scheduled Indian Languages (Configurable Speech)",
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(top = 8.dp)
                    )
                }
                items(configurable, key = { it.code }) { lang ->
                    LanguageRowCard(
                        lang = lang,
                        selected = lang.code == selectedLanguageCode,
                        voiceInstalled = voiceOutputManager.isLanguageAvailable(lang.bcp47Locale),
                        onClick = { onSelectLanguage(lang.code) }
                    )
                }
            }

            item { Spacer(modifier = Modifier.height(12.dp)) }
        }
    }
}

@Composable
private fun LanguageRowCard(
    lang: SupportedLanguage,
    selected: Boolean,
    voiceInstalled: Boolean,
    onClick: () -> Unit
) {
    Card(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface
        ),
        border = BorderStroke(
            width = if (selected) 2.dp else 1.dp,
            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "${lang.nativeName} (${lang.englishName})",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = lang.supportNote + if (voiceInstalled) " • Device TTS Ready" else "",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            if (selected) {
                Icon(
                    imageVector = Icons.Default.CheckCircle,
                    contentDescription = "Selected",
                    tint = MaterialTheme.colorScheme.primary
                )
            } else if (lang.isPriorityTested) {
                AssistChip(onClick = onClick, label = { Text("Tested") })
            }
        }
    }
}
