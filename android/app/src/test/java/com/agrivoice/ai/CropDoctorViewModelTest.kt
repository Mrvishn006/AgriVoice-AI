package com.agrivoice.ai

import com.agrivoice.ai.data.remote.CropDoctorResponseDto
import com.agrivoice.ai.data.remote.PossibleCauseDto
import com.agrivoice.ai.data.repository.CropDoctorGateway
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.ui.viewmodel.CropDoctorViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File

@OptIn(ExperimentalCoroutinesApi::class)
class CropDoctorViewModelTest {

    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    private class FakeCropDoctorGateway(private val shouldFail: Boolean = false) : CropDoctorGateway {
        override suspend fun analyzeImage(
            imageFile: File,
            cropType: String?,
            cropAgeDays: Int?,
            symptoms: String?,
            affectedArea: String?,
            languageCode: String
        ): DataOutcome<CropDoctorResponseDto> {
            if (shouldFail) return DataOutcome.Failure("Upload failed")
            return DataOutcome.Success(
                CropDoctorResponseDto(
                    analysisId = 42L,
                    cropType = cropType,
                    cropAgeDays = cropAgeDays,
                    possibleCauses = listOf(
                        PossibleCauseDto("Nitrogen deficiency", "Possible", "Lower leaves yellowing")
                    ),
                    confidenceLevel = "low",
                    confidenceScore = 0.25f,
                    followUpQuestions = listOf("Are lower leaves yellowing first?"),
                    safeNextSteps = listOf("Consult local KVK"),
                    preventionGuidance = listOf("Ensure proper drainage"),
                    recommendExpert = true,
                    disclaimer = "Preliminary AI triage only",
                    providerUsed = "safe_triage",
                    isLiveAi = false,
                    createdAt = "2026-11-27T10:00:00Z"
                )
            )
        }

        override suspend fun getHistory(): DataOutcome<List<CropDoctorResponseDto>> =
            DataOutcome.Success(emptyList())
    }

    @Test
    fun analyzeCropPhotoReturnsTriageAndAddsToHistory() = runTest {
        val vm = CropDoctorViewModel(FakeCropDoctorGateway())
        val tempFile = File.createTempFile("test_leaf", ".jpg")
        try {
            vm.analyzeCropPhoto(tempFile, "Cotton", "45", "Yellow leaves", "Patch", "en")
            advanceUntilIdle()
            val res = vm.uiState.value.result
            assertNotNull(res)
            assertEquals("low", res?.confidenceLevel)
            assertTrue(res?.recommendExpert == true)
            assertEquals(1, vm.uiState.value.history.size)
        } finally {
            tempFile.delete()
        }
    }

    @Test
    fun analyzeFailureUpdatesErrorState() = runTest {
        val vm = CropDoctorViewModel(FakeCropDoctorGateway(shouldFail = true))
        val tempFile = File.createTempFile("test_leaf", ".jpg")
        try {
            vm.analyzeCropPhoto(tempFile, "Cotton", "45", "Yellow leaves", "Patch", "en")
            advanceUntilIdle()
            assertEquals("Upload failed", vm.uiState.value.errorMessage)
        } finally {
            tempFile.delete()
        }
    }
}
