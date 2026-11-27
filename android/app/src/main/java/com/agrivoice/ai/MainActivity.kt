package com.agrivoice.ai

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import com.agrivoice.ai.data.local.UserPrefsSnapshot
import com.agrivoice.ai.ui.navigation.AgriNavGraph
import com.agrivoice.ai.ui.theme.AgriVoiceTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val app = application as AgriVoiceApplication
        setContent {
            val prefs by app.prefsStore.prefsFlow.collectAsState(initial = UserPrefsSnapshot())
            val useDark = when (prefs.themeMode) {
                "light" -> false
                "dark" -> true
                else -> isSystemInDarkTheme()
            }
            AgriVoiceTheme(darkTheme = useDark) {
                AgriNavGraph(app = app)
            }
        }
    }
}
