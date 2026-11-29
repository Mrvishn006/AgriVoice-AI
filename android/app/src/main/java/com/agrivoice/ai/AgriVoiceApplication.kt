package com.agrivoice.ai

import android.app.Application
import com.agrivoice.ai.data.local.AgriDatabase
import com.agrivoice.ai.data.local.UserPreferencesStore
import com.agrivoice.ai.data.remote.ApiClientProvider
import com.agrivoice.ai.data.remote.ConnectivityObserver
import com.agrivoice.ai.data.repository.AlertRepository
import com.agrivoice.ai.data.repository.AuthRepository
import com.agrivoice.ai.data.repository.CropDoctorRepository
import com.agrivoice.ai.data.repository.CropRepository
import com.agrivoice.ai.data.repository.DiagnosticsRepository
import com.agrivoice.ai.data.repository.EmailRepository
import com.agrivoice.ai.data.repository.IrrigationRepository
import com.agrivoice.ai.data.repository.KnowledgeRepository
import com.agrivoice.ai.data.repository.MandiRepository
import com.agrivoice.ai.data.repository.PendingSyncManager
import com.agrivoice.ai.data.repository.SchemesRepository
import com.agrivoice.ai.data.repository.VoiceAssistantRepository
import com.agrivoice.ai.data.repository.WeatherRepository
import com.agrivoice.ai.data.sync.SyncWorker
import com.agrivoice.ai.diagnostics.CrashMonitor
import com.agrivoice.ai.location.DeviceLocationManager
import com.agrivoice.ai.ml.OfflineCropDoctorClassifier
import com.agrivoice.ai.voice.VoiceInputManager
import com.agrivoice.ai.voice.VoiceOutputManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class AgriVoiceApplication : Application() {

    private val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    lateinit var prefsStore: UserPreferencesStore
        private set
    lateinit var database: AgriDatabase
        private set
    lateinit var connectivityObserver: ConnectivityObserver
        private set
    lateinit var deviceLocationManager: DeviceLocationManager
        private set
    lateinit var offlineCropDoctorClassifier: OfflineCropDoctorClassifier
        private set
    lateinit var apiClientProvider: ApiClientProvider
        private set
    lateinit var authRepository: AuthRepository
        private set
    lateinit var emailRepository: EmailRepository
        private set
    lateinit var diagnosticsRepository: DiagnosticsRepository
        private set
    lateinit var voiceAssistantRepository: VoiceAssistantRepository
        private set
    lateinit var cropDoctorRepository: CropDoctorRepository
        private set
    lateinit var weatherRepository: WeatherRepository
        private set
    lateinit var mandiRepository: MandiRepository
        private set
    lateinit var cropRepository: CropRepository
        private set
    lateinit var alertRepository: AlertRepository
        private set
    lateinit var irrigationRepository: IrrigationRepository
        private set
    lateinit var knowledgeRepository: KnowledgeRepository
        private set
    lateinit var schemesRepository: SchemesRepository
        private set
    lateinit var pendingSyncManager: PendingSyncManager
        private set
    lateinit var voiceOutputManager: VoiceOutputManager
        private set

    override fun onCreate() {
        super.onCreate()
        CrashMonitor.install(this)
        prefsStore = UserPreferencesStore(this)
        database = AgriDatabase.getInstance(this)
        connectivityObserver = ConnectivityObserver(this)
        deviceLocationManager = DeviceLocationManager(this)
        offlineCropDoctorClassifier = OfflineCropDoctorClassifier(this)
        apiClientProvider = ApiClientProvider(prefsStore)
        authRepository = AuthRepository(apiClientProvider, prefsStore, database, connectivityObserver = connectivityObserver)
        emailRepository = EmailRepository(apiClientProvider, prefsStore, authRepository)
        diagnosticsRepository = DiagnosticsRepository(apiClientProvider, prefsStore, connectivityObserver, offlineCropDoctorClassifier, this)
        voiceAssistantRepository = VoiceAssistantRepository(apiClientProvider, database, authRepository, connectivityObserver = connectivityObserver, prefsStore = prefsStore)
        cropDoctorRepository = CropDoctorRepository(apiClientProvider, authRepository, connectivityObserver = connectivityObserver, prefsStore = prefsStore, offlineClassifier = offlineCropDoctorClassifier, db = database)
        weatherRepository = WeatherRepository(apiClientProvider, database, authRepository, connectivityObserver = connectivityObserver, prefsStore = prefsStore)
        mandiRepository = MandiRepository(apiClientProvider, database, authRepository, connectivityObserver = connectivityObserver, prefsStore = prefsStore)
        cropRepository = CropRepository(apiClientProvider, database, authRepository)
        alertRepository = AlertRepository(apiClientProvider, database, authRepository)
        irrigationRepository = IrrigationRepository(apiClientProvider, authRepository, connectivityObserver = connectivityObserver, prefsStore = prefsStore, db = database)
        knowledgeRepository = KnowledgeRepository(apiClientProvider, database, authRepository, connectivityObserver = connectivityObserver, prefsStore = prefsStore)
        schemesRepository = SchemesRepository(apiClientProvider, database, authRepository, connectivityObserver = connectivityObserver, prefsStore = prefsStore)
        pendingSyncManager = PendingSyncManager(this, apiClientProvider, database, prefsStore, authRepository)
        voiceOutputManager = VoiceOutputManager(this)

        SyncWorker.schedulePeriodic(this)

        // Replay queued offline actions whenever connectivity returns
        appScope.launch {
            connectivityObserver.isOnline
                .collect { online ->
                    if (online) {
                        pendingSyncManager.flushPending()
                    }
                }
        }
    }

    fun createVoiceInputManager(): VoiceInputManager = VoiceInputManager(this)
}
