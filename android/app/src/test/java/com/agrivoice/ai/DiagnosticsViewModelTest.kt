package com.agrivoice.ai

import com.agrivoice.ai.data.repository.DiagnosticsGateway
import com.agrivoice.ai.data.repository.DiagnosticsSnapshot
import com.agrivoice.ai.ui.viewmodel.DiagnosticsViewModel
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
class DiagnosticsViewModelTest {

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun refreshDiagnosticsPopulatesLiveAndOfflineSnapshots() = runTest {
        var simulateOffline = false
        val fakeDiag = object : DiagnosticsGateway {
            override suspend fun runDiagnostics(): DiagnosticsSnapshot {
                return if (!simulateOffline) {
                    DiagnosticsSnapshot(
                        isInternetConnected = true,
                        isBackendReachable = true,
                        backendResponseTimeMs = 42L,
                        databaseStatus = "healthy",
                        aiServiceStatus = "rule_based_fallback",
                        weatherServiceStatus = "healthy (open_meteo)",
                        marketServiceStatus = "demo_reference_only",
                        emailServiceStatus = "not_configured",
                        authTokenValid = true,
                        lastSyncEpochMs = 1764234000000L,
                        backendUrl = "https://api.agrivoice.example.com/"
                    )
                } else {
                    DiagnosticsSnapshot(
                        isInternetConnected = false,
                        isBackendReachable = false,
                        backendResponseTimeMs = null,
                        databaseStatus = "Unavailable (No Internet)",
                        aiServiceStatus = "Unavailable (No Internet)",
                        weatherServiceStatus = "Unavailable (No Internet)",
                        marketServiceStatus = "Unavailable (No Internet)",
                        emailServiceStatus = "Unavailable (No Internet)",
                        authTokenValid = false,
                        lastSyncEpochMs = 1764234000000L,
                        backendUrl = "https://api.agrivoice.example.com/",
                        errorDetail = "Device reports no active internet connection."
                    )
                }
            }
        }

        val vm = DiagnosticsViewModel(fakeDiag)
        vm.refreshDiagnostics()
        advanceUntilIdle()

        val okSnap = vm.uiState.value.snapshot
        assertNotNull(okSnap)
        assertTrue(okSnap!!.isBackendReachable)
        assertEquals(42L, okSnap.backendResponseTimeMs)
        assertEquals("healthy", okSnap.databaseStatus)

        simulateOffline = true
        vm.refreshDiagnostics()
        advanceUntilIdle()

        val offSnap = vm.uiState.value.snapshot!!
        assertFalse(offSnap.isInternetConnected)
        assertFalse(offSnap.isBackendReachable)
        assertNotNull(offSnap.errorDetail)
    }
}
