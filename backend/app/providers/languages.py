from dataclasses import dataclass


@dataclass(frozen=True)
class LanguageSpec:
    code: str
    bcp47_locale: str
    name_en: str
    native_name: str
    is_scheduled_indian: bool
    priority_tested: bool
    ui_localized: bool
    speech_support_note: str


# All 22 Scheduled Languages of the Eighth Schedule of the Indian Constitution + English.
# Only Telugu (te), Hindi (hi), and English (en) are marked priority_tested=True.
SUPPORTED_LANGUAGES: dict[str, LanguageSpec] = {
    "te": LanguageSpec("te", "te-IN", "Telugu", "తెలుగు", True, True, True, "Tested priority language (Android STT/TTS + localized UI & AI responses)"),
    "hi": LanguageSpec("hi", "hi-IN", "Hindi", "हिन्दी", True, True, True, "Tested priority language (Android STT/TTS + localized UI & AI responses)"),
    "en": LanguageSpec("en", "en-IN", "English", "English", False, True, True, "Tested priority language (Android STT/TTS + localized UI & AI responses)"),
    "as": LanguageSpec("as", "as-IN", "Assamese", "অসমীয়া", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "bn": LanguageSpec("bn", "bn-IN", "Bengali", "বাংলা", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "brx": LanguageSpec("brx", "brx-IN", "Bodo", "बड़ो", True, False, False, "Configurable via cloud speech provider; device TTS support varies"),
    "doi": LanguageSpec("doi", "doi-IN", "Dogri", "डोगरी", True, False, False, "Configurable via cloud speech provider; device TTS support varies"),
    "gu": LanguageSpec("gu", "gu-IN", "Gujarati", "ગુજરાતી", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "kn": LanguageSpec("kn", "kn-IN", "Kannada", "ಕನ್ನಡ", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "ks": LanguageSpec("ks", "ks-IN", "Kashmiri", "कॉशुर / كٲشُر", True, False, False, "Configurable via cloud speech provider; device TTS support varies"),
    "kok": LanguageSpec("kok", "kok-IN", "Konkani", "कोंकणी", True, False, False, "Configurable via cloud speech provider; device TTS support varies"),
    "mai": LanguageSpec("mai", "mai-IN", "Maithili", "मैथिली", True, False, False, "Configurable via cloud speech provider; device TTS support varies"),
    "ml": LanguageSpec("ml", "ml-IN", "Malayalam", "മലയാളം", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "mni": LanguageSpec("mni", "mni-IN", "Manipuri (Meitei)", "ꯃꯩꯇꯩꯂꯣꯟ", True, False, False, "Configurable via cloud speech provider; device TTS support varies"),
    "mr": LanguageSpec("mr", "mr-IN", "Marathi", "मराठी", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "ne": LanguageSpec("ne", "ne-IN", "Nepali", "नेपाली", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "or": LanguageSpec("or", "or-IN", "Odia", "ଓଡ଼ିଆ", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "pa": LanguageSpec("pa", "pa-IN", "Punjabi", "ਪੰਜਾਬੀ", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "sa": LanguageSpec("sa", "sa-IN", "Sanskrit", "संस्कृतम्", True, False, False, "Configurable via cloud speech provider; experimental"),
    "sat": LanguageSpec("sat", "sat-IN", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", True, False, False, "Configurable via cloud speech provider; device TTS support varies"),
    "sd": LanguageSpec("sd", "sd-IN", "Sindhi", "سنڌي / सिन्धी", True, False, False, "Configurable via cloud speech provider; device TTS support varies"),
    "ta": LanguageSpec("ta", "ta-IN", "Tamil", "தமிழ்", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
    "ur": LanguageSpec("ur", "ur-IN", "Urdu", "اردو", True, False, False, "Configurable via device/cloud speech provider; not yet field-tested"),
}


def get_language_spec(code: str) -> LanguageSpec:
    normalized = (code or "en").strip().lower().split("-")[0]
    return SUPPORTED_LANGUAGES.get(normalized, SUPPORTED_LANGUAGES["en"])


def list_languages() -> list[LanguageSpec]:
    return list(SUPPORTED_LANGUAGES.values())
