package com.agrivoice.ai.data.remote

import com.agrivoice.ai.BuildConfig
import com.agrivoice.ai.data.local.UserPreferencesStore
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import okhttp3.ConnectionPool
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference

class ApiClientProvider(private val prefsStore: UserPreferencesStore) {

    companion object {
        fun isAllowedEndpointUrl(url: String, isDebugBuild: Boolean = BuildConfig.DEBUG): Boolean {
            val trimmed = url.trim().lowercase()
            if (trimmed.startsWith("https://")) return true
            return isDebugBuild && trimmed.startsWith("http://")
        }

        fun isPlaceholderBackendUrl(url: String): Boolean {
            val lower = url.trim().lowercase()
            return lower.isBlank() ||
                lower.contains("example.com") ||
                lower.contains("example.org") ||
                lower.contains("example.net") ||
                lower.contains("api.agrivoice.example")
        }

        fun normalizeAndValidateUrl(
            rawUrl: String,
            isDebugBuild: Boolean = BuildConfig.DEBUG
        ): Result<String> {
            var cleaned = rawUrl.trim()
            if (cleaned.isEmpty()) {
                return Result.failure(IllegalArgumentException("Server URL cannot be empty."))
            }
            if (!cleaned.startsWith("http://", ignoreCase = true) &&
                !cleaned.startsWith("https://", ignoreCase = true)
            ) {
                cleaned = if (isDebugBuild) "http://$cleaned" else "https://$cleaned"
            }
            if (!cleaned.endsWith("/")) cleaned += "/"

            val parsed = try {
                java.net.URI(cleaned)
            } catch (_: Exception) {
                return Result.failure(IllegalArgumentException("Invalid server URL format: $rawUrl"))
            }
            if (parsed.host.isNullOrBlank()) {
                return Result.failure(IllegalArgumentException("Server URL is missing a valid host or IP address."))
            }
            if (!isAllowedEndpointUrl(cleaned, isDebugBuild)) {
                return Result.failure(IllegalStateException("Release builds require an https:// backend URL."))
            }
            if (!isDebugBuild && isPlaceholderBackendUrl(cleaned)) {
                return Result.failure(IllegalStateException("Placeholder backend URL ($cleaned) is not allowed in release builds."))
            }
            return Result.success(cleaned)
        }
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val tokenRef = AtomicReference("")
    private val baseUrlRef = AtomicReference(BuildConfig.DEFAULT_BASE_URL)
    private val serviceLock = Any()

    init {
        scope.launch {
            prefsStore.prefsFlow.collect { snap ->
                tokenRef.set(snap.authToken)
                if (snap.backendBaseUrl.isNotBlank()) {
                    baseUrlRef.set(snap.backendBaseUrl)
                }
            }
        }
    }

    @Volatile
    private var cachedBaseUrl: String = ""

    @Volatile
    private var cachedService: AgriApiService? = null

    private val authInterceptor = Interceptor { chain ->
        val token = tokenRef.get()
        val builder = chain.request().newBuilder()
            .addHeader("Accept", "application/json")
        if (token.isNotBlank()) {
            builder.addHeader("Authorization", "Bearer $token")
        }
        chain.proceed(builder.build())
    }

    private val loggingInterceptor = HttpLoggingInterceptor().apply {
        redactHeader("Authorization")
        redactHeader("Cookie")
        level = if (BuildConfig.DEBUG) HttpLoggingInterceptor.Level.BASIC else HttpLoggingInterceptor.Level.NONE
    }

    private val okHttpClient: OkHttpClient = OkHttpClient.Builder()
        .connectionPool(ConnectionPool(5, 5, TimeUnit.MINUTES))
        .retryOnConnectionFailure(true)
        .addInterceptor(authInterceptor)
        .addInterceptor(loggingInterceptor)
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build()

    suspend fun service(): AgriApiService {
        val snap = prefsStore.getSnapshot()
        tokenRef.set(snap.authToken)
        val rawUrl = snap.backendBaseUrl.ifBlank { BuildConfig.DEFAULT_BASE_URL }.trim()
        val normalized = normalizeAndValidateUrl(rawUrl, BuildConfig.DEBUG).getOrElse { throw it }
        baseUrlRef.set(normalized)

        val existing = cachedService
        if (existing != null && normalized == cachedBaseUrl) {
            return existing
        }
        synchronized(serviceLock) {
            val doubleCheck = cachedService
            if (doubleCheck != null && normalized == cachedBaseUrl) {
                return doubleCheck
            }
            val retrofit = Retrofit.Builder()
                .baseUrl(normalized)
                .client(okHttpClient)
                .addConverterFactory(GsonConverterFactory.create())
                .build()
            val created = retrofit.create(AgriApiService::class.java)
            cachedBaseUrl = normalized
            cachedService = created
            return created
        }
    }
}
