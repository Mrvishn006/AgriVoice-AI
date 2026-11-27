package com.agrivoice.ai.ui.screens

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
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
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import coil.compose.rememberAsyncImagePainter
import com.agrivoice.ai.localization.LocalizedStrings
import com.agrivoice.ai.ui.components.AgriSectionCard
import com.agrivoice.ai.ui.components.AgriTopBar
import com.agrivoice.ai.ui.components.StatusBanner
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.ui.theme.HarvestAmberSoft
import com.agrivoice.ai.ui.viewmodel.CropDoctorUiState
import java.io.File
import java.io.FileOutputStream

private fun copyAndCompressToTempFile(context: Context, uri: Uri): File? {
    return try {
        val rawFile = File(context.cacheDir, "crop_raw_${System.currentTimeMillis()}.jpg")
        context.contentResolver.openInputStream(uri)?.use { input ->
            FileOutputStream(rawFile).use { output -> input.copyTo(output) }
        }
        compressImageFile(context, rawFile) ?: rawFile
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
        val outFile = File(context.cacheDir, "crop_upload_${System.currentTimeMillis()}.jpg")
        FileOutputStream(outFile).use { out ->
            decoded.compress(Bitmap.CompressFormat.JPEG, 82, out)
        }
        decoded.recycle()
        outFile
    } catch (e: Exception) {
        Log.w("CropDoctorScreen", "Image compression skipped; using original file", e)
        sourceFile
    }
}

@Composable
fun CropDoctorScreen(
    languageCode: String,
    defaultCrop: String,
    uiState: CropDoctorUiState,
    onLoadHistory: () -> Unit,
    onAnalyze: (
        imageFile: File,
        cropType: String?,
        cropAgeDays: String?,
        symptoms: String?,
        affectedArea: String?
    ) -> Unit,
    onClearResult: () -> Unit,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val strings = LocalizedStrings.forLanguage(languageCode)

    var selectedUri by remember { mutableStateOf<Uri?>(null) }
    var selectedFile by remember { mutableStateOf<File?>(null) }
    var pendingCameraUri by remember { mutableStateOf<Uri?>(null) }
    var pendingCameraFile by remember { mutableStateOf<File?>(null) }

    var cropType by remember(defaultCrop) { mutableStateOf(defaultCrop) }
    var cropAge by remember { mutableStateOf("") }
    var symptoms by remember { mutableStateOf("") }
    var affectedArea by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        onLoadHistory()
    }

    val galleryLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) {
            selectedUri = uri
            selectedFile = copyAndCompressToTempFile(context, uri)
            onClearResult()
        }
    }

    val cameraLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { success ->
        if (success && pendingCameraUri != null && pendingCameraFile != null) {
            selectedUri = pendingCameraUri
            selectedFile = compressImageFile(context, pendingCameraFile!!)
            onClearResult()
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
                    "Crop Details (Helps Improve Triage)",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Spacer(modifier = Modifier.height(10.dp))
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
                            onAnalyze(file, cropType, cropAge, symptoms, affectedArea)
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
            }

            uiState.errorMessage?.let { err ->
                StatusBanner(text = err, isError = true)
            }

            uiState.result?.let { res ->
                AgriSectionCard(
                    containerColor = if (res.recommendExpert) HarvestAmberSoft else AgriGreenSoft
                ) {
                    Text(
                        text = "Confidence: ${res.confidenceLevel.uppercase()} (${(res.confidenceScore * 100).toInt()}%) • ${if (res.isLiveAi) "Vision AI" else "Safe Triage Fallback"}",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    if (res.recommendExpert) {
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = "Expert Recommendation: Confidence is limited. Please consult your nearest Krishi Vigyan Kendra (KVK) or State Agriculture Officer.",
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
                        Text(past.createdAt.take(16), style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }
    }
}
