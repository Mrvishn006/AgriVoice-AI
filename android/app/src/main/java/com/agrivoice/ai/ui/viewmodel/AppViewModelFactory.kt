package com.agrivoice.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.agrivoice.ai.AgriVoiceApplication

class AppViewModelFactory(private val app: AgriVoiceApplication) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        return when {
            modelClass.isAssignableFrom(MainViewModel::class.java) ->
                MainViewModel(
                    prefsStore = app.prefsStore,
                    authGateway = app.authRepository,
                    cropRepository = app.cropRepository,
                    alertRepository = app.alertRepository,
                    pendingSyncManager = app.pendingSyncManager,
                    connectivityObserver = app.connectivityObserver
                ) as T
            modelClass.isAssignableFrom(VoiceAssistantViewModel::class.java) ->
                VoiceAssistantViewModel(app.voiceAssistantRepository) as T
            modelClass.isAssignableFrom(CropDoctorViewModel::class.java) ->
                CropDoctorViewModel(app.cropDoctorRepository, app.voiceAssistantRepository) as T
            modelClass.isAssignableFrom(WeatherViewModel::class.java) ->
                WeatherViewModel(app.weatherRepository, app.deviceLocationManager) as T
            modelClass.isAssignableFrom(MandiViewModel::class.java) ->
                MandiViewModel(app.mandiRepository) as T
            modelClass.isAssignableFrom(IrrigationViewModel::class.java) ->
                IrrigationViewModel(app.irrigationRepository) as T
            modelClass.isAssignableFrom(KnowledgeViewModel::class.java) ->
                KnowledgeViewModel(app.knowledgeRepository) as T
            modelClass.isAssignableFrom(SchemesViewModel::class.java) ->
                SchemesViewModel(app.schemesRepository) as T
            modelClass.isAssignableFrom(EmailViewModel::class.java) ->
                EmailViewModel(app.emailRepository) as T
            modelClass.isAssignableFrom(DiagnosticsViewModel::class.java) ->
                DiagnosticsViewModel(app.diagnosticsRepository) as T
            else -> throw IllegalArgumentException("Unknown ViewModel class: ${modelClass.name}")
        }
    }
}
