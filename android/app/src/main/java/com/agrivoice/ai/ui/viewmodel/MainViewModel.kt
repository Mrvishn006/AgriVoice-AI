package com.agrivoice.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.agrivoice.ai.data.local.AlertCacheEntity
import com.agrivoice.ai.data.local.UserPreferencesStore
import com.agrivoice.ai.data.local.UserPrefsSnapshot
import com.agrivoice.ai.data.remote.ConnectivityObserver
import com.agrivoice.ai.data.remote.CropInfoDto
import com.agrivoice.ai.data.remote.LanguageInfoDto
import com.agrivoice.ai.data.remote.ProfileUpdateRequestDto
import com.agrivoice.ai.data.repository.AlertRepository
import com.agrivoice.ai.data.repository.AuthGateway
import com.agrivoice.ai.data.repository.CropRepository
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.PendingSyncManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class MainViewModel(
    private val prefsStore: UserPreferencesStore,
    private val authGateway: AuthGateway,
    private val cropRepository: CropRepository,
    private val alertRepository: AlertRepository,
    private val pendingSyncManager: PendingSyncManager,
    connectivityObserver: ConnectivityObserver
) : ViewModel() {

    private val _prefsLoaded = MutableStateFlow(false)
    val prefsLoaded: StateFlow<Boolean> = _prefsLoaded.asStateFlow()

    val prefs: StateFlow<UserPrefsSnapshot> = prefsStore.prefsFlow.stateIn(
        scope = viewModelScope,
        started = SharingStarted.Eagerly,
        initialValue = UserPrefsSnapshot()
    )

    init {
        viewModelScope.launch {
            prefsStore.prefsFlow.first()
            _prefsLoaded.value = true
        }
    }

    val isOnline: StateFlow<Boolean> = connectivityObserver.isOnline

    val pendingSyncCount: StateFlow<Int> = pendingSyncManager.observePendingCount().stateIn(
        scope = viewModelScope,
        started = SharingStarted.Eagerly,
        initialValue = 0
    )

    val alerts: StateFlow<List<AlertCacheEntity>> = alertRepository.observeAlerts().stateIn(
        scope = viewModelScope,
        started = SharingStarted.Eagerly,
        initialValue = emptyList()
    )

    private val _crops = MutableStateFlow<List<CropInfoDto>>(emptyList())
    val crops: StateFlow<List<CropInfoDto>> = _crops.asStateFlow()

    private val _remoteLanguages = MutableStateFlow<List<LanguageInfoDto>>(emptyList())
    val remoteLanguages: StateFlow<List<LanguageInfoDto>> = _remoteLanguages.asStateFlow()

    private val _statusMessage = MutableStateFlow<String?>(null)
    val statusMessage: StateFlow<String?> = _statusMessage.asStateFlow()

    private val _backendReachable = MutableStateFlow<Boolean?>(null)
    val backendReachable: StateFlow<Boolean?> = _backendReachable.asStateFlow()

    fun runStartupInitialization() {
        viewModelScope.launch {
            val ok = authGateway.checkHealthAndRefresh()
            _backendReachable.value = ok
            if (ok) {
                authGateway.fetchRemoteProfile()
                loadCropsAndAlerts()
                pendingSyncManager.flushPending()
            } else {
                // Still attempt cached crops load
                loadCropsOnly()
            }
        }
    }

    fun loadCropsAndAlerts() {
        viewModelScope.launch {
            loadCropsOnly()
            val snap = prefsStore.getSnapshot()
            val lat = snap.latitude
            val lon = snap.longitude
            if (snap.notificationsEnabled && lat != null && lon != null) {
                alertRepository.syncAlerts(lat, lon, snap.district.ifBlank { "My Farm" })
            }
        }
    }

    private suspend fun loadCropsOnly() {
        when (val res = cropRepository.getCrops()) {
            is DataOutcome.Success -> _crops.value = res.data
            is DataOutcome.Failure -> {}
        }
    }

    fun loadLanguagesMetadata() {
        viewModelScope.launch {
            when (val res = authGateway.fetchLanguages()) {
                is DataOutcome.Success -> _remoteLanguages.value = res.data
                is DataOutcome.Failure -> {}
            }
        }
    }

    fun markAlertRead(alertId: Long) {
        viewModelScope.launch {
            alertRepository.markRead(alertId)
        }
    }

    fun selectLanguage(languageCode: String) {
        viewModelScope.launch {
            prefsStore.setPreferredLanguage(languageCode)
            val snap = prefsStore.getSnapshot()
            if (snap.onboardingCompleted && snap.authToken.isNotBlank()) {
                authGateway.syncProfile(ProfileUpdateRequestDto(preferredLanguage = languageCode))
            }
        }
    }

    fun completeOnboarding() {
        viewModelScope.launch {
            prefsStore.setOnboardingCompleted(true)
        }
    }

    fun updateThemeMode(mode: String) {
        viewModelScope.launch {
            prefsStore.setThemeMode(mode)
        }
    }

    fun savePermissionsReview(micGranted: Boolean, cameraGranted: Boolean, locationGranted: Boolean) {
        viewModelScope.launch {
            prefsStore.setConsents(micGranted, cameraGranted, locationGranted)
            prefsStore.setPermissionsReviewed(true)
            val snap = prefsStore.getSnapshot()
            if (snap.authToken.isNotBlank()) {
                authGateway.syncProfile(
                    ProfileUpdateRequestDto(
                        micConsent = micGranted,
                        cameraConsent = cameraGranted,
                        locationConsent = locationGranted
                    )
                )
            }
        }
    }

    fun saveSelectedLocation(locationName: String, lat: Double, lon: Double) {
        viewModelScope.launch {
            prefsStore.setLocation(locationName, lat, lon)
            authGateway.syncProfile(
                ProfileUpdateRequestDto(
                    district = locationName,
                    latitude = lat,
                    longitude = lon
                )
            )
            if (prefsStore.getSnapshot().notificationsEnabled) {
                alertRepository.syncAlerts(lat, lon, locationName)
            }
        }
    }

    fun updateVoiceSettings(autoSpeak: Boolean, speed: Float) {
        viewModelScope.launch {
            prefsStore.setVoiceSettings(autoSpeak, speed)
            val res = authGateway.syncProfile(
                ProfileUpdateRequestDto(autoSpeakResponses = autoSpeak, voiceSpeed = speed)
            )
            _statusMessage.value = when (res) {
                is DataOutcome.Success -> "Voice settings saved."
                is DataOutcome.Failure -> res.message
            }
        }
    }

    fun updateNotificationsEnabled(enabled: Boolean) {
        viewModelScope.launch {
            prefsStore.setNotificationsEnabled(enabled)
            _statusMessage.value = if (enabled) "Agricultural alerts enabled." else "Agricultural alerts muted."
        }
    }

    fun updateFarmProfile(
        fullName: String,
        district: String,
        state: String,
        primaryCrop: String,
        soilType: String,
        irrigationMethod: String
    ) {
        viewModelScope.launch {
            prefsStore.setFarmProfile(fullName, district, state, primaryCrop, soilType, irrigationMethod)
            val res = authGateway.syncProfile(
                ProfileUpdateRequestDto(
                    fullName = fullName,
                    district = district,
                    state = state,
                    primaryCrops = listOf(primaryCrop).filter { it.isNotBlank() },
                    soilType = soilType,
                    irrigationMethod = irrigationMethod
                )
            )
            _statusMessage.value = when (res) {
                is DataOutcome.Success -> "Farm profile saved and synced."
                is DataOutcome.Failure -> res.message
            }
        }
    }

    fun updateBackendUrl(url: String) {
        viewModelScope.launch {
            val validated = com.agrivoice.ai.data.remote.ApiClientProvider.normalizeAndValidateUrl(
                url,
                com.agrivoice.ai.BuildConfig.DEBUG
            )
            validated.onFailure { err ->
                _statusMessage.value = err.message ?: "Invalid backend URL format."
                return@launch
            }
            val cleanUrl = validated.getOrThrow()
            prefsStore.setBackendBaseUrl(cleanUrl)
            prefsStore.clearAuth()
            val ok = authGateway.checkHealthAndRefresh()
            _backendReachable.value = ok
            _statusMessage.value = if (ok) {
                "Server URL updated ($cleanUrl) and connected."
            } else {
                "Server URL saved ($cleanUrl), but server did not respond to /health."
            }
        }
    }

    fun registerOrLoginFarmer(phone: String, pin: String, fullName: String, languageCode: String) {
        viewModelScope.launch {
            if (phone.trim().length < 8 || pin.trim().length < 4) {
                _statusMessage.value = "Enter a valid phone number (8+ digits) and 4+ digit PIN."
                return@launch
            }
            val res = authGateway.registerOrLogin(phone.trim(), pin.trim(), fullName.trim().ifBlank { "Farmer" }, languageCode)
            _statusMessage.value = when (res) {
                is DataOutcome.Success -> {
                    authGateway.fetchRemoteProfile()
                    "Signed in and synced farmer profile."
                }
                is DataOutcome.Failure -> res.message
            }
        }
    }

    fun logoutFarmer() {
        viewModelScope.launch {
            authGateway.logout()
            _statusMessage.value = "Signed out of current session."
        }
    }

    fun deleteFarmerAccount(onDeleted: () -> Unit) {
        viewModelScope.launch {
            when (val res = authGateway.deleteAccount()) {
                is DataOutcome.Success -> {
                    _statusMessage.value = "Account and local data deleted."
                    onDeleted()
                }
                is DataOutcome.Failure -> _statusMessage.value = res.message
            }
        }
    }

    fun syncPendingNow() {
        viewModelScope.launch {
            val count = pendingSyncManager.flushPending()
            _statusMessage.value = if (count > 0) "Synced $count queued item(s)." else "Everything is up to date."
        }
    }

    fun scheduleDeferredSync() {
        pendingSyncManager.scheduleDeferredSync()
    }

    fun clearStatusMessage() {
        _statusMessage.value = null
    }
}
