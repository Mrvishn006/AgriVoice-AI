package com.agrivoice.ai.voice

import android.content.Context
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.util.Locale
import java.util.UUID

sealed class TtsStatus {
    data object Initializing : TtsStatus()
    data object Ready : TtsStatus()
    data class MissingVoicePack(val locale: String) : TtsStatus()
    data class Error(val message: String) : TtsStatus()
}

private data class PendingSpeech(
    val text: String,
    val bcp47Locale: String,
    val speechRate: Float
)

class VoiceOutputManager(context: Context) {

    private val appContext = context.applicationContext
    private var tts: TextToSpeech? = null
    private var isReady = false
    private var pendingSpeech: PendingSpeech? = null

    private val _isSpeaking = MutableStateFlow(false)
    val isSpeaking: StateFlow<Boolean> = _isSpeaking.asStateFlow()

    private val _ttsStatus = MutableStateFlow<TtsStatus>(TtsStatus.Initializing)
    val ttsStatus: StateFlow<TtsStatus> = _ttsStatus.asStateFlow()

    private val _ttsNotice = MutableStateFlow<String?>(null)
    val ttsNotice: StateFlow<String?> = _ttsNotice.asStateFlow()

    init {
        initializeEngine()
    }

    private fun initializeEngine() {
        _ttsStatus.value = TtsStatus.Initializing
        tts = TextToSpeech(appContext) { status ->
            if (status == TextToSpeech.SUCCESS) {
                isReady = true
                _ttsStatus.value = TtsStatus.Ready
                tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                    override fun onStart(utteranceId: String?) {
                        _isSpeaking.value = true
                    }

                    override fun onDone(utteranceId: String?) {
                        _isSpeaking.value = false
                    }

                    @Deprecated("Deprecated in Java")
                    override fun onError(utteranceId: String?) {
                        _isSpeaking.value = false
                    }

                    override fun onError(utteranceId: String?, errorCode: Int) {
                        _isSpeaking.value = false
                    }
                })
                pendingSpeech?.let { p ->
                    pendingSpeech = null
                    speak(p.text, p.bcp47Locale, p.speechRate)
                }
            } else {
                isReady = false
                _ttsStatus.value = TtsStatus.Error("Text-to-Speech engine failed to initialize on this device.")
                _ttsNotice.value = "Text-to-Speech unavailable on this device. Text answers are shown on screen."
            }
        }
    }

    fun isLanguageAvailable(bcp47Locale: String): Boolean {
        val engine = tts ?: return false
        if (!isReady) return false
        val code = engine.isLanguageAvailable(Locale.forLanguageTag(bcp47Locale))
        return code >= TextToSpeech.LANG_AVAILABLE
    }

    fun speak(text: String, bcp47Locale: String, speechRate: Float = 0.95f) {
        val cleanText = text.trim()
        if (cleanText.isEmpty()) return

        if (!isReady) {
            if (_ttsStatus.value is TtsStatus.Error) {
                initializeEngine()
            }
            pendingSpeech = PendingSpeech(cleanText, bcp47Locale, speechRate)
            return
        }

        val engine = tts ?: return
        val locale = Locale.forLanguageTag(bcp47Locale)
        val availability = engine.setLanguage(locale)
        if (availability == TextToSpeech.LANG_MISSING_DATA || availability == TextToSpeech.LANG_NOT_SUPPORTED) {
            _ttsStatus.value = TtsStatus.MissingVoicePack(bcp47Locale)
            _ttsNotice.value = "Voice pack for $bcp47Locale is not installed in Android Settings -> Text-to-Speech; falling back to default voice."
            engine.setLanguage(Locale.forLanguageTag("en-IN"))
        } else {
            _ttsStatus.value = TtsStatus.Ready
            _ttsNotice.value = null
        }

        engine.setSpeechRate(speechRate.coerceIn(0.6f, 1.5f))

        // Split long paragraphs safely below TextToSpeech.getMaxSpeechInputLength()
        val maxLen = TextToSpeech.getMaxSpeechInputLength().coerceAtLeast(1000) - 100
        val chunks = splitIntoChunks(cleanText, maxLen)
        chunks.forEachIndexed { idx, chunk ->
            val mode = if (idx == 0) TextToSpeech.QUEUE_FLUSH else TextToSpeech.QUEUE_ADD
            engine.speak(chunk, mode, null, UUID.randomUUID().toString())
        }
    }

    private fun splitIntoChunks(text: String, maxLen: Int): List<String> {
        if (text.length <= maxLen) return listOf(text)
        val result = mutableListOf<String>()
        var remaining = text
        while (remaining.length > maxLen) {
            var cut = remaining.lastIndexOf('.', maxLen)
            if (cut < maxLen / 2) cut = remaining.lastIndexOf(' ', maxLen)
            if (cut <= 0) cut = maxLen
            result.add(remaining.substring(0, cut + 1).trim())
            remaining = remaining.substring(cut + 1).trim()
        }
        if (remaining.isNotEmpty()) result.add(remaining)
        return result
    }

    fun stop() {
        pendingSpeech = null
        try {
            tts?.stop()
        } catch (e: Exception) {
            android.util.Log.w("VoiceOutputManager", "tts.stop() failed", e)
        }
        _isSpeaking.value = false
    }

    fun shutdown() {
        pendingSpeech = null
        try {
            tts?.stop()
            tts?.shutdown()
        } catch (e: Exception) {
            android.util.Log.w("VoiceOutputManager", "tts shutdown failed", e)
        } finally {
            tts = null
            isReady = false
            _isSpeaking.value = false
        }
    }
}
