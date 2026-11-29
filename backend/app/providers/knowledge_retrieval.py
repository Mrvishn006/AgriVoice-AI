from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "best", "by", "can", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "me", "my", "of", "on", "or",
    "please", "should", "tell", "the", "this", "to", "what", "when", "where",
    "which", "why", "with", "you", "your",
}

SYNONYM_MAP: dict[str, list[str]] = {
    "వరి": ["paddy", "rice"],
    "పత్తి": ["cotton"],
    "మిరప": ["chilli", "pepper"],
    "గోధుమ": ["wheat"],
    "టమాటా": ["tomato"],
    "మొక్కజొన్న": ["maize", "corn"],
    "నత్రజని": ["nitrogen", "urea"],
    "యూరియా": ["urea", "nitrogen", "fertilizer"],
    "ఎరువు": ["fertilizer", "urea", "npk", "soil"],
    "పురుగు": ["pest", "ipm", "worm", "thrips"],
    "తెగులు": ["disease", "blight", "spot", "rust", "mildew"],
    "మచ్చ": ["spot", "blight"],
    "పసుపు": ["yellow", "chlorosis", "blight"],
    "నీరు": ["water", "irrigation", "drainage"],
    "విత్తన": ["seed", "germination"],
    "పథకం": ["scheme", "subsidy", "pm-kisan", "pmfby", "kcc"],
    "धान": ["paddy", "rice"],
    "कपास": ["cotton"],
    "मिर्च": ["chilli"],
    "गेहूँ": ["wheat"],
    "गेहूं": ["wheat"],
    "टमाटर": ["tomato"],
    "मक्का": ["maize"],
    "खाद": ["fertilizer", "urea", "npk"],
    "यूरिया": ["urea", "nitrogen"],
    "कीट": ["pest", "ipm"],
    "रोग": ["disease", "blight", "spot"],
    "बीज": ["seed"],
    "योजना": ["scheme", "pm-kisan", "pmfby", "kcc"],
    "rice": ["paddy"],
    "paddy": ["rice"],
    "corn": ["maize"],
    "urea": ["nitrogen", "fertilizer"],
    "npk": ["fertilizer", "phosphorus", "potash"],
    "blast": ["rice", "paddy", "fungal"],
    "blight": ["leaf", "spot", "fungal"],
    "insurance": ["pmfby", "scheme"],
    "loan": ["kcc", "credit", "scheme"],
    "subsidy": ["pmksy", "pm-kisan", "scheme"],
}


def _tokenize(text: str) -> list[str]:
    raw_tokens = re.findall(r"[\w\u0900-\u097F\u0C00-\u0C7F-]+", text.lower())
    out: list[str] = []
    for tok in raw_tokens:
        if len(tok) < 2 or tok in STOPWORDS:
            continue
        out.append(tok)
        for syn in SYNONYM_MAP.get(tok, ()):
            out.append(syn)
    return out


@dataclass
class RetrievalHit:
    title: str
    answer_snippet: str
    source_attribution: str
    intent: str
    score: int
    follow_ups: list[str]


def retrieve_verified_knowledge(question: str, language_code: str = "en") -> Optional[RetrievalHit]:
    """
    Score-based retrieval over verified ICAR/KVK knowledge articles, Disease Knowledge Registry,
    Government Schemes, and Crop Profiles. Returns None when nothing matches confidently.
    """
    from app.db.seed import SEED_CROPS
    from app.services.knowledge_service import KNOWLEDGE_ARTICLES
    from app.services.scheme_service import VERIFIED_SCHEMES
    from ml.inference.disease_engine import get_disease_registry

    q_tokens = _tokenize(question)
    if not q_tokens:
        return None
    q_set = set(q_tokens)
    lang = language_code if language_code in ("en", "te", "hi") else "en"

    candidates: list[RetrievalHit] = []

    # 1. Verified ICAR / KVK Knowledge Articles
    for art in KNOWLEDGE_ARTICLES:
        title = art["title"].get(lang, art["title"]["en"])
        summary = art["summary"].get(lang, art["summary"]["en"])
        steps = art["key_steps"].get(lang, art["key_steps"]["en"])
        search_corpus = " ".join(
            [
                art["category"],
                art["title"]["en"],
                art["summary"]["en"],
                " ".join(art["key_steps"]["en"]),
                " ".join(art["crops_applicable"]),
            ]
        )
        doc_tokens = set(_tokenize(search_corpus))
        overlap = len(q_set & doc_tokens)
        if overlap >= 2 or (overlap == 1 and any(tok in ("seed", "urea", "npk", "fertilizer", "ipm", "harvest", "storage", "ploughing") for tok in (q_set & doc_tokens))):
            intent = "fertilizer" if "fertiliz" in art["category"] else "crop_health" if "pest" in art["category"] else "cultivation"
            snippet = f"{title}: {summary} Key steps: {'; '.join(steps[:2])}"
            candidates.append(
                RetrievalHit(
                    title=title,
                    answer_snippet=snippet,
                    source_attribution=art.get("source", "ICAR / KVK Extension Guidelines"),
                    intent=intent,
                    score=overlap + 2,
                    follow_ups=[f"More details on {art['category_label'].get(lang, art['category_label']['en'])}", "Check local Soil Health Card or KVK recommendations"],
                )
            )

    # 2. ICAR / CABI / IRRI Crop Disease Registry (35+ diseases)
    try:
        diseases = get_disease_registry().list_all()
    except Exception:
        diseases = []
    for d in diseases:
        corpus = f"{d.get('crop', '')} {d.get('disease_name', '')} {d.get('common_symptoms', '')} {d.get('visual_symptoms', '')} {d.get('causes', '')}"
        doc_tokens = set(_tokenize(corpus))
        overlap = len(q_set & doc_tokens)
        # Boost if crop name explicitly appears
        crop_l = str(d.get("crop", "")).lower()
        dis_l = str(d.get("disease_name", "")).lower()
        if crop_l and any(crop_l in tok or tok in crop_l for tok in q_set):
            overlap += 2
        if overlap >= 3:
            refs = ", ".join(d.get("references", [])[:2]) or d.get("dataset_source", "ICAR Reference")
            snippet = (
                f"{d['crop']} — {d['disease_name']} ({d.get('scientific_name') or 'ICAR ref'}): "
                f"Symptoms: {d.get('common_symptoms', '')} Safe guidance: {d.get('safe_management_guidance', '')}"
            )
            candidates.append(
                RetrievalHit(
                    title=f"{d['crop']} — {d['disease_name']}",
                    answer_snippet=snippet,
                    source_attribution=refs,
                    intent="crop_health",
                    score=overlap + 3,
                    follow_ups=[f"Upload a {d['crop']} leaf photo in Crop Doctor", "What are favorable conditions for this disease?"],
                )
            )

    # 3. Government Schemes
    for s in VERIFIED_SCHEMES:
        corpus = f"{s['short_name']} {s['name']} {s['category']} {s['summary']} {' '.join(s['eligibility'])}"
        doc_tokens = set(_tokenize(corpus))
        overlap = len(q_set & doc_tokens)
        if overlap >= 2 or any(k in q_set for k in (s["short_name"].lower(), s["id"].lower().replace("_", "-"))):
            snippet = f"{s['name']}: {s['summary']} Benefits: {'; '.join(s['benefits'][:2])}. Official portal: {s['official_url']}"
            candidates.append(
                RetrievalHit(
                    title=s["name"],
                    answer_snippet=snippet,
                    source_attribution=f"{s['ministry_or_state']} ({s['official_url']}, verified {s['last_verified']})",
                    intent="govt_scheme",
                    score=overlap + 2,
                    follow_ups=["Open Government Schemes page for required documents", f"Check eligibility for {s['short_name']}"],
                )
            )

    # 4. Seeded Crop Profiles
    for c in SEED_CROPS:
        corpus = f"{c['crop_key']} {c['name_en']} {c['season']} {c['ideal_soil']} {' '.join(c['common_diseases'])} {c['cultivation_summary']}"
        doc_tokens = set(_tokenize(corpus))
        overlap = len(q_set & doc_tokens)
        if overlap >= 2:
            snippet = (
                f"{c['name_en']} ({c['season']}): Water requirement {c['water_requirement_mm']}; "
                f"Ideal soil: {c['ideal_soil']}. {c['cultivation_summary']}"
            )
            candidates.append(
                RetrievalHit(
                    title=c["name_en"],
                    answer_snippet=snippet,
                    source_attribution="ICAR / State Agricultural University Crop Compendium",
                    intent="cultivation",
                    score=overlap + 1,
                    follow_ups=[f"Check irrigation schedule for {c['name_en']}", f"Common pests/diseases of {c['name_en']}"],
                )
            )

    if not candidates:
        return None
    candidates.sort(key=lambda item: item.score, reverse=True)
    return candidates[0]
