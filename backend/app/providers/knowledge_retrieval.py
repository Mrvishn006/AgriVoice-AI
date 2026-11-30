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
    "ml": ["machine", "learning", "ai"],
    "wifi": ["wi-fi", "mobile", "network", "internet"],
    "wi-fi": ["wifi", "mobile", "network", "internet"],
    "వై-ఫై": ["wifi", "mobile", "network"],
    "మొబైల్లో": ["mobile", "wifi"],
    "పనిచేయడం": ["troubleshooting", "wifi"],
    "python": ["programming", "coding", "software"],
    "code": ["programming", "python"],
    "hacking": ["cybersecurity", "security", "password"],
    "dairy": ["livestock", "cattle", "buffalo"],
    "fish": ["aquaculture", "pond", "water"],
    "organic": ["compost", "vermicompost", "natural"],
}

COMPANION_KNOWLEDGE_TOPICS = [
    {
        "id": "tech_machine_learning",
        "intent": "general",
        "keywords": ["machine", "learning", "ai", "model", "training", "algorithm", "ml"],
        "source": "AgriVoice Verified Educational Reference (CS & AI Fundamentals)",
        "en": (
            "Machine learning is a branch of artificial intelligence where computers learn patterns directly from real examples "
            "instead of relying only on hard-coded if-else rules. For instance, Crop Doctor learned from thousands of real leaf photographs "
            "to estimate leaf diseases automatically. It starts with clean training data, adjusts weights during training, and is evaluated on unseen test examples."
        ),
        "te": (
            "మెషిన్ లెర్నింగ్ అంటే కంప్యూటర్లు ప్రతి నియమాన్ని మనం రాయకుండానే, పాత ఉదాహరణల డేటా నుండి స్వయంగా నమూనాలను నేర్చుకునే టెక్నాలజీ. "
            "ఉదాహరణకు మన Crop Doctor వేలాది ఆకు ఫోటోలను చూసి తెగులును గుర్తించడం నేర్చుకుంది. మీరు దీనిలో ఏ భాగాన్ని మరింత లోతుగా తెలుసుకోవాలనుకుంటున్నారు?"
        ),
        "hi": (
            "मशीन लर्निंग आर्टिफिशियल इंटेलिजेंस की एक शाखा है जिसमें कंप्यूटर तय नियमों के बजाय असली उदाहरणों और डेटा से पैटर्न सीखते हैं — जैसे हमारी Crop Doctor हजारों पत्ती फोटो देखकर रोग पहचानती है।"
        ),
        "follow_ups_en": ["Want an example of supervised vs unsupervised learning?", "How does Crop Doctor's ONNX model work?"],
        "follow_ups_te": ["Supervised learning గురించి చిన్న ఉదాహరణ చెప్పమంటారా?"],
    },
    {
        "id": "tech_cybersecurity",
        "intent": "general",
        "keywords": ["cybersecurity", "cyber", "security", "phishing", "password", "otp", "scam", "malware", "hacking"],
        "source": "NCERT / CERT-In Digital Safety & Cybersecurity Basics",
        "en": (
            "Cybersecurity means protecting phones, computers, online accounts, and data from theft or misuse. "
            "Three habits prevent most problems: never share OTPs or bank PINs over calls or unknown links, use strong unique passwords with two-factor authentication, and keep apps updated only from official app stores."
        ),
        "te": (
            "సైబర్ సెక్యూరిటీ అంటే మన ఫోన్, బ్యాంక్ ఖాతా మరియు వ్యక్తిగత డేటాను ఆన్‌లైన్ మోసాల నుండి రక్షించుకోవడం. "
            "ముఖ్యంగా ఎప్పుడూ OTP లేదా PIN ఎవరితోనూ పంచుకోకూడదు, తెలియని లింక్‌లు క్లిక్ చేయకూడదు, మరియు బలమైన పాస్‌వర్డ్‌లతో 2-step verification వాడాలి."
        ),
        "hi": (
            "साइबर सुरक्षा का मतलब अपने फोन, बैंक खाते और डेटा को ऑनलाइन धोखाधड़ी से बचाना है। कभी किसी के साथ OTP या PIN साझा न करें, अनजान लिंक न खोलें, और 2-फैक्टर सुरक्षा चालू रखें।"
        ),
        "follow_ups_en": ["How to spot fake banking/scheme SMS links?", "What makes a strong easy-to-remember password?"],
        "follow_ups_te": ["నకిలీ SMS లింక్‌లను ఎలా గుర్తించాలో చెప్పమంటారా?"],
    },
    {
        "id": "tech_wifi_troubleshooting",
        "intent": "general",
        "keywords": ["wifi", "wi-fi", "mobile", "internet", "network", "disconnect", "వై-ఫై", "మొబైల్లో", "పనిచేయడం"],
        "source": "AgriVoice Everyday Tech Troubleshooting Guide",
        "en": (
            "If Wi-Fi isn't working on your phone, try these calm checks step by step: (1) Turn Airplane Mode ON for 10 seconds then OFF; "
            "(2) Tap your Wi-Fi network -> 'Forget' and reconnect with the password; (3) Restart the Wi-Fi router and verify whether mobile data works; (4) Check if Private DNS or VPN is blocking connection."
        ),
        "te": (
            "కంగారు పడకండి, చిన్నగా ఒకటొక్కటిగా చూద్దాం. మీ మొబైల్లో Wi-Fi పనిచేయకపోతే: "
            "(1) Airplane mode 10 సెకన్లు ఆన్ చేసి మళ్లీ ఆఫ్ చేయండి; (2) Wi-Fi పేరు దగ్గర 'Forget network' చేసి పాస్‌వర్డ్ మళ్లీ ఇవ్వండి; "
            "(3) మీ Wi-Fi రూటర్‌ను ఒకసారి రీస్టార్ట్ చేయండి; (4) VPN లేదా Private DNS ఆన్‌లో ఉంటే ఆపి పరీక్షించండి."
        ),
        "hi": (
            "घबराएं नहीं, एक-एक करके जांच करते हैं: (1) फोन में Airplane mode 10 सेकंड ऑन करके बंद करें; (2) Wi-Fi नेटवर्क को 'Forget' करके दोबारा पासवर्ड से जोड़ें; (3) राउटर रीस्टार्ट करें और VPN बंद करके देखें।"
        ),
        "follow_ups_en": ["Does it show 'Connected without internet' or won't connect at all?"],
        "follow_ups_te": ["'Connected, no internet' అని వస్తుందా లేక అసలు కనెక్ట్ అవ్వడం లేదా?"],
    },
    {
        "id": "tech_programming_python",
        "intent": "general",
        "keywords": ["programming", "coding", "python", "javascript", "variable", "function", "loop", "software", "code"],
        "source": "AgriVoice Educational Reference (Programming Basics)",
        "en": (
            "Programming is giving clear, step-by-step instructions to a computer. Core building blocks in languages like Python or JavaScript are: "
            "variables (storing values), conditions (`if`/`else` decisions), loops (repeating tasks cleanly), and functions (reusable blocks of logic). Start with small daily scripts like automating calculations."
        ),
        "te": (
            "ప్రోగ్రామింగ్ అంటే కంప్యూటర్‌కు స్పష్టమైన దశల వారీ ఆదేశాలు ఇవ్వడం. Python లేదా JavaScript వంటి భాషలలో variables, if-else నిర్ణయాలు, loops మరియు functions ముఖ్యమైన భాగాలు."
        ),
        "hi": (
            "प्रोग्रामिंग का मतलब कंप्यूटर को साफ, क्रमवार निर्देश देना है। Python या JavaScript में variables, if-else शर्तें, loops और functions इसकी नींव हैं।"
        ),
        "follow_ups_en": ["Would you like a simple Python example?", "Are you learning for college, career, or a project?"],
        "follow_ups_te": ["Python లో ఒక చిన్న ఉదాహరణ చూడమంటారా?"],
    },
    {
        "id": "agri_organic_compost",
        "intent": "cultivation",
        "keywords": ["organic", "natural", "compost", "vermicompost", "jeevamrutham", "biofertilizer", "సేంద్రియ", "जैविक"],
        "source": "ICAR National Centre for Organic Farming (NCOF) Guidelines",
        "en": (
            "Organic farming strengthens soil microbes and reduces chemical input costs. Key practices include well-decomposed vermicompost/FYM, "
            "green manuring (dhaincha/sunhemp before flowering), crop rotation with pulses, and botanical/trap-based IPM."
        ),
        "te": (
            "సేంద్రియ వ్యవసాయం వల్ల నేల సారం మరియు మిత్ర సూక్ష్మజీవులు పెరుగుతాయి. బాగా మాగిన వర్మీకంపోస్ట్, పచ్చిరొట్ట ఎరువులు (జీలుగ/జనుము), పంట మార్పిడి మరియు IPM పద్ధతులు ఎంతో మేలు చేస్తాయి."
        ),
        "hi": (
            "जैविक खेती से मिट्टी के लाभकारी सूक्ष्मजीव बढ़ते हैं और लागत घटती है। वर्मीकम्पोस्ट, हरी खाद (ढैंचा/सनई), दलहन फसल चक्र और जैविक कीट प्रबंधन अपनाएं।"
        ),
        "follow_ups_en": ["Which crop are you planning to grow organically?"],
        "follow_ups_te": ["మీరు ఏ పంటను సేంద్రియ పద్ధతిలో పండించాలనుకుంటున్నారు?"],
    },
    {
        "id": "agri_livestock_aquaculture",
        "intent": "cultivation",
        "keywords": ["livestock", "dairy", "cow", "buffalo", "fodder", "goat", "aquaculture", "fish", "prawn", "pond"],
        "source": "ICAR Animal Science & CIFA Aquaculture Extension Advisories",
        "en": (
            "For dairy/livestock, combine clean drinking water, balanced green + dry fodder + mineral mixture, dry housing ventilation, and scheduled FMD/HS vaccinations via your local veterinary officer. "
            "For aquaculture ponds, monitor dissolved oxygen early morning, avoid overfeeding, and check pond water pH (7.5–8.5) with Fisheries/KVK guidance."
        ),
        "te": (
            "పాడి పశువులకు శుభ్రమైన నీరు, పచ్చిగడ్డి + ఎండుగడ్డి + ఖనిజ లవణాలు మరియు సమయానికి టీకాలు ముఖ్యం. చేపల/రొయ్యల చెరువుల్లో ఉదయం పూట కరిగిన ఆక్సిజన్ (DO) మరియు నీటి pH (7.5–8.5) గమనిస్తూ ఉండాలి."
        ),
        "hi": (
            "पशुपालन में साफ पानी, संतुलित हरा-सूखा चारा, खनिज मिश्रण और समय पर टीकाकरण आवश्यक है। मछली पालन में सुबह के समय घुलित ऑक्सीजन और पानी के pH (7.5–8.5) की जांच करें।"
        ),
        "follow_ups_en": ["Are you asking about dairy cattle/goats or fish/prawn pond care?"],
        "follow_ups_te": ["మీరు పాడి పశువుల గురించా లేక చేపల చెరువు గురించా అడుగుతున్నారు?"],
    },
]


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
        # Boost if crop or disease name explicitly appears
        crop_l = str(d.get("crop", "")).lower()
        dis_l = str(d.get("disease_name", "")).lower()
        if crop_l and any(crop_l in tok or tok in crop_l for tok in q_set):
            overlap += 2
        if dis_l and any(w in q_set for w in dis_l.split() if len(w) > 3):
            overlap += 1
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

    # 5. Verified General Knowledge & Specialized Agri Companion Topics
    for item in COMPANION_KNOWLEDGE_TOPICS:
        kw_set = set(item["keywords"])
        overlap = len(q_set & kw_set)
        if overlap >= 1:
            ans = item.get(lang, item["en"])
            fups = item.get(f"follow_ups_{lang}", item.get("follow_ups_en", []))
            candidates.append(
                RetrievalHit(
                    title=item["id"].replace("_", " ").title(),
                    answer_snippet=ans,
                    source_attribution=item["source"],
                    intent=item["intent"],
                    score=overlap * 3 + 3,
                    follow_ups=fups,
                )
            )

    if not candidates:
        return None
    candidates.sort(key=lambda item: item.score, reverse=True)
    return candidates[0]
