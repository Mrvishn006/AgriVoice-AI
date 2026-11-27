package com.agrivoice.ai.voice

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

sealed class VoiceListenState {
    data object Idle : VoiceListenState()
    data class Listening(val partialText: String = "", val rmsDb: Float = 0f) : VoiceListenState()
    data class Result(val text: String) : VoiceListenState()
    data class Error(val message: String, val isPermissionIssue: Boolean = false) : VoiceListenState()
}

class VoiceInputManager(private val context: Context) {

    private val mainHandler = Handler(Looper.getMainLooper())
    private var speechRecognizer: SpeechRecognizer? = null
    private val _state = MutableStateFlow<VoiceListenState>(VoiceListenState.Idle)
    val state: StateFlow<VoiceListenState> = _state.asStateFlow()

    fun isAvailable(): Boolean = SpeechRecognizer.isRecognitionAvailable(context)

    fun startListening(bcp47Locale: String) {
        if (_state.value is VoiceListenState.Listening) {
            return
        }
        if (!isAvailable()) {
            _state.value = VoiceListenState.Error(
                "On-device speech recognition is unavailable. Use Cloud Voice Recorder or type your question below."
            )
            return
        }

        mainHandler.post {
            destroyRecognizerInternal()

            val recognizer = SpeechRecognizer.createSpeechRecognizer(context)
            speechRecognizer = recognizer
            recognizer.setRecognitionListener(object : RecognitionListener {
                override fun onReadyForSpeech(params: Bundle?) {
                    _state.value = VoiceListenState.Listening()
                }

                override fun onBeginningOfSpeech() {}

                override fun onRmsChanged(rmsdB: Float) {
                    val curr = _state.value
                    if (curr is VoiceListenState.Listening) {
                        _state.value = curr.copy(rmsDb = rmsdB.coerceIn(0f, 12f))
                    }
                }

                override fun onBufferReceived(buffer: ByteArray?) {}

                override fun onEndOfSpeech() {}

                override fun onError(error: Int) {
                    val (msg, permIssue) = when (error) {
                        SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS ->
                            "Microphone permission is required to hear your voice." to true
                        SpeechRecognizer.ERROR_NO_MATCH ->
                            "Could not understand clearly (background noise or soft voice). Please tap and speak again or type." to false
                        SpeechRecognizer.ERROR_SPEECH_TIMEOUT ->
                            "No speech detected before timeout. Tap the microphone and speak clearly." to false
                        SpeechRecognizer.ERROR_NETWORK, SpeechRecognizer.ERROR_NETWORK_TIMEOUT ->
                            "Speech service network error. Check internet, use Cloud Voice Recorder, or type." to false
                        SpeechRecognizer.ERROR_AUDIO ->
                            "Microphone audio error. Close other recording apps and retry." to false
                        SpeechRecognizer.ERROR_RECOGNIZER_BUSY ->
                            "Voice recognizer is busy. Wait a moment and tap again." to false
                        else ->
                            "Voice recognition interrupted (code $error). Please try again or type below." to false
                    }
                    _state.value = VoiceListenState.Error(msg, permIssue)
                }

                override fun onResults(results: Bundle?) {
                    val matches = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    val best = matches?.firstOrNull()?.trim().orEmpty()
                    if (best.isEmpty()) {
                        _state.value = VoiceListenState.Error("Empty transcript received. Please speak again or type.")
                    } else {
                        _state.value = VoiceListenState.Result(best)
                    }
                }

                override fun onPartialResults(partialResults: Bundle?) {
                    val partial = partialResults
                        ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                        ?.firstOrNull()
                        .orEmpty()
                    if (partial.isNotBlank()) {
                        val curr = _state.value
                        val rms = if (curr is VoiceListenState.Listening) curr.rmsDb else 0f
                        _state.value = VoiceListenState.Listening(partialText = partial, rmsDb = rms)
                    }
                }

                override fun onEvent(eventType: Int, params: Bundle?) {}
            })

            val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                putExtra(RecognizerIntent.EXTRA_LANGUAGE, bcp47Locale)
                putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, bcp47Locale)
                putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, true)
                putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
                putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            }
            _state.value = VoiceListenState.Listening()
            recognizer.startListening(intent)
        }
    }

    fun stopListening() {
        mainHandler.post {
            try {
                speechRecognizer?.stopListening()
            } catch (e: Exception) {
                android.util.Log.w("VoiceInputManager", "stopListening failed", e)
                _state.value = VoiceListenState.Idle
            }
        }
    }

    fun resetToIdle() {
        _state.value = VoiceListenState.Idle
    }

    fun destroyRecognizer() {
        mainHandler.post {
            destroyRecognizerInternal()
            if (_state.value is VoiceListenState.Listening) {
                _state.value = VoiceListenState.Idle
            }
        }
    }

    private fun destroyRecognizerInternal() {
        try {
            speechRecognizer?.cancel()
            speechRecognizer?.destroy()
        } catch (e: Exception) {
            android.util.Log.w("VoiceInputManager", "destroyRecognizer failed", e)
        } finally {
            speechRecognizer = null
        }
    }
}
