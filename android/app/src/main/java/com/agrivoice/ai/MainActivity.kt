package com.agrivoice.ai

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.agrivoice.ai.ui.navigation.AgriNavGraph
import com.agrivoice.ai.ui.theme.AgriVoiceTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val app = application as AgriVoiceApplication
        setContent {
            AgriVoiceTheme {
                AgriNavGraph(app = app)
            }
        }
    }
}
