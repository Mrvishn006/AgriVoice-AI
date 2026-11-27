package com.agrivoice.ai.localization

data class SupportedLanguage(
    val code: String,
    val bcp47Locale: String,
    val englishName: String,
    val nativeName: String,
    val isPriorityTested: Boolean,
    val isUiLocalized: Boolean,
    val supportNote: String
)

object LanguageRegistry {
    val allLanguages: List<SupportedLanguage> = listOf(
        SupportedLanguage("te", "te-IN", "Telugu", "తెలుగు", true, true, "Tested priority language (Voice, TTS & full Telugu UI)"),
        SupportedLanguage("hi", "hi-IN", "Hindi", "हिन्दी", true, true, "Tested priority language (Voice, TTS & full Hindi UI)"),
        SupportedLanguage("en", "en-IN", "English", "English", true, true, "Tested priority language (Voice, TTS & full English UI)"),
        SupportedLanguage("as", "as-IN", "Assamese", "অসমীয়া", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("bn", "bn-IN", "Bengali", "বাংলা", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("brx", "brx-IN", "Bodo", "बड़ो", false, false, "Configurable cloud speech provider; device TTS varies"),
        SupportedLanguage("doi", "doi-IN", "Dogri", "डोगरी", false, false, "Configurable cloud speech provider; device TTS varies"),
        SupportedLanguage("gu", "gu-IN", "Gujarati", "ગુજરાતી", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("kn", "kn-IN", "Kannada", "ಕನ್ನಡ", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("ks", "ks-IN", "Kashmiri", "कॉशुर / كٲشُر", false, false, "Configurable cloud speech provider; device TTS varies"),
        SupportedLanguage("kok", "kok-IN", "Konkani", "कोंकणी", false, false, "Configurable cloud speech provider; device TTS varies"),
        SupportedLanguage("mai", "mai-IN", "Maithili", "मैथिली", false, false, "Configurable cloud speech provider; device TTS varies"),
        SupportedLanguage("ml", "ml-IN", "Malayalam", "മലയാളം", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("mni", "mni-IN", "Manipuri (Meitei)", "ꯃꯩꯇꯩꯂꯣꯟ", false, false, "Configurable cloud speech provider; device TTS varies"),
        SupportedLanguage("mr", "mr-IN", "Marathi", "मराठी", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("ne", "ne-IN", "Nepali", "नेपाली", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("or", "or-IN", "Odia", "ଓଡ଼ିଆ", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("pa", "pa-IN", "Punjabi", "ਪੰਜਾਬੀ", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("sa", "sa-IN", "Sanskrit", "संस्कृतम्", false, false, "Configurable cloud speech provider; experimental"),
        SupportedLanguage("sat", "sat-IN", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", false, false, "Configurable cloud speech provider; device TTS varies"),
        SupportedLanguage("sd", "sd-IN", "Sindhi", "سنڌي / सिन्धी", false, false, "Configurable cloud speech provider; device TTS varies"),
        SupportedLanguage("ta", "ta-IN", "Tamil", "தமிழ்", false, false, "Configurable speech provider; not yet field-tested"),
        SupportedLanguage("ur", "ur-IN", "Urdu", "اردو", false, false, "Configurable speech provider; not yet field-tested")
    )

    fun findByCode(code: String): SupportedLanguage {
        val clean = code.trim().lowercase().substringBefore("-")
        return allLanguages.firstOrNull { it.code == clean } ?: allLanguages.first { it.code == "en" }
    }
}
