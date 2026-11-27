package com.agrivoice.ai.ui.screens

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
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
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material.icons.filled.GraphicEq
import androidx.compose.material.icons.filled.StopCircle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.material3.AssistChip
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.agrivoice.ai.data.local.ConversationEntity
import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.AnimatedMicButton
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.ui.theme.OutlineSoft
import com.agrivoice.ai.ui.viewmodel.VoiceAssistantUiState
import com.agrivoice.ai.voice.AudioClipRecorder
import com.agrivoice.ai.voice.TtsStatus
import com.agrivoice.ai.voice.VoiceInputManager
import com.agrivoice.ai.voice.VoiceListenState
import com.agrivoice.ai.voice.VoiceOutputManager
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import java.io.File

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun VoiceAssistantScreen(
    languageCode: String,
    autoSpeak: Boolean,
    voiceSpeed: Float,
    messages: List<ConversationEntity>,
    uiState: VoiceAssistantUiState,
    voiceInputManager: VoiceInputManager,
    voiceOutputManager: VoiceOutputManager,
    onSelectLanguage: (String) -> Unit,
    onSyncHistory: () -> Unit,
    onSendQuestion: (question: String, inputMode: String) -> Unit,
    onTranscribeAudioClip: (audioFile: File, languageCode: String) -> Unit,
    onClearHistory: () -> Unit,
    onConsumeSpokenEvent: () -> Unit,
    onDismissError: () -> Unit,
    onOpenServerSettings: () -> Unit = {},
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val strings = LocalizedStrings.forLanguage(languageCode)
    val langSpec = LanguageRegistry.findByCode(languageCode)
    val listenState by voiceInputManager.state.collectAsState()
    val isSpeaking by voiceOutputManager.isSpeaking.collectAsState()
    val ttsNotice by voiceOutputManager.ttsNotice.collectAsState()
    val ttsStatus by voiceOutputManager.ttsStatus.collectAsState()

    val nativeSttAvailable = remember { voiceInputManager.isAvailable() }
    val audioRecorder = remember { AudioClipRecorder(context) }
    var isRecordingFallback by remember { mutableStateOf(false) }

    var typedText by remember { mutableStateOf("") }
    var lastSpokenAnswerKey by remember { mutableStateOf<String?>(null) }
    val listState = rememberLazyListState()
    val gson = remember { Gson() }
    val listType = remember { object : TypeToken<List<String>>() {}.type }

    val micPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            voiceOutputManager.stop()
            if (nativeSttAvailable) {
                voiceInputManager.startListening(langSpec.bcp47Locale)
            } else {
                isRecordingFallback = audioRecorder.startRecording() != null
            }
        }
    }

    LaunchedEffect(Unit) {
        onSyncHistory()
    }

    DisposableEffect(Unit) {
        onDispose {
            voiceInputManager.destroyRecognizer()
            audioRecorder.stopAndRelease()
        }
    }

    LaunchedEffect(listenState) {
        if (listenState is VoiceListenState.Result) {
            val spoken = (listenState as VoiceListenState.Result).text
            voiceInputManager.resetToIdle()
            onSendQuestion(spoken, "voice")
        }
    }

    // Speak the complete backend-generated answer aloud in the farmer's selected language (at most once per answer)
    LaunchedEffect(uiState.latestAnswerToSpeak) {
        val ans = uiState.latestAnswerToSpeak
        if (ans != null) {
            val answerKey = "${ans.sessionId}:${ans.languageCode}:${ans.answerText.hashCode()}"
            if (autoSpeak && answerKey != lastSpokenAnswerKey) {
                lastSpokenAnswerKey = answerKey
                val fullSpeech = buildString {
                    append(ans.answerText)
                    if (ans.followUpQuestions.isNotEmpty()) {
                        append(" ")
                        append(ans.followUpQuestions.joinToString(" "))
                    }
                }
                voiceOutputManager.speak(
                    text = fullSpeech,
                    bcp47Locale = ans.bcp47Locale,
                    speechRate = voiceSpeed
                )
            }
            onConsumeSpokenEvent()
        }
    }

    LaunchedEffect(messages.size) {
        if (messages.isNotEmpty()) {
            listState.animateScrollToItem(messages.lastIndex)
        }
    }

    val isListening = listenState is VoiceListenState.Listening || isRecordingFallback

    Scaffold(
        topBar = {
            AgriTopBar(
                title = "${strings.voiceAssistantTitle} (${langSpec.nativeName})",
                onBack = {
                    voiceOutputManager.stop()
                    onBack()
                },
                actions = {
                    if (isSpeaking) {
                        IconButton(onClick = { voiceOutputManager.stop() }) {
                            Icon(Icons.Default.StopCircle, contentDescription = strings.stopSpeakingLabel, tint = Color.White)
                        }
                    }
                    IconButton(onClick = {
                        voiceOutputManager.stop()
                        onClearHistory()
                    }) {
                        Icon(Icons.Default.DeleteOutline, contentDescription = strings.clearHistoryLabel, tint = Color.White)
                    }
                }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(horizontal = 14.dp, vertical = 8.dp)
        ) {
            // Inline Priority Language Switcher (Telugu / Hindi / English)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                listOf("te" to "తెలుగు", "hi" to "हिन्दी", "en" to "English").forEach { (code, label) ->
                    FilterChip(
                        selected = languageCode == code,
                        onClick = {
                            voiceOutputManager.stop()
                            onSelectLanguage(code)
                        },
                        label = { Text(label) }
                    )
                }
            }

            if (isSpeaking) {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.primaryContainer,
                    modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Default.GraphicEq, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimaryContainer)
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                "Speaking in ${langSpec.englishName}...",
                                fontWeight = FontWeight.SemiBold,
                                color = MaterialTheme.colorScheme.onPrimaryContainer
                            )
                        }
                        OutlinedButton(onClick = { voiceOutputManager.stop() }) {
                            Text(strings.stopSpeakingLabel)
                        }
                    }
                }
            }

            if (ttsStatus is TtsStatus.Error) {
                StatusBanner(text = (ttsStatus as TtsStatus.Error).message, isWarning = true)
                Spacer(modifier = Modifier.height(4.dp))
            }
            ttsNotice?.let {
                StatusBanner(text = it, isWarning = true)
                Spacer(modifier = Modifier.height(4.dp))
            }
            uiState.errorMessage?.let { err ->
                StatusBanner(text = err, isError = true)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    val lastUserQuestion = messages.lastOrNull { it.role == "user" }?.messageText
                    if (!lastUserQuestion.isNullOrBlank()) {
                        TextButton(onClick = { onSendQuestion(lastUserQuestion, "text") }) { Text("Retry") }
                    }
                    TextButton(onClick = onOpenServerSettings) { Text("Server Settings") }
                    TextButton(onClick = onDismissError) { Text("Dismiss") }
                }
            }
            if (listenState is VoiceListenState.Error) {
                StatusBanner(text = (listenState as VoiceListenState.Error).message, isWarning = true)
                Spacer(modifier = Modifier.height(4.dp))
            }
            if (!nativeSttAvailable) {
                StatusBanner(
                    text = "Native speech recognition is unavailable on this device. Tapping the mic uses Audio Recorder fallback (or type below).",
                    isWarning = true
                )
                Spacer(modifier = Modifier.height(4.dp))
            }

            // Conversation list
            LazyColumn(
                state = listState,
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                if (messages.isEmpty()) {
                    item {
                        Surface(
                            shape = RoundedCornerShape(16.dp),
                            color = MaterialTheme.colorScheme.primaryContainer,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.padding(16.dp)) {
                                Text(
                                    text = strings.homeGreeting,
                                    style = MaterialTheme.typography.titleMedium,
                                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                                    fontWeight = FontWeight.Bold
                                )
                                Spacer(modifier = Modifier.height(8.dp))
                                Text(
                                    "Try asking:",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onPrimaryContainer
                                )
                                Spacer(modifier = Modifier.height(6.dp))
                                AssistChip(
                                    onClick = { onSendQuestion(strings.sampleQuestionCotton, "text") },
                                    label = { Text(strings.sampleQuestionCotton) }
                                )
                            }
                        }
                    }
                }

                items(messages, key = { it.id }) { msg ->
                    val isUser = msg.role == "user"
                    val followUps: List<String> = remember(msg.followUpQuestionsJson) {
                        try {
                            gson.fromJson(msg.followUpQuestionsJson, listType) ?: emptyList()
                        } catch (e: Exception) {
                            android.util.Log.w("VoiceAssistantScreen", "Malformed followUpQuestionsJson", e)
                            emptyList()
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = if (isUser) Arrangement.End else Arrangement.Start
                    ) {
                        Surface(
                            shape = RoundedCornerShape(16.dp),
                            color = if (isUser) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surface,
                            border = if (isUser) null else BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                            modifier = Modifier.fillMaxWidth(0.92f)
                        ) {
                            Column(modifier = Modifier.padding(12.dp)) {
                                Text(
                                    text = msg.messageText,
                                    style = MaterialTheme.typography.bodyLarge,
                                    color = if (isUser) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface
                                )

                                if (!isUser) {
                                    Spacer(modifier = Modifier.height(6.dp))
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        msg.confidenceNote?.takeIf { it.isNotBlank() }?.let { note ->
                                            Text(
                                                text = note,
                                                style = MaterialTheme.typography.bodySmall,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                                modifier = Modifier.weight(1f)
                                            )
                                        }
                                        IconButton(
                                            onClick = {
                                                val replayText = buildString {
                                                    append(msg.messageText)
                                                    if (followUps.isNotEmpty()) {
                                                        append(" ")
                                                        append(followUps.joinToString(" "))
                                                    }
                                                }
                                                voiceOutputManager.speak(
                                                    replayText,
                                                    LanguageRegistry.findByCode(msg.languageCode).bcp47Locale,
                                                    voiceSpeed
                                                )
                                            }
                                        ) {
                                            Icon(
                                                Icons.AutoMirrored.Filled.VolumeUp,
                                                contentDescription = "Replay Response",
                                                tint = MaterialTheme.colorScheme.primary
                                            )
                                        }
                                    }

                                    if (followUps.isNotEmpty()) {
                                        Spacer(modifier = Modifier.height(6.dp))
                                        Text(
                                            text = "Quick Replies / Follow-up:",
                                            style = MaterialTheme.typography.labelMedium,
                                            fontWeight = FontWeight.Bold,
                                            color = MaterialTheme.colorScheme.primary
                                        )
                                        Spacer(modifier = Modifier.height(4.dp))
                                        FlowRow(
                                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                                            verticalArrangement = Arrangement.spacedBy(4.dp)
                                        ) {
                                            followUps.forEach { q ->
                                                AssistChip(
                                                    onClick = {
                                                        if (q.trim().endsWith("?") || q.trim().endsWith("ా?")) {
                                                            // It's a question from the assistant; help the user start typing an answer
                                                            typedText = ""
                                                        } else {
                                                            // It's a suggested farmer answer chip -> send directly!
                                                            onSendQuestion(q, "text")
                                                        }
                                                    },
                                                    label = { Text(q) }
                                                )
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                if (uiState.isLoading || uiState.isTranscribingAudio) {
                    item {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier.padding(8.dp)
                        ) {
                            CircularProgressIndicator(strokeWidth = 2.dp, modifier = Modifier.height(20.dp).width(20.dp))
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                if (uiState.isTranscribingAudio) "Transcribing audio..." else "Thinking...",
                                style = MaterialTheme.typography.bodyMedium
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            if (listenState is VoiceListenState.Listening) {
                val partial = (listenState as VoiceListenState.Listening).partialText
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.primaryContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = if (partial.isBlank()) strings.listeningPrompt else partial,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                        modifier = Modifier.padding(10.dp),
                        fontWeight = FontWeight.Medium
                    )
                }
                Spacer(modifier = Modifier.height(8.dp))
            } else if (isRecordingFallback) {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.primaryContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = "Recording audio clip... Tap Stop when finished.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                        modifier = Modifier.padding(10.dp),
                        fontWeight = FontWeight.Medium
                    )
                }
                Spacer(modifier = Modifier.height(8.dp))
            }

            // Large animated mic button
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.Center
            ) {
                AnimatedMicButton(
                    isListening = isListening,
                    label = if (isListening) "Tap to Stop" else strings.tapAndSpeak,
                    size = 78.dp,
                    onClick = {
                        if (uiState.isLoading || uiState.isTranscribingAudio) return@AnimatedMicButton
                        if (isRecordingFallback) {
                            isRecordingFallback = false
                            val recorded = audioRecorder.stopRecording()
                            if (recorded != null) {
                                onTranscribeAudioClip(recorded, languageCode)
                            }
                        } else if (listenState is VoiceListenState.Listening) {
                            voiceInputManager.stopListening()
                        } else {
                            val hasMic = ContextCompat.checkSelfPermission(
                                context,
                                Manifest.permission.RECORD_AUDIO
                            ) == PackageManager.PERMISSION_GRANTED
                            if (hasMic) {
                                voiceOutputManager.stop()
                                if (nativeSttAvailable) {
                                    voiceInputManager.startListening(langSpec.bcp47Locale)
                                } else {
                                    isRecordingFallback = audioRecorder.startRecording() != null
                                }
                            } else {
                                micPermLauncher.launch(Manifest.permission.RECORD_AUDIO)
                            }
                        }
                    }
                )
            }

            Spacer(modifier = Modifier.height(8.dp))

            // Manual typing backup
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                OutlinedTextField(
                    value = typedText,
                    onValueChange = { typedText = it },
                    modifier = Modifier.weight(1f),
                    placeholder = { Text(strings.speakOrTypeHint) },
                    maxLines = 2,
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                    keyboardActions = KeyboardActions(
                        onSend = {
                            val q = typedText.trim()
                            if (q.isNotEmpty() && !uiState.isLoading) {
                                typedText = ""
                                onSendQuestion(q, "text")
                            }
                        }
                    ),
                    shape = RoundedCornerShape(14.dp)
                )
                Spacer(modifier = Modifier.width(8.dp))
                IconButton(
                    enabled = !uiState.isLoading,
                    onClick = {
                        val q = typedText.trim()
                        if (q.isNotEmpty()) {
                            typedText = ""
                            onSendQuestion(q, "text")
                        }
                    }
                ) {
                    Icon(Icons.AutoMirrored.Filled.Send, contentDescription = strings.sendLabel, tint = MaterialTheme.colorScheme.primary)
                }
            }
        }
    }
}
