package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Eco
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.ui.theme.AgriGreenLight
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import kotlinx.coroutines.delay

@Composable
fun SplashScreen(
    prefsLoaded: Boolean,
    onboardingCompleted: Boolean,
    permissionsReviewed: Boolean,
    onStartupInit: () -> Unit,
    onNavigateNext: (route: String) -> Unit
) {
    val latestLoaded by rememberUpdatedState(prefsLoaded)
    val latestOnboarding by rememberUpdatedState(onboardingCompleted)
    val latestPermissions by rememberUpdatedState(permissionsReviewed)
    var delayDone by remember { mutableStateOf(false) }
    var navigated by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        onStartupInit()
        delay(900)
        delayDone = true
    }

    LaunchedEffect(delayDone, prefsLoaded) {
        if (delayDone && latestLoaded && !navigated) {
            navigated = true
            val next = when {
                !latestOnboarding -> "onboarding"
                !latestPermissions -> "permissions"
                else -> "home"
            }
            onNavigateNext(next)
        }
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(
                Brush.verticalGradient(
                    colors = listOf(AgriGreenPrimary, AgriGreenLight)
                )
            )
            .padding(24.dp),
        contentAlignment = Alignment.Center
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Surface(
                shape = CircleShape,
                color = Color.White,
                modifier = Modifier.size(104.dp)
            ) {
                Icon(
                    imageVector = Icons.Default.Eco,
                    contentDescription = "AgriVoice AI",
                    tint = AgriGreenPrimary,
                    modifier = Modifier.padding(24.dp)
                )
            }
            Spacer(modifier = Modifier.height(20.dp))
            Text(
                text = "AgriVoice AI",
                style = MaterialTheme.typography.headlineLarge,
                color = Color.White,
                fontWeight = FontWeight.Bold
            )
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = "India's Intelligent Farming Companion",
                style = MaterialTheme.typography.titleMedium,
                color = Color.White.copy(alpha = 0.92f),
                textAlign = TextAlign.Center
            )
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = "Your Language. Your Farm. Your Intelligent Farming Partner.",
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White.copy(alpha = 0.85f),
                textAlign = TextAlign.Center
            )
            Spacer(modifier = Modifier.height(32.dp))
            CircularProgressIndicator(color = Color.White, strokeWidth = 3.dp)
        }
    }
}
