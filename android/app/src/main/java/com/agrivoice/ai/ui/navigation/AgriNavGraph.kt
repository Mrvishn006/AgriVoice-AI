package com.agrivoice.ai.ui.navigation

import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.agrivoice.ai.AgriVoiceApplication
import com.agrivoice.ai.ui.screens.CropDoctorScreen
import com.agrivoice.ai.ui.screens.DiagnosticsScreen
import com.agrivoice.ai.ui.screens.EmailOtpLoginScreen
import com.agrivoice.ai.ui.screens.EmailVerificationScreen
import com.agrivoice.ai.ui.screens.FarmingKnowledgeScreen
import com.agrivoice.ai.ui.screens.GovernmentSchemesScreen
import com.agrivoice.ai.ui.screens.HomeDashboardScreen
import com.agrivoice.ai.ui.screens.IrrigationAdvisorScreen
import com.agrivoice.ai.ui.screens.LanguageSelectionScreen
import com.agrivoice.ai.ui.screens.MandiPricesScreen
import com.agrivoice.ai.ui.screens.NotificationPreferencesScreen
import com.agrivoice.ai.ui.screens.OnboardingScreen
import com.agrivoice.ai.ui.screens.PasswordResetScreen
import com.agrivoice.ai.ui.screens.PermissionScreen
import com.agrivoice.ai.ui.screens.ProfileSettingsScreen
import com.agrivoice.ai.ui.screens.SplashScreen
import com.agrivoice.ai.ui.screens.VoiceAssistantScreen
import com.agrivoice.ai.ui.screens.WeatherDashboardScreen
import com.agrivoice.ai.ui.viewmodel.AppViewModelFactory
import com.agrivoice.ai.ui.viewmodel.CropDoctorViewModel
import com.agrivoice.ai.ui.viewmodel.DiagnosticsViewModel
import com.agrivoice.ai.ui.viewmodel.EmailViewModel
import com.agrivoice.ai.ui.viewmodel.IrrigationViewModel
import com.agrivoice.ai.ui.viewmodel.KnowledgeViewModel
import com.agrivoice.ai.ui.viewmodel.MainViewModel
import com.agrivoice.ai.ui.viewmodel.MandiViewModel
import com.agrivoice.ai.ui.viewmodel.SchemesViewModel
import com.agrivoice.ai.ui.viewmodel.VoiceAssistantViewModel
import com.agrivoice.ai.ui.viewmodel.WeatherViewModel

@Composable
fun AgriNavGraph(app: AgriVoiceApplication) {
    val navController = rememberNavController()
    val factory = remember { AppViewModelFactory(app) }

    val mainVm: MainViewModel = viewModel(factory = factory)
    val voiceVm: VoiceAssistantViewModel = viewModel(factory = factory)
    val cropDoctorVm: CropDoctorViewModel = viewModel(factory = factory)
    val weatherVm: WeatherViewModel = viewModel(factory = factory)
    val mandiVm: MandiViewModel = viewModel(factory = factory)
    val irrigationVm: IrrigationViewModel = viewModel(factory = factory)
    val knowledgeVm: KnowledgeViewModel = viewModel(factory = factory)
    val schemesVm: SchemesViewModel = viewModel(factory = factory)
    val emailVm: EmailViewModel = viewModel(factory = factory)
    val diagnosticsVm: DiagnosticsViewModel = viewModel(factory = factory)

    val prefs by mainVm.prefs.collectAsState()
    val prefsLoaded by mainVm.prefsLoaded.collectAsState()
    val isOnline by mainVm.isOnline.collectAsState()
    val pendingSyncCount by mainVm.pendingSyncCount.collectAsState()
    val alerts by mainVm.alerts.collectAsState()
    val crops by mainVm.crops.collectAsState()
    val remoteLanguages by mainVm.remoteLanguages.collectAsState()
    val mainStatus by mainVm.statusMessage.collectAsState()

    NavHost(
        navController = navController,
        startDestination = Screen.Splash.route
    ) {
        composable(Screen.Splash.route) {
            SplashScreen(
                prefsLoaded = prefsLoaded,
                onboardingCompleted = prefs.onboardingCompleted,
                permissionsReviewed = prefs.permissionsReviewed,
                onStartupInit = { mainVm.runStartupInitialization() },
                onNavigateNext = { nextRoute ->
                    navController.navigate(nextRoute) {
                        popUpTo(Screen.Splash.route) { inclusive = true }
                    }
                }
            )
        }

        composable(Screen.Onboarding.route) {
            OnboardingScreen(
                selectedLanguageCode = prefs.preferredLanguage,
                voiceOutputManager = app.voiceOutputManager,
                onSelectLanguage = { mainVm.selectLanguage(it) },
                onFinished = {
                    mainVm.completeOnboarding()
                    navController.navigate(Screen.LanguageSetup.route) {
                        popUpTo(Screen.Onboarding.route) { inclusive = true }
                    }
                }
            )
        }

        composable(Screen.LanguageSetup.route) {
            LanguageSelectionScreen(
                selectedLanguageCode = prefs.preferredLanguage,
                remoteLanguages = remoteLanguages,
                voiceOutputManager = app.voiceOutputManager,
                showBackButton = false,
                onLoadRemoteLanguages = { mainVm.loadLanguagesMetadata() },
                onSelectLanguage = { mainVm.selectLanguage(it) },
                onContinue = {
                    navController.navigate(Screen.Permissions.route) {
                        popUpTo(Screen.LanguageSetup.route) { inclusive = true }
                    }
                },
                onBack = {}
            )
        }

        composable(Screen.LanguageSettings.route) {
            LanguageSelectionScreen(
                selectedLanguageCode = prefs.preferredLanguage,
                remoteLanguages = remoteLanguages,
                voiceOutputManager = app.voiceOutputManager,
                showBackButton = true,
                onLoadRemoteLanguages = { mainVm.loadLanguagesMetadata() },
                onSelectLanguage = { mainVm.selectLanguage(it) },
                onContinue = { navController.popBackStack() },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.Permissions.route) {
            PermissionScreen(
                languageCode = prefs.preferredLanguage,
                onDone = { mic, cam, loc ->
                    mainVm.savePermissionsReview(mic, cam, loc)
                    navController.navigate(Screen.Home.route) {
                        popUpTo(Screen.Permissions.route) { inclusive = true }
                    }
                }
            )
        }

        composable(Screen.Home.route) {
            val weatherState by weatherVm.uiState.collectAsState()
            val mandiState by mandiVm.uiState.collectAsState()
            HomeDashboardScreen(
                languageCode = prefs.preferredLanguage,
                farmerName = prefs.fullName,
                district = prefs.district,
                hasSavedLocation = prefs.hasSavedLocation,
                primaryCrop = prefs.primaryCrop,
                isOnline = isOnline,
                pendingSyncCount = pendingSyncCount,
                alerts = alerts,
                weatherState = weatherState,
                mandiState = mandiState,
                onRefreshWeather = {
                    val lat = prefs.latitude
                    val lon = prefs.longitude
                    if (lat != null && lon != null) {
                        weatherVm.loadWeather(lat, lon, prefs.district.ifBlank { null })
                    } else {
                        weatherVm.detectDeviceLocationAndLoadWeather { name, newLat, newLon ->
                            mainVm.saveSelectedLocation(name, newLat, newLon)
                        }
                    }
                },
                onRefreshMandi = {
                    mandiVm.loadPrices(
                        commodity = prefs.primaryCrop.ifBlank { null },
                        state = prefs.state.ifBlank { null },
                        market = null
                    )
                },
                onSyncNow = { mainVm.syncPendingNow() },
                onMarkAlertRead = { mainVm.markAlertRead(it) },
                onOpenVoiceAssistant = { navController.navigate(Screen.VoiceAssistant.route) },
                onOpenCropDoctor = { navController.navigate(Screen.CropDoctor.route) },
                onOpenWeather = { navController.navigate(Screen.Weather.route) },
                onOpenMandi = { navController.navigate(Screen.Mandi.route) },
                onOpenIrrigation = { navController.navigate(Screen.Irrigation.route) },
                onOpenKnowledge = { navController.navigate(Screen.Knowledge.route) },
                onOpenSchemes = { navController.navigate(Screen.Schemes.route) },
                onOpenLanguages = { navController.navigate(Screen.LanguageSettings.route) },
                onOpenDiagnostics = { navController.navigate(Screen.Diagnostics.route) },
                onOpenProfile = { navController.navigate(Screen.Profile.route) }
            )
        }

        composable(Screen.VoiceAssistant.route) {
            val messages by voiceVm.messages.collectAsState()
            val uiState by voiceVm.uiState.collectAsState()
            val voiceInput = remember { app.createVoiceInputManager() }
            VoiceAssistantScreen(
                languageCode = prefs.preferredLanguage,
                autoSpeak = prefs.autoSpeakResponses,
                voiceSpeed = prefs.voiceSpeed,
                messages = messages,
                uiState = uiState,
                voiceInputManager = voiceInput,
                voiceOutputManager = app.voiceOutputManager,
                onSelectLanguage = { mainVm.selectLanguage(it) },
                onSyncHistory = { voiceVm.syncHistoryFromServer() },
                onSendQuestion = { q, mode -> voiceVm.sendQuestion(q, prefs.preferredLanguage, mode) },
                onTranscribeAudioClip = { file, lang -> voiceVm.transcribeAudioFallback(file, lang) },
                onClearHistory = { voiceVm.clearHistory() },
                onConsumeSpokenEvent = { voiceVm.consumeSpokenEvent() },
                onDismissError = { voiceVm.dismissError() },
                onOpenServerSettings = { navController.navigate(Screen.Profile.route) },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.CropDoctor.route) {
            val uiState by cropDoctorVm.uiState.collectAsState()
            val voiceInput = remember { app.createVoiceInputManager() }
            CropDoctorScreen(
                languageCode = prefs.preferredLanguage,
                defaultCrop = prefs.primaryCrop,
                autoSpeak = prefs.autoSpeakResponses,
                voiceSpeed = prefs.voiceSpeed,
                uiState = uiState,
                voiceInputManager = voiceInput,
                voiceOutputManager = app.voiceOutputManager,
                onLoadHistory = { cropDoctorVm.loadHistory() },
                onAnalyze = { file, crop, age, sym, area, offlineOnly ->
                    cropDoctorVm.analyzeCropPhoto(file, crop, age, sym, area, prefs.preferredLanguage, offlineOnly)
                },
                onAskConsultation = { q -> cropDoctorVm.askConsultationQuestion(q, prefs.preferredLanguage) },
                onConsumeConsultSpeech = { cropDoctorVm.consumeConsultationSpeech() },
                onDeleteRecord = { id -> cropDoctorVm.deleteRecord(id) },
                onClearResult = { cropDoctorVm.clearResult() },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.Weather.route) {
            val uiState by weatherVm.uiState.collectAsState()
            WeatherDashboardScreen(
                languageCode = prefs.preferredLanguage,
                savedLocationName = prefs.district,
                savedLat = prefs.latitude,
                savedLon = prefs.longitude,
                uiState = uiState,
                onUseDeviceLocation = {
                    weatherVm.detectDeviceLocationAndLoadWeather { name, lat, lon ->
                        mainVm.saveSelectedLocation(name, lat, lon)
                    }
                },
                onSearchLocations = { query -> weatherVm.searchLocations(query) },
                onSelectSearchedLocation = { item ->
                    weatherVm.selectSearchedLocation(item) { name, lat, lon ->
                        mainVm.saveSelectedLocation(name, lat, lon)
                    }
                },
                onLoadWeather = { lat, lon, name -> weatherVm.loadWeather(lat, lon, name) },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.Mandi.route) {
            val uiState by mandiVm.uiState.collectAsState()
            val voiceInput = remember { app.createVoiceInputManager() }
            MandiPricesScreen(
                languageCode = prefs.preferredLanguage,
                voiceSpeed = prefs.voiceSpeed,
                uiState = uiState,
                voiceInputManager = voiceInput,
                voiceOutputManager = app.voiceOutputManager,
                onSearch = { c, s, m -> mandiVm.loadPrices(c, s, m) },
                onCompare = { c, s -> mandiVm.compareMarkets(c, s) },
                onRefreshLive = { c, s, m -> mandiVm.loadPrices(c, s, m, refresh = true) },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.Irrigation.route) {
            val uiState by irrigationVm.uiState.collectAsState()
            val voiceInput = remember { app.createVoiceInputManager() }
            IrrigationAdvisorScreen(
                languageCode = prefs.preferredLanguage,
                voiceSpeed = prefs.voiceSpeed,
                defaultCrop = prefs.primaryCrop,
                defaultLocation = prefs.district,
                defaultSoil = prefs.soilType,
                defaultMethod = prefs.irrigationMethod,
                uiState = uiState,
                voiceInputManager = voiceInput,
                voiceOutputManager = app.voiceOutputManager,
                onRequestAdvice = { crop, soil, method, stage, loc ->
                    irrigationVm.requestAdvice(
                        crop = crop,
                        soilType = soil,
                        method = method,
                        stage = stage,
                        locationName = loc,
                        lat = prefs.latitude,
                        lon = prefs.longitude,
                        languageCode = prefs.preferredLanguage
                    )
                },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.Knowledge.route) {
            val uiState by knowledgeVm.uiState.collectAsState()
            val voiceInput = remember { app.createVoiceInputManager() }
            FarmingKnowledgeScreen(
                languageCode = prefs.preferredLanguage,
                voiceSpeed = prefs.voiceSpeed,
                uiState = uiState,
                voiceInputManager = voiceInput,
                voiceOutputManager = app.voiceOutputManager,
                onLoad = { cat, q, lang -> knowledgeVm.loadArticles(cat, q, lang) },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.Schemes.route) {
            val uiState by schemesVm.uiState.collectAsState()
            GovernmentSchemesScreen(
                languageCode = prefs.preferredLanguage,
                voiceSpeed = prefs.voiceSpeed,
                uiState = uiState,
                voiceOutputManager = app.voiceOutputManager,
                onLoad = { cat, q -> schemesVm.loadSchemes(cat, q) },
                onAskAboutScheme = { schemeName ->
                    voiceVm.sendQuestion(
                        "Tell me about $schemeName eligibility and how to apply.",
                        prefs.preferredLanguage,
                        "text"
                    )
                    navController.navigate(Screen.VoiceAssistant.route)
                },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.Profile.route) {
            ProfileSettingsScreen(
                prefs = prefs,
                crops = crops,
                isOnline = isOnline,
                pendingSyncCount = pendingSyncCount,
                statusMessage = mainStatus,
                onOpenLanguageSelector = { navController.navigate(Screen.LanguageSettings.route) },
                onOpenEmailVerification = { navController.navigate(Screen.EmailVerification.route) },
                onOpenEmailOtpLogin = { navController.navigate(Screen.EmailOtpLogin.route) },
                onOpenPasswordReset = { navController.navigate(Screen.PasswordReset.route) },
                onOpenNotificationPreferences = { navController.navigate(Screen.NotificationPreferences.route) },
                onOpenDiagnostics = { navController.navigate(Screen.Diagnostics.route) },
                onSaveProfile = { name, dist, state, crop, soil, irr ->
                    mainVm.updateFarmProfile(name, dist, state, crop, soil, irr)
                },
                onSaveVoiceSettings = { autoSpeak, speed -> mainVm.updateVoiceSettings(autoSpeak, speed) },
                onSelectThemeMode = { mode -> mainVm.updateThemeMode(mode) },
                onToggleNotifications = { mainVm.updateNotificationsEnabled(it) },
                onSaveBackendUrl = { url -> mainVm.updateBackendUrl(url) },
                onRegisterOrLogin = { phone, pin, name ->
                    mainVm.registerOrLoginFarmer(phone, pin, name, prefs.preferredLanguage)
                },
                onLogout = { mainVm.logoutFarmer() },
                onDeleteAccount = {
                    mainVm.deleteFarmerAccount {
                        navController.navigate(Screen.Onboarding.route) {
                            popUpTo(0) { inclusive = true }
                        }
                    }
                },
                onClearHistory = { voiceVm.clearHistory() },
                onSyncNow = { mainVm.syncPendingNow() },
                onDismissStatus = { mainVm.clearStatusMessage() },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.EmailVerification.route) {
            val emailState by emailVm.uiState.collectAsState()
            EmailVerificationScreen(
                initialEmail = prefs.email,
                uiState = emailState,
                onLoadStatus = { emailVm.loadEmailStatus() },
                onRequestOtp = { emailVm.requestVerificationOtp(it) },
                onResendOtp = { emailVm.resendVerificationOtp(it) },
                onVerifyOtp = { email, otp -> emailVm.verifyEmailOtp(email, otp) },
                onClearMessages = { emailVm.clearMessages() },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.EmailOtpLogin.route) {
            val emailState by emailVm.uiState.collectAsState()
            EmailOtpLoginScreen(
                initialEmail = prefs.email,
                uiState = emailState,
                onRequestLoginOtp = { emailVm.requestLoginOtp(it) },
                onVerifyLoginOtp = { email, otp -> emailVm.verifyLoginOtp(email, otp) },
                onLoginSuccess = {
                    mainVm.runStartupInitialization()
                    navController.popBackStack()
                },
                onResetFlags = { emailVm.resetFlowFlags() },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.PasswordReset.route) {
            val emailState by emailVm.uiState.collectAsState()
            PasswordResetScreen(
                initialEmail = prefs.email,
                uiState = emailState,
                onRequestReset = { emailVm.requestPasswordReset(it) },
                onConfirmReset = { email, token, pin -> emailVm.confirmPasswordReset(email, token, pin) },
                onResetFlags = { emailVm.resetFlowFlags() },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.NotificationPreferences.route) {
            val emailState by emailVm.uiState.collectAsState()
            NotificationPreferencesScreen(
                uiState = emailState,
                onLoadPreferences = { emailVm.loadNotificationPreferences() },
                onSavePreferences = { adv, ann, feat, acc ->
                    emailVm.updateNotificationPreferences(adv, ann, feat, acc)
                },
                onClearMessages = { emailVm.clearMessages() },
                onBack = { navController.popBackStack() }
            )
        }

        composable(Screen.Diagnostics.route) {
            val diagState by diagnosticsVm.uiState.collectAsState()
            DiagnosticsScreen(
                uiState = diagState,
                onRefresh = { diagnosticsVm.refreshDiagnostics() },
                onBack = { navController.popBackStack() }
            )
        }
    }
}
