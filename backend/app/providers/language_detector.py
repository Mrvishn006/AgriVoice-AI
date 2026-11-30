from __future__ import annotations

import re
from dataclasses import dataclass

TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
LATIN_RE = re.compile(r"[A-Za-z]")

TENGLISH_WORDS = {
    "ela", "entha", "enti", "enduku", "ekkada", "panta", "neeru", "vari", "patti",
    "mirapa", "cheppandi", "cheyali", "dhara", "eruvulu", "eruvu", "tegulu", "aaku",
    "aakulu", "pasupu", "puvvu", "polam", "unnaru", "baagunnara", "em", "veste",
    "vastundi", "eroju", "naku", "naaku", "vachindi", "vachayi", "kanipistunnayi",
    "kanipistundi", "pampandi", "chudandi", "undi", "ledu", "kuda", "eeroju",
}

HINGLISH_WORDS = {
    "kaise", "kitna", "kya", "kyun", "kahan", "fasal", "paani", "khad", "dhan",
    "kapas", "bhav", "mandi", "kheti", "bataiye", "karna", "namaste",
}


@dataclass
class LanguageDetectionResult:
    language_code: str  # te | hi | en
    bcp47_locale: str  # te-IN | hi-IN | en-IN
    code_switched: bool
    reason: str


def detect_input_language(text: str, preferred_language: str = "auto") -> LanguageDetectionResult:
    """
    Detect Telugu, Hindi, English, and Telugu-English / Hindi-English code-switching.
    If user explicitly chose a concrete manual language (te / hi / en) AND the input doesn't
    explicitly contain another native script, honor preferred_language; if 'auto', detect dynamically.
    """
    clean = (text or "").strip()
    te_count = len(TELUGU_RE.findall(clean))
    hi_count = len(DEVANAGARI_RE.findall(clean))
    latin_count = len(LATIN_RE.findall(clean))
    tokens = set(re.findall(r"[a-z]+", clean.lower()))
    tenglish_hits = len(tokens & TENGLISH_WORDS)
    hinglish_hits = len(tokens & HINGLISH_WORDS)

    has_te = te_count >= 2 or tenglish_hits >= 1
    has_hi = hi_count >= 2 or hinglish_hits >= 1
    has_en = latin_count >= 4

    code_switched = (te_count >= 2 and has_en) or (tenglish_hits >= 1 and len(tokens) > tenglish_hits + 1) or (hi_count >= 2 and has_en)

    if te_count >= 2:
        return LanguageDetectionResult("te", "te-IN", code_switched, "Telugu Unicode script detected")
    if hi_count >= 2:
        return LanguageDetectionResult("hi", "hi-IN", code_switched, "Devanagari Hindi script detected")

    pref = (preferred_language or "auto").lower().strip()
    if pref in ("te", "hi", "en"):
        if pref == "en" and tenglish_hits >= 2:
            return LanguageDetectionResult("te", "te-IN", True, "Tenglish regional farming words detected")
        bcp = "te-IN" if pref == "te" else "hi-IN" if pref == "hi" else "en-IN"
        return LanguageDetectionResult(pref, bcp, code_switched, f"Manual language preference ({pref})")

    # Auto mode on Latin script
    if tenglish_hits >= 1:
        return LanguageDetectionResult("te", "te-IN", True, "Romanized Telugu (Tenglish) detected")
    if hinglish_hits >= 1:
        return LanguageDetectionResult("hi", "hi-IN", True, "Romanized Hindi detected")
    return LanguageDetectionResult("en", "en-IN", False, "English script detected")
