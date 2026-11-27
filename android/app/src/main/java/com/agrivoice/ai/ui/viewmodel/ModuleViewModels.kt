package com.agrivoice.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.agrivoice.ai.data.remote.GeocodedLocationItemDto
import com.agrivoice.ai.data.remote.GovernmentSchemeDto
import com.agrivoice.ai.data.remote.IrrigationAdviceRequestDto
import com.agrivoice.ai.data.remote.IrrigationAdviceResponseDto
import com.agrivoice.ai.data.remote.KnowledgeArticleDto
import com.agrivoice.ai.data.remote.MandiPriceResponseDto
import com.agrivoice.ai.data.remote.WeatherResponseDto
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.IrrigationRepository
import com.agrivoice.ai.data.repository.KnowledgeRepository
import com.agrivoice.ai.data.repository.MandiGateway
import com.agrivoice.ai.data.repository.SchemesRepository
import com.agrivoice.ai.data.repository.WeatherGateway
import com.agrivoice.ai.location.DeviceLocationResult
import com.agrivoice.ai.location.LocationGateway
import com.agrivoice.ai.location.LocationPermissionLevel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class WeatherUiState(
    val isLoading: Boolean = false,
    val isLocating: Boolean = false,
    val isSearchingLocations: Boolean = false,
    val weather: WeatherResponseDto? = null,
    val fromCache: Boolean = false,
    val cachedAtEpochMs: Long? = null,
    val locationPermissionLevel: LocationPermissionLevel? = null,
    val locationNotice: String? = null,
    val permissionDenied: Boolean = false,
    val gpsDisabled: Boolean = false,
    val searchResults: List<GeocodedLocationItemDto> = emptyList(),
    val searchError: String? = null,
    val errorMessage: String? = null
)

class WeatherViewModel(
    private val repository: WeatherGateway,
    private val locationGateway: LocationGateway? = null
) : ViewModel() {
    private val _uiState = MutableStateFlow(WeatherUiState())
    val uiState: StateFlow<WeatherUiState> = _uiState.asStateFlow()

    private var weatherRequestSeq = 0L

    fun loadWeather(lat: Double, lon: Double, locationName: String?) {
        if (lat.isNaN() || lon.isNaN() || lat < -90.0 || lat > 90.0 || lon < -180.0 || lon > 180.0) {
            _uiState.value = _uiState.value.copy(
                isLoading = false,
                errorMessage = "Invalid location coordinates ($lat, $lon)."
            )
            return
        }
        val reqId = ++weatherRequestSeq
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            when (val res = repository.fetchWeather(lat, lon, locationName)) {
                is DataOutcome.Success -> {
                    if (reqId == weatherRequestSeq) {
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            weather = res.data,
                            fromCache = res.fromCache,
                            cachedAtEpochMs = res.cachedAtEpochMs,
                            errorMessage = null
                        )
                    }
                }
                is DataOutcome.Failure -> {
                    if (reqId == weatherRequestSeq) {
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            errorMessage = res.message
                        )
                    }
                }
            }
        }
    }

    fun detectDeviceLocationAndLoadWeather(
        onLocationResolved: (name: String, lat: Double, lon: Double) -> Unit
    ) {
        val locMgr = locationGateway ?: return
        if (_uiState.value.isLocating) return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(
                isLocating = true,
                locationNotice = null,
                permissionDenied = false,
                gpsDisabled = false,
                errorMessage = null
            )
            when (val res = locMgr.fetchCurrentLocation()) {
                is DeviceLocationResult.Success -> {
                    val notice = buildString {
                        append(
                            if (res.permissionLevel == LocationPermissionLevel.APPROXIMATE) {
                                "Using approximate device location"
                            } else {
                                "Using precise GPS location"
                            }
                        )
                        if (!res.reverseGeocoded) {
                            append(" (place name lookup unavailable; showing coordinates)")
                        }
                    }
                    _uiState.value = _uiState.value.copy(
                        isLocating = false,
                        locationPermissionLevel = res.permissionLevel,
                        locationNotice = notice,
                        permissionDenied = false,
                        gpsDisabled = false
                    )
                    onLocationResolved(res.displayName, res.latitude, res.longitude)
                    loadWeather(res.latitude, res.longitude, res.displayName)
                }
                is DeviceLocationResult.Failure -> {
                    _uiState.value = _uiState.value.copy(
                        isLocating = false,
                        locationPermissionLevel = locMgr.getPermissionLevel(),
                        locationNotice = res.reason,
                        permissionDenied = res.permissionDenied,
                        gpsDisabled = res.gpsDisabled
                    )
                }
            }
        }
    }

    fun searchLocations(query: String) {
        val clean = query.trim()
        if (clean.length < 2) {
            _uiState.value = _uiState.value.copy(
                searchResults = emptyList(),
                searchError = "Enter at least 2 characters (village, town, district, or PIN)."
            )
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isSearchingLocations = true, searchError = null)
            when (val res = repository.searchLocations(clean)) {
                is DataOutcome.Success -> {
                    _uiState.value = _uiState.value.copy(
                        isSearchingLocations = false,
                        searchResults = res.data,
                        searchError = if (res.data.isEmpty()) "No matching locations found for '$clean'." else null
                    )
                }
                is DataOutcome.Failure -> {
                    _uiState.value = _uiState.value.copy(
                        isSearchingLocations = false,
                        searchResults = emptyList(),
                        searchError = res.message
                    )
                }
            }
        }
    }

    fun selectSearchedLocation(
        item: GeocodedLocationItemDto,
        onLocationSaved: (name: String, lat: Double, lon: Double) -> Unit
    ) {
        val label = item.displayLabel()
        _uiState.value = _uiState.value.copy(
            searchResults = emptyList(),
            searchError = null,
            locationNotice = "Selected manual location: $label"
        )
        onLocationSaved(label, item.latitude, item.longitude)
        loadWeather(item.latitude, item.longitude, label)
    }
}

data class MandiUiState(
    val isLoading: Boolean = false,
    val data: MandiPriceResponseDto? = null,
    val fromCache: Boolean = false,
    val cachedAtEpochMs: Long? = null,
    val errorMessage: String? = null
)

class MandiViewModel(private val repository: MandiGateway) : ViewModel() {
    private val _uiState = MutableStateFlow(MandiUiState())
    val uiState: StateFlow<MandiUiState> = _uiState.asStateFlow()

    fun loadPrices(commodity: String? = null, state: String? = null, market: String? = null) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            when (val res = repository.fetchPrices(commodity, state, market)) {
                is DataOutcome.Success -> _uiState.value = MandiUiState(
                    isLoading = false,
                    data = res.data,
                    fromCache = res.fromCache,
                    cachedAtEpochMs = res.cachedAtEpochMs
                )
                is DataOutcome.Failure -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    errorMessage = res.message
                )
            }
        }
    }
}

data class IrrigationUiState(
    val isLoading: Boolean = false,
    val advice: IrrigationAdviceResponseDto? = null,
    val errorMessage: String? = null
)

class IrrigationViewModel(private val repository: IrrigationRepository) : ViewModel() {
    private val _uiState = MutableStateFlow(IrrigationUiState())
    val uiState: StateFlow<IrrigationUiState> = _uiState.asStateFlow()

    fun requestAdvice(
        crop: String,
        soilType: String,
        method: String,
        stage: String,
        locationName: String?,
        lat: Double?,
        lon: Double?,
        languageCode: String
    ) {
        viewModelScope.launch {
            _uiState.value = IrrigationUiState(isLoading = true)
            val req = IrrigationAdviceRequestDto(
                crop = crop,
                soilType = soilType,
                irrigationMethod = method,
                growthStage = stage,
                locationName = locationName,
                latitude = lat,
                longitude = lon,
                languageCode = languageCode
            )
            when (val res = repository.getAdvice(req)) {
                is DataOutcome.Success -> _uiState.value = IrrigationUiState(advice = res.data)
                is DataOutcome.Failure -> _uiState.value = IrrigationUiState(errorMessage = res.message)
            }
        }
    }
}

data class KnowledgeUiState(
    val isLoading: Boolean = false,
    val articles: List<KnowledgeArticleDto> = emptyList(),
    val fromCache: Boolean = false,
    val errorMessage: String? = null
)

class KnowledgeViewModel(private val repository: KnowledgeRepository) : ViewModel() {
    private val _uiState = MutableStateFlow(KnowledgeUiState())
    val uiState: StateFlow<KnowledgeUiState> = _uiState.asStateFlow()

    fun loadArticles(category: String? = null, query: String? = null, languageCode: String = "en") {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            when (val res = repository.getArticles(category, query, languageCode)) {
                is DataOutcome.Success -> _uiState.value = KnowledgeUiState(
                    articles = res.data,
                    fromCache = res.fromCache
                )
                is DataOutcome.Failure -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    errorMessage = res.message
                )
            }
        }
    }
}

data class SchemesUiState(
    val isLoading: Boolean = false,
    val schemes: List<GovernmentSchemeDto> = emptyList(),
    val fromCache: Boolean = false,
    val errorMessage: String? = null
)

class SchemesViewModel(private val repository: SchemesRepository) : ViewModel() {
    private val _uiState = MutableStateFlow(SchemesUiState())
    val uiState: StateFlow<SchemesUiState> = _uiState.asStateFlow()

    fun loadSchemes(category: String? = null, query: String? = null) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            when (val res = repository.getSchemes(category, query)) {
                is DataOutcome.Success -> _uiState.value = SchemesUiState(
                    schemes = res.data,
                    fromCache = res.fromCache
                )
                is DataOutcome.Failure -> _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    errorMessage = res.message
                )
            }
        }
    }
}
