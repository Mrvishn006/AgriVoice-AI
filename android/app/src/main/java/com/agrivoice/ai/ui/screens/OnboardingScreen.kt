package com.agrivoice.ai.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.WaterDrop
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.ui.theme.AgriGreenPrimary
import com.agrivoice.ai.ui.theme.AgriGreenSoft
import com.agrivoice.ai.voice.VoiceOutputManager

private data class OnboardingSlide(
    val title: String,
    val description: String,
    val icon: ImageVector
)

private fun slidesForLanguage(langCode: String): List<OnboardingSlide> = when (langCode) {
    "te" -> listOf(
        OnboardingSlide(
            title = "మీ భాషలో సహజంగా మాట్లాడండి",
            description = "టైప్ చేయాల్సిన అవసరం లేదు. పెద్ద మైక్ బటన్ నొక్కి తెలుగు, హిందీ లేదా ఇంగ్లీష్‌లో మీ పొలం ప్రశ్నలు అడగండి.",
            icon = Icons.Default.Mic
        ),
        OnboardingSlide(
            title = "క్రాప్ డాక్టర్‌తో పంట ఫోటో తనిఖీ",
            description = "పసుపు ఆకులు లేదా మచ్చల ఫోటో తీయండి. అగ్రివాయిస్ సహాయక ప్రశ్నలు అడిగి సురక్షిత సూచనలు ఇస్తుంది.",
            icon = Icons.Default.CameraAlt
        ),
        OnboardingSlide(
            title = "వాతావరణం, మండి & ప్రభుత్వ పథకాలు",
            description = "స్థానిక వర్షం, నీటిపారుదల సలహా, మండి ధరలు మరియు రైతు పథకాలను ఒకే చోట చూడండి.",
            icon = Icons.Default.WaterDrop
        )
    )
    "hi" -> listOf(
        OnboardingSlide(
            title = "अपनी भाषा में आसानी से बोलें",
            description = "लंबा लिखने की जरूरत नहीं। बड़ा माइक बटन दबाएं और हिंदी, तेलुगु या अंग्रेजी में खेती से जुड़े सवाल पूछें।",
            icon = Icons.Default.Mic
        ),
        OnboardingSlide(
            title = "क्रॉप डॉक्टर से फसल फोटो जांच",
            description = "पीली पत्तियों या दाग की फोटो अपलोड करें। एग्रीवॉइस सही सवाल पूछकर सुरक्षित मार्गदर्शन देता है।",
            icon = Icons.Default.CameraAlt
        ),
        OnboardingSlide(
            title = "मौसम, मंडी भाव और योजनाएं एक साथ",
            description = "लाइव स्थानीय मौसम, सिंचाई सलाह, मंडी दरें और सरकारी योजनाएं सरल रूप में पाएं।",
            icon = Icons.Default.WaterDrop
        )
    )
    else -> listOf(
        OnboardingSlide(
            title = "Speak Naturally in Your Language",
            description = "No need to type long messages. Tap the big green mic and ask farming questions in Telugu, Hindi, or English.",
            icon = Icons.Default.Mic
        ),
        OnboardingSlide(
            title = "Photo Check with Crop Doctor",
            description = "Take a photo of yellow leaves or spots. AgriVoice asks helpful follow-up questions and advises safe next steps.",
            icon = Icons.Default.CameraAlt
        ),
        OnboardingSlide(
            title = "Weather, Mandi & Schemes Together",
            description = "Check live local rainfall, smart irrigation guidance, mandi price references, and government schemes in one simple app.",
            icon = Icons.Default.WaterDrop
        )
    )
}

@Composable
fun OnboardingScreen(
    selectedLanguageCode: String,
    voiceOutputManager: VoiceOutputManager,
    onSelectLanguage: (String) -> Unit,
    onFinished: () -> Unit
) {
    val slides = remember(selectedLanguageCode) { slidesForLanguage(selectedLanguageCode) }
    var page by remember { mutableIntStateOf(0) }
    val current = slides[page]
    val langSpec = LanguageRegistry.findByCode(selectedLanguageCode)

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(24.dp),
            verticalArrangement = Arrangement.SpaceBetween,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("te" to "తెలుగు", "hi" to "हिन्दी", "en" to "English").forEach { (code, label) ->
                        FilterChip(
                            selected = selectedLanguageCode == code,
                            onClick = { onSelectLanguage(code) },
                            label = { Text(label) }
                        )
                    }
                }
                OutlinedButton(onClick = {
                    voiceOutputManager.stop()
                    onFinished()
                }) {
                    Text(
                        when (selectedLanguageCode) {
                            "te" -> "దాటవేయి"
                            "hi" -> "छोड़ें"
                            else -> "Skip"
                        }
                    )
                }
            }

            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                modifier = Modifier.padding(horizontal = 8.dp)
            ) {
                Surface(
                    shape = RoundedCornerShape(28.dp),
                    color = MaterialTheme.colorScheme.primaryContainer,
                    modifier = Modifier.size(120.dp)
                ) {
                    Icon(
                        imageVector = current.icon,
                        contentDescription = current.title,
                        tint = MaterialTheme.colorScheme.onPrimaryContainer,
                        modifier = Modifier.padding(28.dp)
                    )
                }
                Spacer(modifier = Modifier.height(24.dp))
                Text(
                    text = current.title,
                    style = MaterialTheme.typography.headlineMedium,
                    textAlign = TextAlign.Center,
                    fontWeight = FontWeight.Bold
                )
                Spacer(modifier = Modifier.height(12.dp))
                Text(
                    text = current.description,
                    style = MaterialTheme.typography.bodyLarge,
                    textAlign = TextAlign.Center,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(14.dp))
                OutlinedButton(
                    onClick = {
                        voiceOutputManager.speak("${current.title}. ${current.description}", langSpec.bcp47Locale)
                    }
                ) {
                    Icon(Icons.AutoMirrored.Filled.VolumeUp, contentDescription = null)
                    Text("  Listen")
                }
                Spacer(modifier = Modifier.height(20.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    slides.indices.forEach { idx ->
                        Surface(
                            shape = RoundedCornerShape(50),
                            color = if (idx == page) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.primaryContainer,
                            modifier = Modifier.size(width = if (idx == page) 28.dp else 10.dp, height = 10.dp)
                        ) {}
                    }
                }
            }

            Button(
                onClick = {
                    voiceOutputManager.stop()
                    if (page < slides.lastIndex) page++ else onFinished()
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(54.dp),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(containerColor = AgriGreenPrimary)
            ) {
                val nextText = when {
                    page < slides.lastIndex && selectedLanguageCode == "te" -> "తర్వాత"
                    page < slides.lastIndex && selectedLanguageCode == "hi" -> "आगे"
                    page < slides.lastIndex -> "Next"
                    selectedLanguageCode == "te" -> "భాషను ఎంచుకోండి"
                    selectedLanguageCode == "hi" -> "भाषा चुनें"
                    else -> "Choose Language"
                }
                Text(text = nextText, style = MaterialTheme.typography.titleMedium)
            }
        }
    }
}
