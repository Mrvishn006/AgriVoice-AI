package com.agrivoice.ai.data.local

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.doublePreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.agrivoice.ai.BuildConfig
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

private val Context.dataStore: DataStore<Preferences> by preferencesDataStore(name = "agrivoice_prefs")

data class UserPrefsSnapshot(
    val authToken: String = "",
    val userId: Long = 0L,
    val fullName: String = "Farmer",
    val phoneNumber: String = "",
    val email: String = "",
    val emailVerified: Boolean = false,
    val preferredLanguage: String = "te",
    val onboardingCompleted: Boolean = false,
    val permissionsReviewed: Boolean = false,
    val autoSpeakResponses: Boolean = true,
    val voiceSpeed: Float = 0.95f,
    val backendBaseUrl: String = BuildConfig.DEFAULT_BASE_URL,
    val district: String = "",
    val state: String = "",
    val latitude: Double? = null,
    val longitude: Double? = null,
    val primaryCrop: String = "Cotton",
    val soilType: String = "Black cotton soil",
    val irrigationMethod: String = "Drip",
    val notificationsEnabled: Boolean = true,
    val locationConsent: Boolean = false,
    val cameraConsent: Boolean = false,
    val micConsent: Boolean = false,
    val lastSyncEpochMs: Long = 0L,
    val themeMode: String = "system"
) {
    val hasSavedLocation: Boolean
        get() = latitude != null && longitude != null
}

class UserPreferencesStore(private val context: Context) {

    private object Keys {
        val AUTH_TOKEN = stringPreferencesKey("auth_token")
        val USER_ID = longPreferencesKey("user_id")
        val FULL_NAME = stringPreferencesKey("full_name")
        val PHONE_NUMBER = stringPreferencesKey("phone_number")
        val EMAIL = stringPreferencesKey("user_email")
        val EMAIL_VERIFIED = booleanPreferencesKey("user_email_verified")
        val PREFERRED_LANGUAGE = stringPreferencesKey("preferred_language")
        val ONBOARDING_COMPLETED = booleanPreferencesKey("onboarding_completed")
        val PERMISSIONS_REVIEWED = booleanPreferencesKey("permissions_reviewed")
        val AUTO_SPEAK = booleanPreferencesKey("auto_speak_responses")
        val VOICE_SPEED = floatPreferencesKey("voice_speed")
        val BACKEND_BASE_URL = stringPreferencesKey("backend_base_url")
        val DISTRICT = stringPreferencesKey("district")
        val STATE = stringPreferencesKey("state")
        val LATITUDE = doublePreferencesKey("latitude")
        val LONGITUDE = doublePreferencesKey("longitude")
        val PRIMARY_CROP = stringPreferencesKey("primary_crop")
        val SOIL_TYPE = stringPreferencesKey("soil_type")
        val IRRIGATION_METHOD = stringPreferencesKey("irrigation_method")
        val NOTIFICATIONS_ENABLED = booleanPreferencesKey("notifications_enabled")
        val LOCATION_CONSENT = booleanPreferencesKey("location_consent")
        val CAMERA_CONSENT = booleanPreferencesKey("camera_consent")
        val MIC_CONSENT = booleanPreferencesKey("mic_consent")
        val LAST_SYNC_EPOCH_MS = longPreferencesKey("last_sync_epoch_ms")
        val THEME_MODE = stringPreferencesKey("theme_mode")
    }

    val prefsFlow: Flow<UserPrefsSnapshot> = context.dataStore.data.map { p ->
        UserPrefsSnapshot(
            authToken = p[Keys.AUTH_TOKEN] ?: "",
            userId = p[Keys.USER_ID] ?: 0L,
            fullName = p[Keys.FULL_NAME] ?: "Farmer",
            phoneNumber = p[Keys.PHONE_NUMBER] ?: "",
            email = p[Keys.EMAIL] ?: "",
            emailVerified = p[Keys.EMAIL_VERIFIED] ?: false,
            preferredLanguage = p[Keys.PREFERRED_LANGUAGE] ?: "te",
            onboardingCompleted = p[Keys.ONBOARDING_COMPLETED] ?: false,
            permissionsReviewed = p[Keys.PERMISSIONS_REVIEWED] ?: false,
            autoSpeakResponses = p[Keys.AUTO_SPEAK] ?: true,
            voiceSpeed = p[Keys.VOICE_SPEED] ?: 0.95f,
            backendBaseUrl = p[Keys.BACKEND_BASE_URL] ?: BuildConfig.DEFAULT_BASE_URL,
            district = p[Keys.DISTRICT] ?: "",
            state = p[Keys.STATE] ?: "",
            latitude = p[Keys.LATITUDE],
            longitude = p[Keys.LONGITUDE],
            primaryCrop = p[Keys.PRIMARY_CROP] ?: "Cotton",
            soilType = p[Keys.SOIL_TYPE] ?: "Black cotton soil",
            irrigationMethod = p[Keys.IRRIGATION_METHOD] ?: "Drip",
            notificationsEnabled = p[Keys.NOTIFICATIONS_ENABLED] ?: true,
            locationConsent = p[Keys.LOCATION_CONSENT] ?: false,
            cameraConsent = p[Keys.CAMERA_CONSENT] ?: false,
            micConsent = p[Keys.MIC_CONSENT] ?: false,
            lastSyncEpochMs = p[Keys.LAST_SYNC_EPOCH_MS] ?: 0L,
            themeMode = p[Keys.THEME_MODE] ?: "system"
        )
    }

    suspend fun getSnapshot(): UserPrefsSnapshot = prefsFlow.first()

    suspend fun saveAuthSession(
        token: String,
        userId: Long,
        fullName: String,
        phone: String,
        language: String,
        email: String = "",
        emailVerified: Boolean = false
    ) {
        context.dataStore.edit {
            it[Keys.AUTH_TOKEN] = token
            it[Keys.USER_ID] = userId
            it[Keys.FULL_NAME] = fullName
            it[Keys.PHONE_NUMBER] = phone
            it[Keys.PREFERRED_LANGUAGE] = language
            if (email.isNotBlank()) it[Keys.EMAIL] = email
            it[Keys.EMAIL_VERIFIED] = emailVerified
        }
    }

    suspend fun saveEmailStatus(email: String, verified: Boolean) {
        context.dataStore.edit {
            it[Keys.EMAIL] = email
            it[Keys.EMAIL_VERIFIED] = verified
        }
    }

    suspend fun setPreferredLanguage(languageCode: String) {
        context.dataStore.edit { it[Keys.PREFERRED_LANGUAGE] = languageCode }
    }

    suspend fun setOnboardingCompleted(done: Boolean) {
        context.dataStore.edit { it[Keys.ONBOARDING_COMPLETED] = done }
    }

    suspend fun setPermissionsReviewed(reviewed: Boolean) {
        context.dataStore.edit { it[Keys.PERMISSIONS_REVIEWED] = reviewed }
    }

    suspend fun setConsents(mic: Boolean, camera: Boolean, location: Boolean) {
        context.dataStore.edit {
            it[Keys.MIC_CONSENT] = mic
            it[Keys.CAMERA_CONSENT] = camera
            it[Keys.LOCATION_CONSENT] = location
        }
    }

    suspend fun setVoiceSettings(autoSpeak: Boolean, speed: Float) {
        context.dataStore.edit {
            it[Keys.AUTO_SPEAK] = autoSpeak
            it[Keys.VOICE_SPEED] = speed
        }
    }

    suspend fun setLocation(locationName: String, lat: Double, lon: Double) {
        context.dataStore.edit {
            it[Keys.DISTRICT] = locationName
            it[Keys.LATITUDE] = lat
            it[Keys.LONGITUDE] = lon
        }
    }

    suspend fun setNotificationsEnabled(enabled: Boolean) {
        context.dataStore.edit { it[Keys.NOTIFICATIONS_ENABLED] = enabled }
    }

    suspend fun setLastSyncEpochMs(epochMs: Long) {
        context.dataStore.edit { it[Keys.LAST_SYNC_EPOCH_MS] = epochMs }
    }

    suspend fun setThemeMode(mode: String) {
        val clean = when (mode.lowercase()) {
            "light", "dark" -> mode.lowercase()
            else -> "system"
        }
        context.dataStore.edit { it[Keys.THEME_MODE] = clean }
    }

    suspend fun setFarmProfile(
        fullName: String,
        district: String,
        state: String,
        primaryCrop: String,
        soilType: String,
        irrigationMethod: String
    ) {
        context.dataStore.edit {
            it[Keys.FULL_NAME] = fullName
            it[Keys.DISTRICT] = district
            it[Keys.STATE] = state
            it[Keys.PRIMARY_CROP] = primaryCrop
            it[Keys.SOIL_TYPE] = soilType
            it[Keys.IRRIGATION_METHOD] = irrigationMethod
        }
    }

    suspend fun ensureGuestPhoneNumber(): String {
        val current = getSnapshot().phoneNumber.trim()
        if (current.length >= 8) return current
        val generated = "9000${(100000..999999).random()}"
        context.dataStore.edit { it[Keys.PHONE_NUMBER] = generated }
        return generated
    }

    suspend fun setBackendBaseUrl(url: String) {
        val trimmed = url.trim()
        val withScheme = if (
            trimmed.startsWith("http://", ignoreCase = true) ||
            trimmed.startsWith("https://", ignoreCase = true)
        ) trimmed else "http://$trimmed"
        val normalized = if (withScheme.endsWith("/")) withScheme else "$withScheme/"
        context.dataStore.edit { it[Keys.BACKEND_BASE_URL] = normalized }
    }

    suspend fun clearAuth() {
        context.dataStore.edit {
            it[Keys.AUTH_TOKEN] = ""
            it[Keys.USER_ID] = 0L
        }
    }

    suspend fun resetAllForAccountDeletion() {
        context.dataStore.edit { it.clear() }
    }
}
