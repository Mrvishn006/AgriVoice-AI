package com.agrivoice.ai

import com.agrivoice.ai.data.remote.AgriApiService
import com.agrivoice.ai.data.remote.ApiClientProvider
import com.agrivoice.ai.data.remote.CropDoctorResponseDto
import com.agrivoice.ai.data.remote.ForecastDayDto
import com.agrivoice.ai.data.remote.IrrigationAdviceRequestDto
import com.agrivoice.ai.data.remote.WeatherResponseDto
import com.agrivoice.ai.data.repository.CropDoctorGateway
import com.agrivoice.ai.data.repository.DataOutcome
import com.agrivoice.ai.ml.OfflineAgronomyEngine
import com.agrivoice.ai.ml.OfflineCropDoctorClassifier
import com.agrivoice.ai.ui.viewmodel.CropDoctorViewModel
import com.agrivoice.ai.ui.viewmodel.parseMandiVoiceQuery
import com.google.gson.Gson
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import okhttp3.OkHttpClient
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.io.File
import java.net.ServerSocket
import kotlin.math.abs

@OptIn(ExperimentalCoroutinesApi::class)
class OfflineJourneysAndParityTest {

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
    fun urlNormalizationAllowsLanInDebugAndBlocksPlaceholderOrCleartextInRelease() {
        val lan = ApiClientProvider.normalizeAndValidateUrl("192.168.1.21:8000", isDebugBuild = true)
        assertTrue(lan.isSuccess)
        assertEquals("http://192.168.1.21:8000/", lan.getOrThrow())

        val relHttp = ApiClientProvider.normalizeAndValidateUrl("http://api.myfarm.in", isDebugBuild = false)
        assertTrue(relHttp.isFailure)

        val relPlaceholder = ApiClientProvider.normalizeAndValidateUrl("https://api.agrivoice.example.com/", isDebugBuild = false)
        assertTrue(relPlaceholder.isFailure)

        val validProd = ApiClientProvider.normalizeAndValidateUrl("https://api.agrivoice-real.in", isDebugBuild = false)
        assertTrue(validProd.isSuccess)
        assertEquals("https://api.agrivoice-real.in/", validProd.getOrThrow())
    }

    @Test
    fun argbPixelPreprocessingMatchesPytorchImagenetNormalization() {
        // Known ARGB pixels in 2x2 grid: pure white (255,255,255) and pure green (0,255,0)
        val pixels = intArrayOf(
            0xFFFFFFFF.toInt(),
            0xFF00FF00.toInt(),
            0xFF804020.toInt(),
            0xFF000000.toInt()
        )
        val buf = OfflineCropDoctorClassifier.argbPixelsToNormalizedNchw(pixels, w = 2, h = 2)
        val plane = 4
        // Pixel 0 (white -> 1.0f): R=(1-0.485)/0.229, G=(1-0.456)/0.224, B=(1-0.406)/0.225
        assertTrue(abs(buf.get(0) - ((1.0f - 0.485f) / 0.229f)) < 1e-4f)
        assertTrue(abs(buf.get(plane + 0) - ((1.0f - 0.456f) / 0.224f)) < 1e-4f)
        assertTrue(abs(buf.get(2 * plane + 0) - ((1.0f - 0.406f) / 0.225f)) < 1e-4f)

        // Pixel 1 (pure green -> R=0, G=1, B=0)
        assertTrue(abs(buf.get(1) - (-0.485f / 0.229f)) < 1e-4f)
        assertTrue(abs(buf.get(plane + 1) - ((1.0f - 0.456f) / 0.224f)) < 1e-4f)
        assertTrue(abs(buf.get(2 * plane + 1) - (-0.406f / 0.225f)) < 1e-4f)
    }

    @Test
    fun offlineAgronomyCoversCropConsultationGreetingsIrrigationKnowledgeAndSchemes() {
        val ctx = mapOf(
            "crop_type" to "Chilli",
            "confidence_level" to "high",
            "safe_next_steps" to listOf("Monitor underside for mites and consult KVK."),
            "prevention_guidance" to listOf("Install blue sticky traps.")
        )
        val consultTe = OfflineAgronomyEngine.answerOffline(
            question = "ఇప్పుడు ఏం చేయాలి?",
            languageCode = "te",
            sessionId = "s-off-1",
            cropContext = ctx
        )
        assertNotNull(consultTe)
        assertEquals("offline_crop_consultation", consultTe!!.providerUsed)
        assertTrue(consultTe.answerText.contains("Chilli"))
        assertFalse(consultTe.isLiveAi)

        val paddyHi = OfflineAgronomyEngine.answerOffline("धान में कितना पानी चाहिए", "hi", "s-off-2")
        assertNotNull(paddyHi)
        assertEquals("irrigation", paddyHi!!.intent)

        val cachedWeather = WeatherResponseDto(
            locationName = "Warangal",
            latitude = 17.97,
            longitude = 79.59,
            temperatureC = 29f,
            humidityPct = 70f,
            windSpeedKmh = 6f,
            rainfallMm = 2f,
            condition = "Rain",
            forecast = listOf(
                ForecastDayDto("2026-11-29", 30f, 22f, 18f, 80f, "Moderate rain"),
                ForecastDayDto("2026-11-30", 29f, 21f, 5f, 40f, "Cloudy")
            ),
            farmingAlerts = emptyList(),
            dataSource = "Open-Meteo",
            isLive = false,
            isCached = true,
            lastUpdated = "2026-11-29T06:00:00Z"
        )
        val irr = OfflineAgronomyEngine.calculateIrrigationOffline(
            IrrigationAdviceRequestDto(
                crop = "Cotton",
                soilType = "Black cotton soil",
                irrigationMethod = "Drip",
                growthStage = "Flowering",
                locationName = "Warangal",
                latitude = 17.97,
                longitude = 79.59,
                languageCode = "en"
            ),
            cachedWeather
        )
        assertTrue(irr.sufficientInfo)
        assertEquals("delay_rain_expected", irr.actionStatus)

        assertTrue(OfflineAgronomyEngine.bundledKnowledgeBaseline("te").isNotEmpty())
        assertTrue(OfflineAgronomyEngine.bundledSchemesBaseline().all { it.officialUrl.startsWith("https://") })
    }

    @Test
    fun retrofitWireSerializationMatchesFastApiMandiAndCropDoctorPayloads() {
        // Verifies exact DTO decoding from FastAPI JSON payloads over real local TCP socket
        val server = ServerSocket(0, 1, java.net.InetAddress.getByName("127.0.0.1"))
        val port = server.localPort
        val mockThread = Thread {
            server.accept().use { sock ->
                val reader = sock.getInputStream().bufferedReader()
                while (true) {
                    val line = reader.readLine() ?: break
                    if (line.isEmpty()) break
                }
                val body = """
                    {
                      "items": [{
                        "commodity": "Cotton",
                        "variety": "Local",
                        "grade": "FAQ",
                        "market_name": "Warangal APMC",
                        "district": "Warangal",
                        "state": "Telangana",
                        "min_price_inr": 7400.0,
                        "max_price_inr": 7900.0,
                        "modal_price_inr": 7700.0,
                        "price_per_kg_inr": 77.0,
                        "unit": "Quintal",
                        "price_date": "2026-11-29",
                        "data_source": "Agmarknet (data.gov.in Current Daily)",
                        "source_status": "LIVE OFFICIAL DATA",
                        "is_live": true,
                        "is_demo": false
                      }],
                      "is_live": true,
                      "is_demo": false,
                      "status": "LIVE OFFICIAL DATA",
                      "data_source": "Agmarknet (data.gov.in Current Daily)",
                      "notice": "Retrieved 1 validated record.",
                      "last_updated": "2026-11-29T03:00:00Z",
                      "total": 1,
                      "page": 1,
                      "page_size": 25
                    }
                """.trimIndent()
                val httpResp = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: ${body.toByteArray().size}\r\nConnection: close\r\n\r\n$body"
                sock.getOutputStream().write(httpResp.toByteArray())
                sock.getOutputStream().flush()
            }
        }
        mockThread.start()

        val api = Retrofit.Builder()
            .baseUrl("http://127.0.0.1:$port/")
            .client(OkHttpClient())
            .addConverterFactory(GsonConverterFactory.create(Gson()))
            .build()
            .create(AgriApiService::class.java)

        runTest {
            val dto = api.getMandiPrices(commodity = "Cotton", state = "Telangana", market = "Warangal")
            assertEquals("LIVE OFFICIAL DATA", dto.status)
            assertTrue(dto.isLive)
            assertEquals("Warangal APMC", dto.items.first().marketName)
            assertEquals(77.0, dto.items.first().pricePerKgInr ?: 0.0, 0.01)
        }
        mockThread.join(2000)
        server.close()

        // Ensure Telugu voice mandi parser matches exact query
        val q = parseMandiVoiceQuery("Warangal lo patti dhara entha?")
        assertEquals("Cotton", q.commodity)
        assertEquals("Warangal", q.market)
        assertEquals("Telangana", q.state)
    }

    @Test
    fun cropDoctorDeleteNegativeOfflineIdDoesNotFail() = runTest {
        val gateway = object : CropDoctorGateway {
            override suspend fun analyzeImage(
                imageFile: File,
                cropType: String?,
                cropAgeDays: Int?,
                symptoms: String?,
                affectedArea: String?,
                languageCode: String
            ): DataOutcome<CropDoctorResponseDto> = DataOutcome.Failure("Offline")

            override suspend fun getHistory(): DataOutcome<List<CropDoctorResponseDto>> = DataOutcome.Success(emptyList())
            override suspend fun deleteRecord(analysisId: Long): DataOutcome<Boolean> = DataOutcome.Success(true)
        }
        val vm = CropDoctorViewModel(gateway)
        vm.deleteRecord(-123456L)
        advanceUntilIdle()
        assertEquals(0, vm.uiState.value.history.size)
        assertEquals(null, vm.uiState.value.errorMessage)
    }
}
