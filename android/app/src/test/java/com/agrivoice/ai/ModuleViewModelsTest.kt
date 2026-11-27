package com.agrivoice.ai

import com.agrivoice.ai.data.remote.GeocodedLocationItemDto
import com.agrivoice.ai.data.remote.MandiPriceItemDto
import com.agrivoice.ai.data.remote.MandiPriceResponseDto
import com.agrivoice.ai.data.remote.WeatherResponseDto
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.data.repository.MandiGateway
import com.agrivoice.ai.data.repository.WeatherGateway
import com.agrivoice.ai.location.DeviceLocationResult
import com.agrivoice.ai.location.LocationGateway
import com.agrivoice.ai.location.LocationPermissionLevel
import com.agrivoice.ai.ui.viewmodel.MandiViewModel
import com.agrivoice.ai.ui.viewmodel.WeatherViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ModuleViewModelsTest {

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    private fun sampleWeatherDto(lat: Double, lon: Double, locationName: String?): WeatherResponseDto {
        return WeatherResponseDto(
            locationName = locationName ?: "${lat}, ${lon}",
            latitude = lat,
            longitude = lon,
            temperatureC = 29.5f,
            apparentTemperatureC = 31.0f,
            humidityPct = 65f,
            windSpeedKmh = 10f,
            windDirectionDeg = 90f,
            windDirectionCardinal = "E",
            rainfallMm = 0f,
            precipitationProbabilityPct = 20f,
            condition = "Partly cloudy",
            hourlyForecast = emptyList(),
            forecast = emptyList(),
            farmingAlerts = emptyList(),
            dataSource = "Open-Meteo",
            isLive = false,
            isCached = true,
            lastUpdated = "2026-11-27T09:00:00Z"
        )
    }

    @Test
    fun weatherViewModelExposesCachedTimestampWhenOffline() = runTest {
        val fakeWeather = object : WeatherGateway {
            override suspend fun fetchWeather(
                lat: Double,
                lon: Double,
                locationName: String?
            ): DataOutcome<WeatherResponseDto> {
                return DataOutcome.Success(
                    sampleWeatherDto(lat, lon, locationName),
                    fromCache = true,
                    cachedAtEpochMs = 1764234000000L
                )
            }

            override suspend fun searchLocations(query: String): DataOutcome<List<GeocodedLocationItemDto>> {
                return DataOutcome.Success(emptyList())
            }
        }
        val vm = WeatherViewModel(fakeWeather)
        vm.loadWeather(17.3850, 78.4867, "Hyderabad")
        advanceUntilIdle()

        assertTrue(vm.uiState.value.fromCache)
        assertNotNull(vm.uiState.value.cachedAtEpochMs)
        assertEquals("Hyderabad", vm.uiState.value.weather?.locationName)
    }

    @Test
    fun weatherViewModelHandlesGpsStatesAndManualLocationSearch() = runTest {
        var nextLocationResult: DeviceLocationResult = DeviceLocationResult.Success(
            latitude = 18.0001,
            longitude = 79.5882,
            displayName = "Warangal, Telangana",
            permissionLevel = LocationPermissionLevel.PRECISE,
            reverseGeocoded = true
        )
        var permLevel = LocationPermissionLevel.PRECISE

        val fakeLocation = object : LocationGateway {
            override fun getPermissionLevel(): LocationPermissionLevel = permLevel
            override fun isLocationServiceEnabled(): Boolean = true
            override suspend fun fetchCurrentLocation(): DeviceLocationResult = nextLocationResult
        }

        val fakeWeather = object : WeatherGateway {
            override suspend fun fetchWeather(
                lat: Double,
                lon: Double,
                locationName: String?
            ): DataOutcome<WeatherResponseDto> {
                return DataOutcome.Success(sampleWeatherDto(lat, lon, locationName), fromCache = false)
            }

            override suspend fun searchLocations(query: String): DataOutcome<List<GeocodedLocationItemDto>> {
                return DataOutcome.Success(
                    listOf(
                        GeocodedLocationItemDto(
                            name = "Nizamabad",
                            admin2 = "Nizamabad",
                            admin1 = "Telangana",
                            country = "India",
                            latitude = 18.6725,
                            longitude = 78.0941
                        )
                    )
                )
            }
        }

        val vm = WeatherViewModel(fakeWeather, fakeLocation)
        var resolvedName = ""
        vm.detectDeviceLocationAndLoadWeather { name, _, _ -> resolvedName = name }
        advanceUntilIdle()

        assertEquals("Warangal, Telangana", resolvedName)
        assertEquals("Warangal, Telangana", vm.uiState.value.weather?.locationName)
        assertTrue(vm.uiState.value.locationNotice?.contains("precise GPS", ignoreCase = true) == true)

        // Approximate permission + reverse geocode unavailable fallback
        permLevel = LocationPermissionLevel.APPROXIMATE
        nextLocationResult = DeviceLocationResult.Success(
            latitude = 17.9,
            longitude = 79.5,
            displayName = "17.9000, 79.5000",
            permissionLevel = LocationPermissionLevel.APPROXIMATE,
            reverseGeocoded = false
        )
        vm.detectDeviceLocationAndLoadWeather { name, _, _ -> resolvedName = name }
        advanceUntilIdle()
        assertEquals("17.9000, 79.5000", resolvedName)
        assertTrue(vm.uiState.value.locationNotice?.contains("approximate", ignoreCase = true) == true)
        assertTrue(vm.uiState.value.locationNotice?.contains("place name lookup unavailable", ignoreCase = true) == true)

        // GPS disabled state
        nextLocationResult = DeviceLocationResult.Failure("GPS off", gpsDisabled = true)
        vm.detectDeviceLocationAndLoadWeather { _, _, _ -> }
        advanceUntilIdle()
        assertTrue(vm.uiState.value.gpsDisabled)
        assertFalse(vm.uiState.value.permissionDenied)

        // Permission denied state
        permLevel = LocationPermissionLevel.DENIED
        nextLocationResult = DeviceLocationResult.Failure("Permission denied", permissionDenied = true)
        vm.detectDeviceLocationAndLoadWeather { _, _, _ -> }
        advanceUntilIdle()
        assertTrue(vm.uiState.value.permissionDenied)

        // Manual search + short query guard + select location
        vm.searchLocations("a")
        assertNotNull(vm.uiState.value.searchError)

        vm.searchLocations("Nizamabad")
        advanceUntilIdle()
        assertEquals(1, vm.uiState.value.searchResults.size)

        vm.selectSearchedLocation(vm.uiState.value.searchResults.first()) { name, _, _ ->
            resolvedName = name
        }
        advanceUntilIdle()
        assertEquals("Nizamabad, Telangana", resolvedName)
        assertEquals("Nizamabad, Telangana", vm.uiState.value.weather?.locationName)

        // Invalid coordinate rejection
        vm.loadWeather(200.0, 78.0, "Invalid")
        assertNotNull(vm.uiState.value.errorMessage)
    }

    @Test
    fun mandiViewModelPreservesDemoFlagAndHandlesError() = runTest {
        var shouldFail = false
        val fakeMandi = object : MandiGateway {
            override suspend fun fetchPrices(
                commodity: String?,
                state: String?,
                market: String?
            ): DataOutcome<MandiPriceResponseDto> {
                if (shouldFail) return DataOutcome.Failure("Mandi timeout")
                return DataOutcome.Success(
                    MandiPriceResponseDto(
                        items = listOf(
                            MandiPriceItemDto(
                                commodity = "Cotton",
                                variety = "Bunny",
                                marketName = "Guntur",
                                district = "Guntur",
                                state = "Andhra Pradesh",
                                minPriceInr = 6650.0,
                                maxPriceInr = 7380.0,
                                modalPriceInr = 7050.0,
                                unit = "Quintal",
                                priceDate = "2026-11-20",
                                dataSource = "Demo",
                                isLive = false,
                                isDemo = true
                            )
                        ),
                        isLive = false,
                        isDemo = true,
                        dataSource = "Demo Reference",
                        notice = "DEMONSTRATION DATA ONLY",
                        lastUpdated = "2026-11-27T10:00:00Z"
                    )
                )
            }
        }

        val vm = MandiViewModel(fakeMandi)
        vm.loadPrices("Cotton")
        advanceUntilIdle()
        assertTrue(vm.uiState.value.data?.isDemo == true)
        assertFalse(vm.uiState.value.data?.isLive == true)

        shouldFail = true
        vm.loadPrices("Cotton")
        advanceUntilIdle()
        assertEquals("Mandi timeout", vm.uiState.value.errorMessage)
    }
}
