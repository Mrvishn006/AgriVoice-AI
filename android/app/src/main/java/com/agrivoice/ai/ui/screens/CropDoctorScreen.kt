package com.agrivoice.ai.ui.screens

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri
import android.util.Log
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.StopCircle
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import coil.compose.rememberAsyncImagePainter
import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.AnimatedMicButton
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.viewmodel.CropDoctorUiState
import com.agrivoice.ai.voice.VoiceInputManager
import com.agrivoice.ai.voice.VoiceListenState
import com.agrivoice.ai.voice.VoiceOutputManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream

private fun copyAndCompressToTempFile(context: Context, uri: Uri): File? {
    return try {
        val rawFile = File(context.cacheDir, "crop_raw_${System.currentTimeMillis()}.jpg")
        context.contentResolver.openInputStream(uri)?.use { input ->
            FileOutputStream(rawFile).use { output -> input.copyTo(output) }
        }
        val compressed = compressImageFile(context, rawFile)
        if (compressed != null && compressed.absolutePath != rawFile.absolutePath) {
            rawFile.delete()
        }
        compressed ?: rawFile
    } catch (e: Exception) {
        Log.w("CropDoctorScreen", "Failed to copy selected image URI", e)
        null
    }
}

private fun compressImageFile(context: Context, sourceFile: File, maxDim: Int = 1280): File? {
    return try {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(sourceFile.absolutePath, bounds)
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return sourceFile

        var sample = 1
        while (bounds.outWidth / sample > maxDim || bounds.outHeight / sample > maxDim) {
            sample *= 2
        }
        val decodeOpts = BitmapFactory.Options().apply { inSampleSize = sample }
        val decoded = BitmapFactory.decodeFile(sourceFile.absolutePath, decodeOpts) ?: return sourceFile

        val orientation = try {
            ExifInterface(sourceFile.absolutePath).getAttributeInt(
                ExifInterface.TAG_ORIENTATION,
                ExifInterface.ORIENTATION_NORMAL
            )
        } catch (_: Exception) {
            ExifInterface.ORIENTATION_NORMAL
        }
        val matrix = Matrix()
        when (orientation) {
            ExifInterface.ORIENTATION_ROTATE_90 -> matrix.postRotate(90f)
            ExifInterface.ORIENTATION_ROTATE_180 -> matrix.postRotate(180f)
            ExifInterface.ORIENTATION_ROTATE_270 -> matrix.postRotate(270f)
            ExifInterface.ORIENTATION_FLIP_HORIZONTAL -> matrix.postScale(-1f, 1f)
            ExifInterface.ORIENTATION_FLIP_VERTICAL -> matrix.postScale(1f, -1f)
        }
        val oriented = if (!matrix.isIdentity) {
            val rotated = Bitmap.createBitmap(decoded, 0, 0, decoded.width, decoded.height, matrix, true)
            if (rotated != decoded) decoded.recycle()
            rotated
        } else {
            decoded
        }

        val outFile = File(context.cacheDir, "crop_upload_${System.currentTimeMillis()}.jpg")
        FileOutputStream(outFile).use { out ->
            oriented.compress(Bitmap.CompressFormat.JPEG, 82, out)
        }
        oriented.recycle()
        outFile
    } catch (e: Exception) {
        Log.w("CropDoctorScreen", "Image compression skipped; using original file", e)
        sourceFile
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun CropDoctorScreen(
    languageCode: String,
    defaultCrop: String,
    autoSpeak: Boolean,
    voiceSpeed: Float,
    uiState: CropDoctorUiState,
    voiceInputManager: VoiceInputManager,
    voiceOutputManager: VoiceOutputManager,
    onLoadHistory: () -> Unit,
    onAnalyze: (
        imageFile: File,
        cropType: String?,
        cropAgeDays: String?,
        symptoms: String?,
        affectedArea: String?,
        offlineOnly: Boolean
    ) -> Unit,
    onAskConsultation: (question: String) -> Unit,
    onConsumeConsultSpeech: () -> Unit,
    onDeleteRecord: (analysisId: Long) -> Unit = {},
    onClearResult: () -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val strings = LocalizedStrings.forLanguage(languageCode)
    val langSpec = LanguageRegistry.findByCode(languageCode)
    val listenState by voiceInputManager.state.collectAsState()
    val isSpeaking by voiceOutputManager.isSpeaking.collectAsState()

    val ioScope = rememberCoroutineScope()
    var selectedUri by remember { mutableStateOf<Uri?>(null) }
    var selectedFile by remember { mutableStateOf<File?>(null) }
    var pendingCameraUri by remember { mutableStateOf<Uri?>(null) }
    var pendingCameraFile by remember { mutableStateOf<File?>(null) }
    var consultText by rememberSaveable { mutableStateOf("") }
    var lastSpokenConsultKey by remember { mutableStateOf<String?>(null) }

    val initialCropFilter = remember(defaultCrop) {
        val visualCrops = listOf("tomato", "potato", "maize", "corn", "chilli", "paddy", "rice", "pepper", "soy", "apple", "grape", "peach", "cherry", "strawberry", "blueberry", "raspberry", "squash")
        if (visualCrops.any { defaultCrop.contains(it, ignoreCase = true) }) defaultCrop else ""
    }
    var cropType by rememberSaveable { mutableStateOf(initialCropFilter) }
    var cropAge by rememberSaveable { mutableStateOf("") }
    var symptoms by rememberSaveable { mutableStateOf("") }
    var affectedArea by rememberSaveable { mutableStateOf("") }

    val consultMicPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            voiceOutputManager.stop()
            voiceInputManager.startListening(langSpec.bcp47Locale)
        }
    }

    LaunchedEffect(Unit) {
        onLoadHistory()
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
            onAskConsultation(spoken)
        }
    }

    LaunchedEffect(uiState.latestConsultToSpeak) {
        val ans = uiState.latestConsultToSpeak
        if (ans != null) {
            val key = "${ans.sessionId}:${ans.answerText.hashCode()}"
            if (autoSpeak && key != lastSpokenConsultKey) {
                lastSpokenConsultKey = key
                voiceOutputManager.speak(ans.answerText, ans.bcp47Locale, voiceSpeed)
            }
            onConsumeConsultSpeech()
        }
    }

    val galleryLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) {
            selectedUri = uri
            onClearResult()
            ioScope.launch {
                val prepared = withContext(Dispatchers.IO) { copyAndCompressToTempFile(context, uri) }
                selectedFile = prepared
            }
        }
    }

    val cameraLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { success ->
        val camUri = pendingCameraUri
        val camFile = pendingCameraFile
        if (success && camUri != null && camFile != null) {
            selectedUri = camUri
            onClearResult()
            ioScope.launch {
                val prepared = withContext(Dispatchers.IO) {
                    val out = compressImageFile(context, camFile)
                    if (out != null && out.absolutePath != camFile.absolutePath) camFile.delete()
                    out ?: camFile
                }
                selectedFile = prepared
            }
        }
    }

    fun launchCamera() {
        val file = File(context.cacheDir, "crop_cam_${System.currentTimeMillis()}.jpg")
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        pendingCameraFile = file
        pendingCameraUri = uri
        cameraLauncher.launch(uri)
    }

    val cameraPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) launchCamera()
    }

    Scaffold(
        topBar = { AgriTopBar(title = strings.cropDoctorTitle, onBack = onBack) }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            StatusBanner(
                text = "Crop Doctor provides preliminary AI triage only—never a confirmed diagnosis. Always consult a local KVK or agriculture officer before spraying.",
                isWarning = true
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Button(
                    onClick = {
                        val hasCam = ContextCompat.checkSelfPermission(
                            context,
                            Manifest.permission.CAMERA
                        ) == PackageManager.PERMISSION_GRANTED
                        if (hasCam) launchCamera() else cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
                    },
                    modifier = Modifier.weight(1f),
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
                ) {
                    Icon(Icons.Default.CameraAlt, contentDescription = null)
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Camera")
                }

                OutlinedButton(
                    onClick = {
                        galleryLauncher.launch(
                            PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)
                        )
                    },
                    modifier = Modifier.weight(1f)
                ) {
                    Icon(Icons.Default.PhotoLibrary, contentDescription = null)
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Photo Picker")
                }
            }

            selectedUri?.let { uri ->
                Column {
                    Image(
                        painter = rememberAsyncImagePainter(uri),
                        contentDescription = "Selected crop photo",
                        contentScale = ContentScale.Crop,
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(210.dp)
                            .clip(RoundedCornerShape(16.dp))
                    )
                    TextButton(
                        onClick = {
                            selectedUri = null
                            selectedFile = null
                            onClearResult()
                        }
                    ) {
                        Icon(Icons.Default.Clear, contentDescription = null)
                        Text(" Clear Photo")
                    }
                }
            }

            AgriSectionCard {
                Text(
                    "Crop Details (Select Crop if Uncertain)",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Spacer(modifier = Modifier.height(6.dp))
                androidx.compose.foundation.layout.FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    listOf("Auto", "Tomato", "Potato", "Maize (Corn)", "Chilli", "Paddy (Rice)", "Cotton", "Wheat", "Groundnut").forEach { chip ->
                        val selected = (chip == "Auto" && cropType.isBlank()) || cropType.equals(chip, ignoreCase = true)
                        androidx.compose.material3.FilterChip(
                            selected = selected,
                            onClick = { cropType = if (chip == "Auto") "" else chip },
                            label = { Text(chip) }
                        )
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = cropType,
                    onValueChange = { cropType = it },
                    label = { Text("Crop Name (e.g., Cotton, Paddy, Chilli)") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = cropAge,
                    onValueChange = { cropAge = it },
                    label = { Text("Crop Age in Days (e.g., 45)") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = symptoms,
                    onValueChange = { symptoms = it },
                    label = { Text("Symptoms (e.g., Yellow lower leaves, spots)") },
                    modifier = Modifier.fillMaxWidth()
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = affectedArea,
                    onValueChange = { affectedArea = it },
                    label = { Text("Affected Area (e.g., Few plants / 1 acre patch)") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )
                Spacer(modifier = Modifier.height(12.dp))
                Button(
                    onClick = {
                        selectedFile?.let { file ->
                            onAnalyze(file, cropType, cropAge, symptoms, affectedArea, false)
                        }
                    },
                    enabled = selectedFile != null && !uiState.isAnalyzing,
                    modifier = Modifier.fillMaxWidth().height(50.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
                ) {
                    if (uiState.isAnalyzing) {
                        CircularProgressIndicator(strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Analyzing safely...")
                    } else {
                        Text("Analyze Crop Photo")
                    }
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedButton(
                    onClick = {
                        selectedFile?.let { file ->
                            onAnalyze(file, cropType, cropAge, symptoms, affectedArea, true)
                        }
                    },
                    enabled = selectedFile != null && !uiState.isAnalyzing,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Scan Offline (On-Device ONNX Model)")
                }
            }

            uiState.errorMessage?.let { err ->
                StatusBanner(text = err, isError = true)
            }

            uiState.result?.let { res ->
                val modelLabel = when (res.providerUsed) {
                    "android_offline_onnx_mobilenetv3" -> "Offline On-Device ONNX"
                    "local_onnx_mobilenetv3" -> "Open-Source ONNX Model"
                    "android_offline_safe_triage" -> "Offline Safe Triage"
                    else -> if (res.isLiveAi) "Vision AI" else "Safe Triage Fallback"
                }
                AgriSectionCard(
                    containerColor = if (res.recommendExpert || res.isUncertain) MaterialTheme.colorScheme.tertiaryContainer else MaterialTheme.colorScheme.primaryContainer
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "Confidence: ${res.confidenceLevel.uppercase()} (${(res.confidenceScore * 100).toInt()}%) • $modelLabel",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            modifier = Modifier.weight(1f)
                        )
                        IconButton(
                            onClick = {
                                val topCause = res.possibleCauses.firstOrNull()?.name ?: "Preliminary check"
                                val stepSummary = res.safeNextSteps.firstOrNull().orEmpty()
                                val speechText = "${res.cropType ?: "Crop"} analysis: $topCause. Confidence ${res.confidenceLevel}. $stepSummary"
                                voiceOutputManager.speak(speechText, langSpec.bcp47Locale, voiceSpeed)
                            }
                        ) {
                            Icon(Icons.AutoMirrored.Filled.VolumeUp, contentDescription = "Read diagnosis aloud")
                        }
                    }
                    res.uncertaintyReason?.let { reason ->
                        Spacer(modifier = Modifier.height(6.dp))
                        StatusBanner(text = reason, isWarning = true)
                    }
                    res.imageQualityNote?.let { qNote ->
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(text = qNote, style = MaterialTheme.typography.bodySmall)
                    }
                    if (!res.cropType.isNullOrBlank()) {
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = "Crop context: ${res.cropType}",
                            style = MaterialTheme.typography.bodySmall,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                    if (res.topCandidates.isNotEmpty()) {
                        Spacer(modifier = Modifier.height(6.dp))
                        Text("Top Visual Candidates:", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold)
                        res.topCandidates.take(3).forEachIndexed { idx, cand ->
                            Text(
                                "${idx + 1}. ${cand.crop} — ${cand.diseaseName} (${(cand.confidence * 100).toInt()}%)",
                                style = MaterialTheme.typography.bodySmall
                            )
                        }
                    }
                    if (res.recommendExpert) {
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = "Expert Recommendation: Verify with your nearest Krishi Vigyan Kendra (KVK) or State Agriculture Officer before spraying.",
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }

                AgriSectionCard {
                    Text("Possible Causes", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Spacer(modifier = Modifier.height(8.dp))
                    res.possibleCauses.forEach { cause ->
                        Text("• ${cause.name} (${cause.likelihood})", fontWeight = FontWeight.SemiBold)
                        Text(cause.reasoning, style = MaterialTheme.typography.bodyMedium)
                        Spacer(modifier = Modifier.height(6.dp))
                    }
                }

                if (res.followUpQuestions.isNotEmpty()) {
                    AgriSectionCard {
                        Text("Follow-Up Questions to Confirm", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Spacer(modifier = Modifier.height(6.dp))
                        res.followUpQuestions.forEach { q ->
                            Text("• $q", style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }

                AgriSectionCard {
                    Text("Recommended Safe Next Steps", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Spacer(modifier = Modifier.height(6.dp))
                    res.safeNextSteps.forEach { s -> Text("• $s", style = MaterialTheme.typography.bodyMedium) }
                    Spacer(modifier = Modifier.height(10.dp))
                    Text("Prevention Guidance", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Spacer(modifier = Modifier.height(6.dp))
                    res.preventionGuidance.forEach { p -> Text("• $p", style = MaterialTheme.typography.bodyMedium) }
                    Spacer(modifier = Modifier.height(10.dp))
                    Text(res.disclaimer, style = MaterialTheme.typography.bodySmall)
                }

                // Voice & Text Follow-Up Consultation About This Uploaded Photo
                AgriSectionCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            "Ask AI About This Photo (${langSpec.nativeName})",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            modifier = Modifier.weight(1f)
                        )
                        if (isSpeaking) {
                            IconButton(onClick = { voiceOutputManager.stop() }) {
                                Icon(Icons.Default.StopCircle, contentDescription = strings.stopSpeakingLabel, tint = MaterialTheme.colorScheme.primary)
                            }
                        }
                    }
                    Spacer(modifier = Modifier.height(6.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf(
                            "What disease does my plant have?",
                            "What should I do now?",
                            "Can I prevent this from happening again?"
                        ).forEach { promptQ ->
                            AssistChip(
                                onClick = { onAskConsultation(promptQ) },
                                label = { Text(promptQ) }
                            )
                        }
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    uiState.consultationMessages.forEach { turn ->
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = if (turn.isUser) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                            modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)
                        ) {
                            Row(
                                modifier = Modifier.padding(10.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = "${if (turn.isUser) "You" else "Crop Doctor"}: ${turn.text}",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = if (turn.isUser) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.weight(1f)
                                )
                                if (!turn.isUser) {
                                    IconButton(
                                        onClick = {
                                            voiceOutputManager.speak(
                                                turn.text,
                                                LanguageRegistry.findByCode(turn.languageCode).bcp47Locale,
                                                voiceSpeed
                                            )
                                        }
                                    ) {
                                        Icon(Icons.AutoMirrored.Filled.VolumeUp, contentDescription = "Listen", tint = MaterialTheme.colorScheme.primary)
                                    }
                                }
                            }
                        }
                    }
                    if (uiState.isConsulting) {
                        CircularProgressIndicator(strokeWidth = 2.dp)
                    }
                    uiState.consultationError?.let { cErr ->
                        StatusBanner(text = cErr, isError = true)
                    }
                    if (listenState is VoiceListenState.Listening) {
                        StatusBanner(text = strings.listeningPrompt)
                    } else if (listenState is VoiceListenState.Error) {
                        StatusBanner(text = (listenState as VoiceListenState.Error).message, isWarning = true)
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.Center
                    ) {
                        AnimatedMicButton(
                            isListening = listenState is VoiceListenState.Listening,
                            label = if (listenState is VoiceListenState.Listening) "Tap to Stop" else "Speak Follow-Up",
                            size = 64.dp,
                            onClick = {
                                if (uiState.isConsulting) return@AnimatedMicButton
                                if (listenState is VoiceListenState.Listening) {
                                    voiceInputManager.stopListening()
                                } else {
                                    val hasMic = ContextCompat.checkSelfPermission(
                                        context,
                                        Manifest.permission.RECORD_AUDIO
                                    ) == PackageManager.PERMISSION_GRANTED
                                    if (hasMic) {
                                        voiceOutputManager.stop()
                                        voiceInputManager.startListening(langSpec.bcp47Locale)
                                    } else {
                                        consultMicPermLauncher.launch(Manifest.permission.RECORD_AUDIO)
                                    }
                                }
                            }
                        )
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        OutlinedTextField(
                            value = consultText,
                            onValueChange = { consultText = it },
                            placeholder = { Text("Ask about this leaf photo...") },
                            modifier = Modifier.weight(1f),
                            singleLine = true
                        )
                        IconButton(
                            enabled = !uiState.isConsulting && consultText.isNotBlank(),
                            onClick = {
                                val q = consultText.trim()
                                consultText = ""
                                onAskConsultation(q)
                            }
                        ) {
                            Icon(Icons.AutoMirrored.Filled.Send, contentDescription = "Send", tint = MaterialTheme.colorScheme.primary)
                        }
                    }
                }
            }

            if (uiState.history.isNotEmpty()) {
                Text("Recent Crop Doctor Checks", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                uiState.history.take(5).forEach { past ->
                    AgriSectionCard {
                        Text(
                            "${past.cropType ?: "Crop"} • ${past.confidenceLevel.uppercase()} confidence",
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            past.possibleCauses.firstOrNull()?.name ?: "Triage saved",
                            style = MaterialTheme.typography.bodyMedium
                        )
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(past.createdAt.take(16), style = MaterialTheme.typography.bodySmall)
                            TextButton(onClick = { onDeleteRecord(past.analysisId) }) {
                                Text("Delete Photo & Record")
                            }
                        }
                    }
                }
            }
        }
    }
}
