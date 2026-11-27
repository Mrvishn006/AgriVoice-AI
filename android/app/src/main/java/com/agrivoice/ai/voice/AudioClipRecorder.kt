package com.agrivoice.ai.voice

import android.content.Context
import android.media.MediaRecorder
import android.os.Build
import android.util.Log
import java.io.File

/**
 * Fallback audio clip recorder used when Android SpeechRecognizer is unavailable
 * on a device, sending recorded audio to backend POST /api/v1/voice/transcribe.
 */
class AudioClipRecorder(private val context: Context) {

    private var recorder: MediaRecorder? = null
    private var outputFile: File? = null

    fun startRecording(): File? {
        stopAndRelease()
        val file = File(context.cacheDir, "voice_clip_${System.currentTimeMillis()}.m4a")
        val mr = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            MediaRecorder(context)
        } else {
            @Suppress("DEPRECATION")
            MediaRecorder()
        }
        return try {
            mr.setAudioSource(MediaRecorder.AudioSource.MIC)
            mr.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            mr.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            mr.setAudioEncodingBitRate(64000)
            mr.setAudioSamplingRate(16000)
            mr.setOutputFile(file.absolutePath)
            mr.prepare()
            mr.start()
            recorder = mr
            outputFile = file
            file
        } catch (e: Exception) {
            Log.w("AudioClipRecorder", "Failed to start audio clip recording", e)
            stopAndRelease()
            file.delete()
            null
        }
    }

    fun stopRecording(): File? {
        val file = outputFile
        try {
            recorder?.stop()
        } catch (e: Exception) {
            Log.w("AudioClipRecorder", "Error stopping MediaRecorder", e)
        } finally {
            stopAndRelease()
        }
        return if (file != null && file.exists() && file.length() > 0L) file else null
    }

    fun stopAndRelease() {
        try {
            recorder?.reset()
            recorder?.release()
        } catch (e: Exception) {
            Log.w("AudioClipRecorder", "Error releasing MediaRecorder", e)
        } finally {
            recorder = null
        }
    }
}
