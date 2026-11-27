package com.agrivoice.ai.ui.navigation

sealed class Screen(val route: String) {
    data object Splash : Screen("splash")
    data object Onboarding : Screen("onboarding")
    data object LanguageSetup : Screen("language_setup")
    data object LanguageSettings : Screen("language_settings")
    data object Permissions : Screen("permissions")
    data object Home : Screen("home")
    data object VoiceAssistant : Screen("voice_assistant")
    data object CropDoctor : Screen("crop_doctor")
    data object Weather : Screen("weather")
    data object Mandi : Screen("mandi")
    data object Irrigation : Screen("irrigation")
    data object Knowledge : Screen("knowledge")
    data object Schemes : Screen("schemes")
    data object Profile : Screen("profile")
    data object EmailVerification : Screen("email_verification")
    data object EmailOtpLogin : Screen("email_otp_login")
    data object PasswordReset : Screen("password_reset")
    data object NotificationPreferences : Screen("notification_preferences")
    data object Diagnostics : Screen("diagnostics")
}
