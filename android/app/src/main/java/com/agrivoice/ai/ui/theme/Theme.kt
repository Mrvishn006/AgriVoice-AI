package com.agrivoice.ai.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val AgriLightColorScheme = lightColorScheme(
    primary = AgriGreenPrimary,
    onPrimary = Color.White,
    primaryContainer = AgriGreenSoft,
    onPrimaryContainer = AgriGreenPrimary,
    secondary = AgriGreenMedium,
    onSecondary = Color.White,
    secondaryContainer = AgriMintTint,
    onSecondaryContainer = TextPrimary,
    tertiary = HarvestAmber,
    onTertiary = Color.White,
    tertiaryContainer = HarvestAmberSoft,
    background = BackgroundWhite,
    onBackground = TextPrimary,
    surface = SurfaceWhite,
    onSurface = TextPrimary,
    surfaceVariant = Color(0xFFF0F4F0),
    onSurfaceVariant = TextSecondary,
    outline = OutlineSoft,
    error = ErrorRed,
    errorContainer = ErrorRedSoft
)

private val AgriDarkColorScheme = darkColorScheme(
    primary = Color(0xFF81C784),
    onPrimary = Color(0xFF0A2E0D),
    primaryContainer = Color(0xFF1B4320),
    onPrimaryContainer = Color(0xFFC8E6C9),
    secondary = Color(0xFFA5D6A7),
    onSecondary = Color(0xFF0F2912),
    secondaryContainer = Color(0xFF213823),
    onSecondaryContainer = Color(0xFFDCEEDC),
    tertiary = Color(0xFFFFB74D),
    onTertiary = Color(0xFF3E1C00),
    tertiaryContainer = Color(0xFF4D2900),
    background = Color(0xFF101611),
    onBackground = Color(0xFFE6ECE6),
    surface = Color(0xFF182019),
    onSurface = Color(0xFFE6ECE6),
    surfaceVariant = Color(0xFF232E24),
    onSurfaceVariant = Color(0xFFB8C7B9),
    outline = Color(0xFF38473A),
    error = Color(0xFFEF9A9A),
    errorContainer = Color(0xFF5D1717)
)

@Composable
fun AgriVoiceTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val scheme = if (darkTheme) AgriDarkColorScheme else AgriLightColorScheme
    MaterialTheme(
        colorScheme = scheme,
        typography = AgriTypography,
        content = content
    )
}
