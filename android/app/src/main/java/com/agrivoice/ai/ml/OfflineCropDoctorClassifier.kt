package com.agrivoice.ai.ml

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import android.util.Log
import com.agrivoice.ai.data.remote.CropDoctorCandidateDto
import com.agrivoice.ai.data.remote.CropDoctorResponseDto
import com.agrivoice.ai.data.remote.PossibleCauseDto
import com.google.gson.Gson
import com.google.gson.annotations.SerializedName
import java.io.File
import java.nio.FloatBuffer
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.exp
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min

data class OfflineModelStatus(
    val modelLoaded: Boolean,
    val numClasses: Int,
    val version: String,
    val lastInferenceMs: Double?,
    val loadError: String?
)

private data class LabelClassSpec(
    @SerializedName("index") val index: Int,
    @SerializedName("class_id") val classId: String,
    @SerializedName("crop") val crop: String,
    @SerializedName("disease_name") val diseaseName: String,
    @SerializedName("registry_id") val registryId: String? = null
)

private data class LabelMapAsset(
    @SerializedName("version") val version: String = "1.0.0",
    @SerializedName("temperature") val temperature: Double = 1.0,
    @SerializedName("confidence_threshold") val confidenceThreshold: Double = 0.45,
    @SerializedName("margin_threshold") val marginThreshold: Double = 0.12,
    @SerializedName("classes") val classes: List<LabelClassSpec> = emptyList()
)

private data class RegistryDiseaseAsset(
    @SerializedName("id") val id: String,
    @SerializedName("crop") val crop: String,
    @SerializedName("disease_name") val diseaseName: String,
    @SerializedName("scientific_name") val scientificName: String? = null,
    @SerializedName("common_symptoms") val commonSymptoms: String = "",
    @SerializedName("visual_symptoms") val visualSymptoms: String = "",
    @SerializedName("preventive_measures") val preventiveMeasures: List<String> = emptyList(),
    @SerializedName("safe_management_guidance") val safeManagementGuidance: String = "",
    @SerializedName("references") val references: List<String> = emptyList()
)

interface OfflineCropDoctorGateway {
    fun isModelAvailable(): Boolean
    fun getStatus(): OfflineModelStatus = OfflineModelStatus(false, 0, "unavailable", null, null)
    fun classifyOffline(
        imageFile: File,
        cropType: String?,
        cropAgeDays: Int?,
        symptoms: String?,
        languageCode: String
    ): CropDoctorResponseDto
}

class OfflineCropDoctorClassifier(
    private val context: Context,
    private val gson: Gson = Gson()
) : OfflineCropDoctorGateway {

    private var labelMap: LabelMapAsset? = null
    private var registryById: Map<String, RegistryDiseaseAsset> = emptyMap()
    private var allRegistryEntries: List<RegistryDiseaseAsset> = emptyList()
    private var ortEnv: OrtEnvironment? = null
    private var ortSession: OrtSession? = null
    private var initialized = false
    @Volatile
    private var loadError: String? = null
    @Volatile
    private var lastInferenceMs: Double? = null

    @Synchronized
    private fun ensureInitialized() {
        if (initialized) return
        initialized = true
        try {
            val labelsJson = context.assets.open("crop_doctor_labels.json").bufferedReader().use { it.readText() }
            labelMap = gson.fromJson(labelsJson, LabelMapAsset::class.java)
        } catch (e: Exception) {
            loadError = "crop_doctor_labels.json missing: ${e.message}"
            Log.w("OfflineCropDoctor", "crop_doctor_labels.json unavailable in assets", e)
        }

        try {
            val regJson = context.assets.open("disease_knowledge_registry.json").bufferedReader().use { it.readText() }
            val parsed = gson.fromJson(regJson, Array<RegistryDiseaseAsset>::class.java).toList()
            allRegistryEntries = parsed
            registryById = parsed.associateBy { it.id }
        } catch (e: Exception) {
            Log.w("OfflineCropDoctor", "disease_knowledge_registry.json unavailable in assets", e)
        }

        try {
            val modelBytes = context.assets.open("crop_doctor_model.onnx").use { it.readBytes() }
            val env = OrtEnvironment.getEnvironment()
            val opts = OrtSession.SessionOptions().apply { setIntraOpNumThreads(2) }
            ortEnv = env
            ortSession = env.createSession(modelBytes, opts)
        } catch (e: Exception) {
            loadError = "crop_doctor_model.onnx load error: ${e.message}"
            Log.w("OfflineCropDoctor", "crop_doctor_model.onnx unavailable; offline heuristic triage active", e)
            ortSession = null
        }
    }

    override fun isModelAvailable(): Boolean {
        ensureInitialized()
        return ortSession != null && (labelMap?.classes?.isNotEmpty() == true)
    }

    override fun getStatus(): OfflineModelStatus {
        ensureInitialized()
        return OfflineModelStatus(
            modelLoaded = ortSession != null,
            numClasses = labelMap?.classes?.size ?: 0,
            version = labelMap?.version ?: "unavailable",
            lastInferenceMs = lastInferenceMs,
            loadError = loadError
        )
    }

    override fun classifyOffline(
        imageFile: File,
        cropType: String?,
        cropAgeDays: Int?,
        symptoms: String?,
        languageCode: String
    ): CropDoctorResponseDto {
        ensureInitialized()
        val nowIso = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US).format(Date())
        val disclaimer = when (languageCode.lowercase()) {
            "te" -> "ముఖ్య గమనిక: ఇది ఆఫ్‌లైన్ AI ఆధారిత ప్రాథమిక అంచనా మాత్రమే, తుది నిర్ధారణ కాదు. రసాయన మందుల మోతాదు కోసం సమీప KVK ని సంప్రదించండి."
            "hi" -> "महत्वपूर्ण सूचना: यह केवल ऑफ़लाइन AI आधारित प्रारंभिक जांच है, पक्का निदान नहीं। किसी भी दवा की मात्रा के लिए नज़दीकी KVK से सलाह लें।"
            else -> "Important Notice: Preliminary offline AI triage only, NOT a confirmed lab diagnosis. Consult your local KVK before spraying pesticides."
        }

        val bitmap = decodeOrientedSampledBitmap(imageFile, maxDim = 512)
            ?: return offlineFallbackResponse(cropType, cropAgeDays, symptoms, languageCode, disclaimer, nowIso, "Could not decode image file.", false)

        val qualityNote = assessBitmapQuality(bitmap)
        val lowFoliage = qualityNote.greenPct < 2.5f && qualityNote.yellowPct < 2.5f
        val darkOrOver = qualityNote.meanBrightness < 35f || qualityNote.meanBrightness > 240f

        val map = labelMap
        val sess = ortSession
        val env = ortEnv
        if (sess == null || env == null || map == null || map.classes.isEmpty()) {
            bitmap.recycle()
            return offlineFallbackResponse(cropType, cropAgeDays, symptoms, languageCode, disclaimer, nowIso, qualityNote.message, false)
        }

        val supportedCropsLower = buildSupportedCropSet(map.classes)
        val cleanCrop = cropType?.trim()?.takeIf { it.isNotEmpty() }
        if (cleanCrop != null && supportedCropsLower.none { it.contains(cleanCrop.lowercase()) || cleanCrop.lowercase().contains(it) }) {
            bitmap.recycle()
            return offlineFallbackResponse(cleanCrop, cropAgeDays, symptoms, languageCode, disclaimer, nowIso, qualityNote.message, unsupportedCrop = true)
        }

        val scaled = Bitmap.createScaledBitmap(bitmap, 224, 224, true)
        if (scaled != bitmap) bitmap.recycle()

        val inputBuffer = bitmapToNormalizedNchw(scaled)
        scaled.recycle()

        val t0 = System.nanoTime()
        val logits: FloatArray = OnnxTensor.createTensor(env, inputBuffer, longArrayOf(1, 3, 224, 224)).use { tensor ->
            val inputName = sess.inputNames.first()
            sess.run(mapOf(inputName to tensor)).use { results ->
                extractLogitsSafely(results)
            }
        }
        lastInferenceMs = ((System.nanoTime() - t0) / 1_000_000.0)
        if (logits.size != map.classes.size) {
            return offlineFallbackResponse(cropType, cropAgeDays, symptoms, languageCode, disclaimer, nowIso, qualityNote.message, false)
        }

        val probs = softmax(logits, map.temperature)
        val sortedIndices = probs.indices.sortedByDescending { probs[it] }.take(3)
        val candidates = sortedIndices.map { idx ->
            val cls = map.classes[idx]
            CropDoctorCandidateDto(
                classId = cls.classId,
                crop = cls.crop,
                diseaseName = cls.diseaseName,
                confidence = probs[idx].toFloat(),
                registryId = cls.registryId
            )
        }
        val top1 = candidates.first()
        val top2Conf = candidates.getOrNull(1)?.confidence ?: 0f
        val margin = top1.confidence - top2Conf
        val entropy = -probs.sumOf { p -> if (p > 1e-9) p * ln(p) else 0.0 }
        val normEntropy = entropy / max(1e-6, ln(probs.size.toDouble()))

        val uncertain = lowFoliage || darkOrOver ||
            top1.confidence < map.confidenceThreshold ||
            (top1.confidence < 0.60f && margin < map.marginThreshold) ||
            normEntropy > 0.78

        val regEntry = if (!uncertain && top1.registryId != null) registryById[top1.registryId] else null
        val isHealthy = !uncertain && top1.diseaseName.contains("healthy", ignoreCase = true)

        val causes = if (!uncertain && regEntry != null) {
            listOf(
                PossibleCauseDto(
                    name = "${regEntry.crop} — ${regEntry.diseaseName}",
                    likelihood = "Calibrated ${(top1.confidence * 100).toInt()}% (Offline ONNX Model)",
                    reasoning = "${regEntry.visualSymptoms} Reference: ${regEntry.references.firstOrNull() ?: "ICAR/KVK"}."
                )
            ) + candidates.drop(1).map { alt ->
                PossibleCauseDto(
                    name = "${alt.crop} — ${alt.diseaseName}",
                    likelihood = "Differential candidate (${(alt.confidence * 100).toInt()}%)",
                    reasoning = "Compare field symptoms before confirming."
                )
            }
        } else if (!uncertain) {
            candidates.map { c ->
                PossibleCauseDto(
                    name = "${c.crop} — ${c.diseaseName}",
                    likelihood = "Calibrated ${(c.confidence * 100).toInt()}% (Offline ONNX Model)",
                    reasoning = "Matched visual leaf pattern offline."
                )
            }
        } else {
            listOf(
                PossibleCauseDto(
                    name = "Low-confidence visual screening",
                    likelihood = "Unable to confirm (${(top1.confidence * 100).toInt()}%)",
                    reasoning = "Tentative visual patterns did not pass confidence/quality calibration."
                )
            )
        }

        val uncertaintyMsg = when {
            lowFoliage -> "Minimal plant foliage detected in photo. Unable to identify the disease reliably. Please upload a clearer image or consult your nearest KVK."
            uncertain -> "Unable to identify the disease reliably. Please upload a clearer image or consult your nearest KVK."
            else -> null
        }

        val nextSteps = mutableListOf<String>().apply {
            if (uncertaintyMsg != null) add(uncertaintyMsg)
            regEntry?.safeManagementGuidance?.takeIf { it.isNotBlank() }?.let { add(it) }
            if (isEmpty()) {
                add("Share clear daylight leaf close-ups with your nearest Krishi Vigyan Kendra (KVK).")
            }
        }

        val confLevel = when {
            uncertain -> "low"
            top1.confidence >= 0.78f -> "high"
            else -> "medium"
        }

        return CropDoctorResponseDto(
            analysisId = -System.currentTimeMillis(),
            cropType = if (!uncertain) top1.crop else (cleanCrop ?: top1.crop),
            cropAgeDays = cropAgeDays,
            possibleCauses = causes,
            topCandidates = candidates,
            confidenceLevel = confLevel,
            confidenceScore = top1.confidence,
            isUncertain = uncertain,
            isHealthy = isHealthy,
            unsupportedCrop = false,
            uncertaintyReason = uncertaintyMsg,
            followUpQuestions = listOf(
                "Are symptoms on older lower leaves or young top shoots?",
                "Have you observed whiteflies, thrips, or mites on leaf undersides?"
            ),
            safeNextSteps = nextSteps,
            preventionGuidance = regEntry?.preventiveMeasures?.ifEmpty {
                listOf("Use certified seeds, good field drainage, and yellow/blue sticky traps.")
            } ?: listOf("Use certified seeds, good field drainage, and yellow/blue sticky traps."),
            recommendExpert = uncertain || !isHealthy,
            disclaimer = disclaimer,
            providerUsed = "android_offline_onnx_mobilenetv3",
            isLiveAi = false,
            imageRetained = false,
            imageQualityNote = qualityNote.message,
            createdAt = nowIso
        )
    }

    private fun buildSupportedCropSet(classes: List<LabelClassSpec>): Set<String> {
        val base = classes.map { it.crop.lowercase() }.toMutableSet()
        if (base.any { it.contains("paddy") }) base.addAll(listOf("paddy", "rice"))
        if (base.any { it.contains("maize") }) base.addAll(listOf("maize", "corn"))
        if (base.any { it.contains("pepper") }) base.addAll(listOf("bell pepper", "capsicum"))
        if (base.any { it.contains("soy") }) base.addAll(listOf("soybean", "soyabean"))
        return base
    }

    private fun offlineFallbackResponse(
        cropType: String?,
        cropAgeDays: Int?,
        symptoms: String?,
        languageCode: String,
        disclaimer: String,
        nowIso: String,
        qualityMsg: String,
        unsupportedCrop: Boolean
    ): CropDoctorResponseDto {
        val advisory = cropType?.let { ct ->
            allRegistryEntries.firstOrNull { it.crop.contains(ct, ignoreCase = true) }
        }
        val causes = if (advisory != null) {
            listOf(
                PossibleCauseDto(
                    name = "${advisory.crop} — ${advisory.diseaseName} (ICAR Reference)",
                    likelihood = if (unsupportedCrop) "Unsupported in offline visual weights; reference guidance" else "Offline safe triage",
                    reasoning = advisory.commonSymptoms
                )
            )
        } else {
            listOf(
                PossibleCauseDto(
                    name = "Offline safe triage (${cropType ?: "Crop"})",
                    likelihood = "Low confidence — requires KVK verification",
                    reasoning = if (unsupportedCrop) "Visual model does not cover $cropType leaves." else "Showing safe offline ICAR/KVK scouting guidance."
                )
            )
        }
        val reason = if (unsupportedCrop && cropType != null) {
            "Visual disease model was not trained on $cropType; showing ICAR advisory reference instead of guessing."
        } else {
            "Unable to identify the disease reliably. Please upload a clearer image or consult your nearest KVK."
        }
        return CropDoctorResponseDto(
            analysisId = -System.currentTimeMillis(),
            cropType = cropType,
            cropAgeDays = cropAgeDays,
            possibleCauses = causes,
            confidenceLevel = "low",
            confidenceScore = 0.2f,
            isUncertain = true,
            unsupportedCrop = unsupportedCrop,
            uncertaintyReason = reason,
            followUpQuestions = listOf("Are symptoms on upper or lower leaves?", "Is soil waterlogged?"),
            safeNextSteps = listOfNotNull(reason, advisory?.safeManagementGuidance),
            preventionGuidance = advisory?.preventiveMeasures ?: listOf("Ensure field drainage and consult KVK."),
            recommendExpert = true,
            disclaimer = disclaimer,
            providerUsed = "android_offline_safe_triage",
            isLiveAi = false,
            imageRetained = false,
            imageQualityNote = qualityMsg,
            createdAt = nowIso
        )
    }

    private data class BitmapQuality(val meanBrightness: Float, val greenPct: Float, val yellowPct: Float, val message: String)

    private fun assessBitmapQuality(bitmap: Bitmap): BitmapQuality {
        val sample = Bitmap.createScaledBitmap(bitmap, 64, 64, false)
        val pixels = IntArray(64 * 64)
        sample.getPixels(pixels, 0, 64, 0, 0, 64, 64)
        if (sample != bitmap) sample.recycle()

        var sumLuma = 0.0
        var green = 0
        var yellow = 0
        for (px in pixels) {
            val r = (px shr 16) and 0xFF
            val g = (px shr 8) and 0xFF
            val b = px and 0xFF
            sumLuma += 0.299 * r + 0.587 * g + 0.114 * b
            if (g > r + 8 && g > b + 8 && g >= 45) green++
            else if (r >= 95 && g >= 65 && b <= g * 0.78) yellow++
        }
        val meanLuma = (sumLuma / pixels.size).toFloat()
        val gPct = (green * 100f) / pixels.size
        val yPct = (yellow * 100f) / pixels.size
        val msg = "Offline photo check (${bitmap.width}x${bitmap.height}, brightness ${meanLuma.toInt()}, foliage ~${gPct.toInt()}%)."
        return BitmapQuality(meanLuma, gPct, yPct, msg)
    }

    private fun decodeOrientedSampledBitmap(file: File, maxDim: Int): Bitmap? {
        return try {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeFile(file.absolutePath, bounds)
            if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null

            var sample = 1
            while (bounds.outWidth / sample > maxDim * 2 || bounds.outHeight / sample > maxDim * 2) {
                sample *= 2
            }
            val decodeOpts = BitmapFactory.Options().apply {
                inSampleSize = sample
                inPreferredConfig = Bitmap.Config.ARGB_8888
            }
            val decoded = BitmapFactory.decodeFile(file.absolutePath, decodeOpts) ?: return null

            val matrix = Matrix()
            val orientation = try {
                ExifInterface(file.absolutePath).getAttributeInt(
                    ExifInterface.TAG_ORIENTATION,
                    ExifInterface.ORIENTATION_NORMAL
                )
            } catch (_: Exception) {
                ExifInterface.ORIENTATION_NORMAL
            }
            when (orientation) {
                ExifInterface.ORIENTATION_ROTATE_90 -> matrix.postRotate(90f)
                ExifInterface.ORIENTATION_ROTATE_180 -> matrix.postRotate(180f)
                ExifInterface.ORIENTATION_ROTATE_270 -> matrix.postRotate(270f)
                ExifInterface.ORIENTATION_FLIP_HORIZONTAL -> matrix.postScale(-1f, 1f)
                ExifInterface.ORIENTATION_FLIP_VERTICAL -> matrix.postScale(1f, -1f)
            }
            if (!matrix.isIdentity) {
                val rotated = Bitmap.createBitmap(decoded, 0, 0, decoded.width, decoded.height, matrix, true)
                if (rotated != decoded) decoded.recycle()
                rotated
            } else {
                decoded
            }
        } catch (e: Throwable) {
            Log.w("OfflineCropDoctor", "Failed decoding image ${file.name}", e)
            null
        }
    }

    private fun extractLogitsSafely(results: OrtSession.Result): FloatArray {
        if (results.size() == 0) return FloatArray(0)
        val first = results[0]
        if (first is OnnxTensor) {
            val fb = first.floatBuffer
            val arr = FloatArray(fb.remaining())
            fb.get(arr)
            return arr
        }
        return when (val v = first.value) {
            is Array<*> -> (v.firstOrNull() as? FloatArray) ?: FloatArray(0)
            is FloatArray -> v
            else -> FloatArray(0)
        }
    }

    private fun bitmapToNormalizedNchw(bmp: Bitmap): FloatBuffer {
        val w = 224
        val h = 224
        val pixels = IntArray(w * h)
        bmp.getPixels(pixels, 0, w, 0, 0, w, h)
        return argbPixelsToNormalizedNchw(pixels, w, h)
    }

    private fun softmax(logits: FloatArray, temperature: Double): DoubleArray {
        val t = max(0.1, temperature)
        val scaled = DoubleArray(logits.size) { logits[it] / t }
        val maxVal = scaled.maxOrNull() ?: 0.0
        var sum = 0.0
        for (i in scaled.indices) {
            val e = exp(min(50.0, scaled[i] - maxVal))
            scaled[i] = e
            sum += e
        }
        val safeSum = max(1e-12, sum)
        for (i in scaled.indices) scaled[i] /= safeSum
        return scaled
    }

    companion object {
        fun argbPixelsToNormalizedNchw(pixels: IntArray, w: Int = 224, h: Int = 224): FloatBuffer {
            val fb = FloatBuffer.allocate(3 * w * h)
            val mean = floatArrayOf(0.485f, 0.456f, 0.406f)
            val std = floatArrayOf(0.229f, 0.224f, 0.225f)
            val planeSize = w * h
            for (i in 0 until planeSize) {
                val px = pixels[i]
                val r = ((px shr 16) and 0xFF) / 255.0f
                val g = ((px shr 8) and 0xFF) / 255.0f
                val b = (px and 0xFF) / 255.0f
                fb.put(i, (r - mean[0]) / std[0])
                fb.put(planeSize + i, (g - mean[1]) / std[1])
                fb.put(2 * planeSize + i, (b - mean[2]) / std[2])
            }
            fb.rewind()
            return fb
        }
    }
}

