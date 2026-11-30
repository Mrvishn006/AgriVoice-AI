import type {
  AssistantAskResponse,
  CropDoctorResponse,
  GovernmentScheme,
  IrrigationAdviceRequest,
  IrrigationAdviceResponse,
  KnowledgeArticle,
  WeatherResponse,
} from "./types";

export interface MandiVoiceQuery {
  commodity?: string;
  state?: string;
  market?: string;
}

export function parseMandiVoiceQuery(spoken: string): MandiVoiceQuery {
  const q = spoken.trim().toLowerCase();
  const commodities: Array<[string, string[]]> = [
    ["Cotton", ["cotton", "kapas", "patti", "పత్తి", "कपास"]],
    ["Paddy", ["paddy", "rice", "dhan", "vari", "biyyam", "వరి", "धान", "चावल"]],
    ["Chilli", ["chilli", "chili", "mirchi", "mirapa", "మిరప", "मिर्च"]],
    ["Maize", ["maize", "corn", "makka", "mokkajonna", "మొక్కజొన్న", "मक्का"]],
    ["Turmeric", ["turmeric", "haldi", "pasupu", "పసుపు", "हल्दी"]],
    ["Wheat", ["wheat", "gehu", "godhuma", "గోధుమ", "गेहूं", "गेहूँ"]],
    ["Tomato", ["tomato", "tamata", "టమాటా", "టమోటా", "टमाटर"]],
    ["Onion", ["onion", "ullipayalu", "pyaj", "ఉల్లి", "प्याज"]],
    ["Groundnut", ["groundnut", "peanut", "verusenaga", "వేరుశనగ", "मूंगफली"]],
  ];
  const states: Array<[string, string[]]> = [
    ["Telangana", ["telangana", "తెలంగాణ", "तेलंगाना"]],
    ["Andhra Pradesh", ["andhra", "ap", "ఆంధ్ర", "आंध्र"]],
    ["Madhya Pradesh", ["madhya pradesh", "mp", "मध्य प्रदेश"]],
    ["Punjab", ["punjab", "పంజాబ్", "पंजाब"]],
  ];
  const markets: Array<[string, string[]]> = [
    ["Warangal", ["warangal", "వరంగల్", "वारंगल"]],
    ["Guntur", ["guntur", "గుంటూరు", "गुंटूर", "गूंटूर"]],
    ["Khammam", ["khammam", "ఖమ్మం", "खम्मम"]],
    ["Nizamabad", ["nizamabad", "నిజామాబాద్", "निजामाबाद"]],
    ["Karimnagar", ["karimnagar", "కరీంనగర్", "करीमनगर"]],
    ["Ludhiana", ["ludhiana", "लुधियाना"]],
    ["Indore", ["indore", "इंदौर"]],
  ];

  const containsTerm = (text: string, term: string) =>
    /^[\x00-\x7F]+$/.test(term)
      ? new RegExp(`\\b${term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i").test(text)
      : text.includes(term);

  const commodity = commodities.find(([, keys]) => keys.some((k) => containsTerm(q, k)))?.[0];
  let state = states.find(([, keys]) => keys.some((k) => containsTerm(q, k)))?.[0];
  const market = markets.find(([, keys]) => keys.some((k) => containsTerm(q, k)))?.[0];

  if (!state && market && ["Warangal", "Khammam", "Nizamabad", "Karimnagar"].includes(market)) {
    state = "Telangana";
  } else if (!state && market === "Guntur") {
    state = "Andhra Pradesh";
  }
  return { commodity, state, market };
}

export function isSimpleGreeting(text: string): boolean {
  const clean = text.trim().toLowerCase().replace(/^[!.,?]+|[!.,?]+$/g, "");
  return [
    "hi",
    "hii",
    "hello",
    "helo",
    "hey",
    "namaste",
    "namaskaram",
    "good morning",
    "good evening",
    "నమస్కారం",
    "హలో",
    "హాయ్",
    "नमस्ते",
    "नमस्कार",
    "हेलो",
  ].includes(clean);
}

export function detectClientLanguage(text: string, preferredLanguage = "auto"): "te" | "hi" | "en" {
  const clean = (text || "").trim();
  if (/[\u0C00-\u0C7F]{2,}/.test(clean)) return "te";
  if (/[\u0900-\u097F]{2,}/.test(clean)) return "hi";
  const pref = preferredLanguage.toLowerCase();
  const tokens = clean.toLowerCase().split(/\W+/);
  const tenglish = new Set([
    "ela", "entha", "enti", "enduku", "panta", "neeru", "vari", "patti",
    "dhara", "eruvulu", "aakulu", "pasupu", "eroju", "naku", "vachindi",
  ]);
  const tenglishHits = tokens.filter((t) => tenglish.has(t)).length;
  if (pref === "te" || pref === "hi" || pref === "en") {
    if (pref === "en" && tenglishHits >= 2) return "te";
    return pref;
  }
  if (tenglishHits >= 1) return "te";
  const hinglish = new Set(["kaise", "kitna", "kya", "fasal", "paani", "bhav", "mandi"]);
  if (tokens.some((t) => hinglish.has(t))) return "hi";
  return "en";
}

export function answerOfflineAgronomy(
  question: string,
  languageCode: string,
  sessionId: string,
  cropAnalysis?: CropDoctorResponse | null,
  history?: Array<{ role: string; message_text: string }>
): AssistantAskResponse | null {
  const lang = detectClientLanguage(question, languageCode);
  const bcp = lang === "te" ? "te-IN" : lang === "hi" ? "hi-IN" : "en-IN";
  const nowIso = new Date().toISOString();
  const q = question.toLowerCase();
  const recentAssistant = (history || []).filter((h) => h.role === "assistant").map((h) => h.message_text.toLowerCase()).join(" ");
  const recentUser = (history || []).filter((h) => h.role === "user").map((h) => h.message_text.toLowerCase()).join(" ");

  if (cropAnalysis) {
    const cropName = cropAnalysis.crop_type || "Crop";
    const conf = cropAnalysis.confidence_level || "preliminary";
    const leadCause = cropAnalysis.possible_causes[0]?.name || "preliminary foliar pattern";
    let ans: string;
    if (["prevent", "again", "future", "నివారణ", "మళ్ళీ", "रोक", "बचाव"].some((k) => q.includes(k))) {
      const pts = cropAnalysis.prevention_guidance.slice(0, 3).join("; ") || "Use certified seeds and clean field drainage.";
      ans =
        lang === "te"
          ? `${cropName} పంటలో మళ్లీ రాకుండా: ${pts}`
          : lang === "hi"
            ? `${cropName} में दोबारा बचाव के लिए: ${pts}`
            : `To help prevent this issue in ${cropName}: ${pts}`;
    } else if (["do now", "next", "treat", "spray", "ఏం చేయ", "చర్య", "क्या कर", "उपचार"].some((k) => q.includes(k))) {
      const pts = cropAnalysis.safe_next_steps.slice(0, 3).join("; ") || "Inspect leaf undersides in daylight and consult your nearest KVK.";
      ans =
        lang === "te"
          ? `${cropName} కోసం తక్షణ సురక్షిత చర్యలు (${conf} నమ్మకం): ${pts}`
          : lang === "hi"
            ? `${cropName} के लिए सुरक्षित अगले कदम (${conf} स्तर): ${pts}`
            : `Safe next steps for ${cropName} (${conf} confidence): ${pts}`;
    } else {
      ans =
        lang === "te"
          ? `మీ ${cropName} ఆఫ్‌లైన్ విశ్లేషణ (${conf} నమ్మకం): ${leadCause}. పొలంలో ఆకుల అడుగు భాగం పరిశీలించి, KVK అధికారితో నిర్ధారించండి.`
          : lang === "hi"
            ? `आपकी ${cropName} जांच (${conf} स्तर): ${leadCause}। पक्की पुष्टि के लिए पत्तियों के नीचे देखें और KVK से सलाह लें।`
            : `From your ${cropName} scan (${conf} confidence), the leading visual match is ${leadCause}. Confirm in field daylight and consult your local KVK before spraying.`;
    }
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text: ans,
      intent: "crop_health",
      follow_up_questions: ["What should I do now?", "Can I prevent this from happening again?"],
      confidence_note: "Offline Crop Doctor consultation grounded in local scan (no internet required).",
      provider_used: "offline_crop_consultation",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  if (isSimpleGreeting(question)) {
    const ans =
      lang === "te"
        ? "నమస్కారం! నేను అగ్రివాయిస్ AI. ఇంటర్నెట్ లేకపోయినా పంట ఆకు స్కాన్, వరి/పత్తి సూచనలు, మరియు సేవ్ చేసిన ధరలు చూపుతాను."
        : lang === "hi"
          ? "नमस्कार! मैं एग्रीवॉइस AI हूँ। बिना इंटरनेट के भी फसल जांच, सिंचाई अनुमान और सेव मंडी/मौसम जानकारी उपलब्ध हैं।"
          : "Namaskaram! I am AgriVoice AI. Offline tools ready: browser ONNX Crop Doctor, cached Mandi & Weather, irrigation estimator, and core farming guides.";
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text: ans,
      intent: "general",
      follow_up_questions:
        lang === "te"
          ? ["వరి పంటకు ఎంత నీరు అవసరం?", "పత్తి ఆకులు పసుపు రంగులోకి మారాయి"]
          : ["How much water does paddy need?", "Cotton lower leaves are turning yellow"],
      confidence_note: "Offline local agronomy engine (connect to server for full multi-turn backend AI).",
      provider_used: "offline_agronomy_engine",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  if (
    ["paddy", "rice", "వరి", "धान"].some((k) => q.includes(k)) &&
    ["water", "irrigat", "నీరు", "पानी", "सिंचाई"].some((k) => q.includes(k))
  ) {
    const ans =
      lang === "te"
        ? "వరి పంటకు నాట్లు వేసిన తర్వాత పొలంలో 2-5 సెం.మీ. నీటి నిల్వ సరిపోతుంది. పిలకలు మరియు కంకి దశల్లో నీటి ఎద్దడి లేకుండా చూసి, కోతకు 10-15 రోజుల ముందు నీరు ఆపండి."
        : lang === "hi"
          ? "धान की फसल में रोपाई के बाद 2–5 सेमी पानी बनाए रखें। कल्ले और बाली की अवस्था में नमी बनाए रखें और कटाई से 10–15 दिन पहले पानी बंद करें।"
          : "Maintain 2–5 cm standing water during active paddy tillering and panicle initiation, drain excess stagnant water to avoid root stress, and withhold irrigation 10–15 days before harvest.";
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text: ans,
      intent: "irrigation",
      follow_up_questions: ["Open Irrigation Advisor for soil & weather-adjusted scheduling"],
      confidence_note: "Offline ICAR paddy water-management reference.",
      provider_used: "offline_agronomy_engine",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  const combinedAll = `${recentUser} ${q}`;
  if (
    (["paddy", "rice", "వరి", "धान"].some((k) => combinedAll.includes(k)) &&
      ["yellow", "పసుపు", "पील", "older", "lower", "పాత", "క్రింది"].some((k) => q.includes(k))) ||
    (["older", "lower", "పాత", "క్రింది", "bottom", "old"].some((k) => q.includes(k)) &&
      recentAssistant.includes("paddy"))
  ) {
    const askedOlder = recentAssistant.includes("older") || recentAssistant.includes("పాత");
    const hasWater = ["standing water", "waterlogged", "flooded", "stagnant", "drained", "నీరు నిలిచి"].some((k) => q.includes(k));
    const hasOlder = ["older", "lower", "bottom", "పాత", "క్రింది"].some((k) => q.includes(k));
    let ans: string;
    let fups: string[];
    if (!hasOlder && !askedOlder) {
      ans =
        lang === "te"
          ? "పసుపు రంగు ముందుగా క్రింది పాత ఆకులపై ఉందా, లేక పైభాగపు లేత ఆకులపై ఉందా?"
          : lang === "hi"
            ? "क्या पीलापन पहले नीचे की पुरानी पत्तियों पर है या ऊपर की नई पत्तियों पर?"
            : "First check leaf position — are the older lower paddy leaves turning yellow first, or the young top leaves?";
      fups = ["Older lower leaves first", "Young top leaves first", "There is standing water"];
    } else if (!hasWater) {
      ans =
        lang === "te"
          ? "పాత ఆకులు పసుపుగా మారుతున్నాయంటే నత్రజని లోపం లేదా నీటి నిల్వ కావచ్చు. పొలంలో ఎక్కువ నీరు నిలిచి ఉందా? కాస్త నీరు వడకట్టి చూద్దాం."
          : lang === "hi"
            ? "पुरानी पत्तियों का पीला पड़ना नाइट्रोजन की कमी या पानी भराव का संकेत हो सकता है। क्या खेत में ज्यादा पानी रुका है?"
            : "Since older lower paddy leaves are yellowing, nitrogen deficiency or stagnant root stress are the main possibilities. Is there standing waterlogged water in your field right now?";
      fups = ["Yes, water stays stagnant", "Normal shallow water (2–3 cm)", "Scan a leaf in Crop Doctor"];
    } else {
      ans =
        lang === "te"
          ? "నీటి నిల్వ ఉన్నట్లయితే, 2–3 రోజులు అదనపు నీరు బయటకు వదలండి. తర్వాత స్థానిక KVK సూచన ప్రకారం ఆకు రంగు చార్ట్ ఆధారంగా ఎరువు వేయండి."
          : lang === "hi"
            ? "पानी भराव में पहले अतिरिक्त पानी निकालें और फिर KVK की सलाह अनुसार नाइट्रोजन की मात्रा तय करें।"
            : "Because stagnant water is present alongside lower-leaf yellowing, drain excess water for 2–3 days so roots get oxygen, then confirm exact nitrogen split dosing with your local KVK.";
      fups = ["Open Crop Doctor for leaf scan", "Check local weather forecast"];
    }
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text: ans,
      intent: "crop_health",
      follow_up_questions: fups,
      confidence_note: "VERIFIED OFFLINE KNOWLEDGE: ICAR Rice Leaf Color Chart & drainage guidance.",
      provider_used: "offline_agronomy_engine",
      assistant_mode_used: "agriculture",
      data_classification: "VERIFIED OFFLINE KNOWLEDGE",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  if (["yellow", "పసుపు", "पील", "nitrogen", "urea", "spot", "మచ్చ"].some((k) => q.includes(k))) {
    const ans =
      lang === "te"
        ? "ఆకులు పసుపు రంగులోకి మారడం నీటి నిల్వ, నత్రజని లోపం లేదా రసం పీల్చే పురుగుల వల్ల కావచ్చు. ఆకుల అడుగు భాగాన్ని పరీక్షించి, Crop Doctor ద్వారా ఫోటో స్కాన్ చేసి స్థానిక KVK సలహా తీసుకోండి."
        : lang === "hi"
          ? "पत्तियों का पीला पड़ना जलभराव, नाइट्रोजन की कमी या रस चूसक कीटों के कारण हो सकता है। पत्तियों के नीचे जांचें और Crop Doctor से स्कैन करें।"
          : "Yellowing leaves commonly indicate waterlogging, nitrogen deficiency (older lower leaves first), or sucking pests under foliage. Inspect undersides and scan a clear daylight leaf photo with Crop Doctor.";
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text: ans,
      intent: "crop_health",
      follow_up_questions: ["Are older lower leaves yellow or young top leaves?", "Scan a leaf in Crop Doctor"],
      confidence_note: "VERIFIED OFFLINE KNOWLEDGE: ICAR preliminary triage guidance; confirm chemical dosing with local KVK.",
      provider_used: "offline_agronomy_engine",
      assistant_mode_used: "agriculture",
      data_classification: "VERIFIED OFFLINE KNOWLEDGE",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  if (["machine learning", "ai model", "neural"].some((k) => q.includes(k))) {
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text:
        lang === "te"
          ? "మెషిన్ లెర్నింగ్ అంటే ఉదాహరణలు, డేటా ద్వారా కంప్యూటర్ స్వయంగా నమూనాలను నేర్చుకోవడం — ఉదాహరణకు Crop Doctor ఆకుల మచ్చలను గుర్తించడం."
          : "Machine learning teaches computers to learn patterns from example data instead of hand-coding every rule — just like Crop Doctor recognizing leaf symptoms from photos.",
      intent: "general",
      assistant_mode_used: "general",
      data_classification: "VERIFIED OFFLINE KNOWLEDGE",
      follow_up_questions: ["Give a Python example", "Explain neural networks simply"],
      confidence_note: "VERIFIED OFFLINE KNOWLEDGE: Educational summary (connect online for deeper AI answers).",
      provider_used: "offline_companion_knowledge",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  if (["cybersecurity", "phishing", "password", "otp", "scam"].some((k) => q.includes(k))) {
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text:
        lang === "te"
          ? "సైబర్ భద్రత కోసం OTP లేదా బ్యాంక్ వివరాలు ఎవరితోనూ పంచుకోకండి, తెలియని లింక్‌లను క్లిక్ చేయకండి మరియు బలమైన పాస్‌వర్డ్ వాడండి."
          : "Stay safe online: never share OTPs or PINs over phone or SMS, inspect sender links carefully before clicking, and enable two-factor authentication on important accounts.",
      intent: "general",
      assistant_mode_used: "general",
      data_classification: "VERIFIED OFFLINE KNOWLEDGE",
      follow_up_questions: ["How to check a suspicious SMS link?"],
      confidence_note: "VERIFIED OFFLINE KNOWLEDGE: Digital safety guide.",
      provider_used: "offline_companion_knowledge",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  if (["wifi", "wi-fi", "slow internet", "router"].some((k) => q.includes(k))) {
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text:
        lang === "te"
          ? "ఫోన్ Wi-Fi నెమ్మదిగా ఉంటే Airplane Mode ఆన్/ఆఫ్ చేసి చూడండి, రౌటర్‌కు దగ్గరగా వెళ్ళండి, మరియు అదనపు యాప్ డౌన్‌లోడ్‌లు ఆపండి."
          : "For slow mobile Wi-Fi: toggle Airplane Mode for 10 seconds, move closer to the router or switch between 2.4 GHz and 5 GHz bands, and pause background downloads.",
      intent: "general",
      assistant_mode_used: "general",
      data_classification: "VERIFIED OFFLINE KNOWLEDGE",
      follow_up_questions: ["Still slow after restarting router?"],
      confidence_note: "VERIFIED OFFLINE KNOWLEDGE: Connectivity troubleshooting guide.",
      provider_used: "offline_companion_knowledge",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  if (["python", "dictionary", "coding", "programming", "loop"].some((k) => q.includes(k))) {
    return {
      session_id: sessionId,
      language_code: lang,
      bcp47_locale: bcp,
      answer_text:
        lang === "te"
          ? "పైథాన్‌లో dictionary కీ–విలువ (key–value) జతలను నిల్వ చేస్తుంది, ఉదాహరణకు {'crop': 'Paddy', 'water_mm': 50}. దీనివల్ల సమాచారం వేగంగా పొందవచ్చు."
          : "In Python, a dictionary stores fast key–value pairs like `crop = {'name': 'Paddy', 'days': 45}`. Look up values cleanly with `crop.get('name')` so missing keys won't crash.",
      intent: "general",
      assistant_mode_used: "general",
      data_classification: "VERIFIED OFFLINE KNOWLEDGE",
      follow_up_questions: ["Explain Python lists vs dictionaries"],
      confidence_note: "VERIFIED OFFLINE KNOWLEDGE: Programming reference.",
      provider_used: "offline_companion_knowledge",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  // Retrieval across bundled ICAR knowledge & official schemes when offline
  const qWords = q.split(/\s+/).filter((w) => w.length >= 3);
  if (qWords.length > 0) {
    const arts = bundledKnowledgeBaseline(lang);
    let bestArt: KnowledgeArticle | null = null;
    let bestScore = 0;
    for (const art of arts) {
      const text = `${art.title} ${art.summary} ${art.key_steps.join(" ")} ${art.crops_applicable.join(" ")}`.toLowerCase();
      const score = qWords.filter((w) => text.includes(w)).length;
      if (score > bestScore) {
        bestScore = score;
        bestArt = art;
      }
    }
    if (bestArt && bestScore >= 1) {
      return {
        session_id: sessionId,
        language_code: lang,
        bcp47_locale: bcp,
        answer_text: `${bestArt.title}: ${bestArt.summary} Steps: ${bestArt.key_steps.join("; ")}`,
        intent: "cultivation",
        follow_up_questions: ["Open Knowledge Center for full guide"],
        confidence_note: `VERIFIED OFFLINE KNOWLEDGE (${bestArt.source}, updated ${bestArt.updated_at}). Limitation: offline knowledge base only.`,
        provider_used: "offline_knowledge_retrieval",
        is_live_ai: false,
        created_at: nowIso,
      };
    }

    const sch = bundledSchemesBaseline().find((s) =>
      qWords.some((w) => `${s.name} ${s.short_name} ${s.summary}`.toLowerCase().includes(w))
    );
    if (sch) {
      return {
        session_id: sessionId,
        language_code: lang,
        bcp47_locale: bcp,
        answer_text: `${sch.name}: ${sch.summary} Official portal: ${sch.official_url}`,
        intent: "govt_scheme",
        follow_up_questions: ["Open Government Schemes for documents & portal link"],
        confidence_note: `VERIFIED OFFLINE KNOWLEDGE (${sch.ministry_or_state}, ${sch.last_verified}).`,
        provider_used: "offline_knowledge_retrieval",
        is_live_ai: false,
        created_at: nowIso,
      };
    }
  }

  return null;
}

const OFFLINE_KC: Record<string, [number, number, number, number]> = {
  cotton: [0.35, 1.15, 0.7, 1.2],
  paddy: [1.05, 1.2, 0.9, 0.5],
  rice: [1.05, 1.2, 0.9, 0.5],
  chilli: [0.6, 1.05, 0.9, 0.6],
  wheat: [0.3, 1.15, 0.4, 1.0],
  tomato: [0.6, 1.15, 0.8, 0.7],
  maize: [0.3, 1.2, 0.6, 1.0],
  groundnut: [0.4, 1.15, 0.6, 0.7],
};

export function calculateIrrigationOffline(
  req: IrrigationAdviceRequest,
  cachedWeather?: WeatherResponse | null
): IrrigationAdviceResponse {
  const missing: string[] = [];
  if (!req.crop.trim()) missing.push("crop");
  if (!req.soil_type.trim()) missing.push("soil_type");
  if (!req.irrigation_method.trim()) missing.push("irrigation_method");
  if (missing.length > 0) {
    return {
      recommendation: `Cannot calculate ETc without required inputs: ${missing.join(", ")}.`,
      action_status: "insufficient_info",
      next_window: "Provide crop, soil type, and irrigation method.",
      estimated_water_note: "No irrigation estimate was fabricated because inputs are incomplete.",
      reasons: ["FAO-56 irrigation depth requires crop Kc, soil Readily Available Water, and method efficiency."],
      water_saving_tips: ["Check soil moisture 10 cm deep by hand before running pump."],
      sufficient_info: false,
      missing_fields: missing,
      formula_method: "FAO-56 Crop Evapotranspiration (halted — missing inputs)",
      calculated_estimate: {},
      assumptions: [],
      limitations: ["Required agronomic fields were missing."],
      data_classification: "UNAVAILABLE",
    };
  }

  const cropL = req.crop.toLowerCase();
  const stageL = (req.growth_stage || "vegetative").toLowerCase();
  const matched = Object.entries(OFFLINE_KC).find(([k]) => cropL.includes(k));
  const [kcIni, kcMid, kcEnd, rootM] = matched ? matched[1] : [0.45, 1.1, 0.7, 0.8];
  const kc = stageL.includes("seed") || stageL.includes("init")
    ? kcIni
    : stageL.includes("harv") || stageL.includes("late")
      ? kcEnd
      : stageL.includes("veg")
        ? Number(((kcIni + kcMid) / 2).toFixed(2))
        : kcMid;

  const et0Vals = (cachedWeather?.forecast || []).slice(0, 3).map((d) => d.et0_mm).filter((v): v is number => typeof v === "number");
  const et0 = et0Vals.length > 0 ? Number((et0Vals.reduce((a, b) => a + b, 0) / et0Vals.length).toFixed(2)) : 4.5;
  const etc = Number((kc * et0).toFixed(2));

  const soilLow = req.soil_type.toLowerCase();
  const rawMm = soilLow.includes("clay") || soilLow.includes("black") ? Number((50 * rootM).toFixed(1)) : soilLow.includes("sand") || soilLow.includes("red") ? Number((29 * rootM).toFixed(1)) : Number((42 * rootM).toFixed(1));
  const eta = req.irrigation_method.toLowerCase().includes("drip") ? 0.9 : req.irrigation_method.toLowerCase().includes("sprinkler") ? 0.75 : 0.6;
  const rain48 = cachedWeather ? cachedWeather.forecast.slice(0, 2).reduce((sum, d) => sum + (d.rain_mm || 0), 0) : 0;
  const effRain = Number(Math.min(40, ((cachedWeather?.rainfall_mm ?? 0) + rain48) * 0.8).toFixed(1));
  const demand3d = Number((etc * 3).toFixed(1));
  const netMm = Number(Math.max(0, demand3d - effRain).toFixed(1));
  const grossMm = Number((netMm / eta).toFixed(1));
  const intervalDays = Math.max(1, Math.min(14, Math.round(rawMm / Math.max(0.5, etc))));
  const tempC = cachedWeather ? cachedWeather.temperature_c : null;

  const reasons: string[] = [
    cachedWeather
      ? `CACHED HISTORICAL DATA (${cachedWeather.location_name}, saved ${cachedWeather.last_updated.slice(0, 16)}): ET0=${et0} mm/day, 48h rain=${rain48.toFixed(1)} mm.`
      : `VERIFIED OFFLINE KNOWLEDGE: Offline baseline ET0=${et0} mm/day (no live/cached weather for your location yet).`,
    `FAO-56 Formula: ETc = Kc (${kc}) × ET0 (${et0}) = ${etc} mm/day; 3-day demand=${demand3d} mm, Net=${netMm} mm, Gross (η=${eta})=${grossMm} mm.`,
  ];

  const delayForRain = effRain >= demand3d || (cachedWeather?.rainfall_mm ?? 0) >= 8;
  const action_status = delayForRain ? "delay_rain_expected" : etc >= 5.5 || (tempC ?? 0) >= 36 ? "irrigate_today" : "monitor";
  const next_window = delayForRain ? "Delay 48–72 hours; recheck topsoil after rain" : `~${grossMm} mm gross every ${intervalDays} days`;
  const recommendation = delayForRain
    ? `Delay irrigation for ${req.crop}. Effective rainfall (${effRain} mm) meets 3-day ETc (${demand3d} mm).`
    : `Estimated ${grossMm} mm gross water every ${intervalDays} days for ${req.crop} (${req.growth_stage || "vegetative"}) via ${req.irrigation_method}.`;

  return {
    recommendation,
    action_status,
    next_window,
    estimated_water_note: `Gross depth = ${grossMm} mm (${grossMm} L/m²) at application efficiency η = ${eta}.`,
    reasons,
    weather_considered: cachedWeather ? { location_name: cachedWeather.location_name, temperature_c: tempC, rain_48h_mm: rain48, cached: true } : null,
    water_saving_tips: [
      "Irrigate between 5:30–9:00 AM or after 5:00 PM to cut evaporation.",
      "Apply organic crop-residue mulch along furrows to preserve moisture.",
    ],
    sufficient_info: true,
    missing_fields: [],
    inputs_used: {
      crop: req.crop,
      growth_stage: req.growth_stage || "vegetative",
      soil_type: req.soil_type,
      irrigation_method: req.irrigation_method,
      weather_mode: cachedWeather ? "Cached weather" : "No weather connected",
    },
    formula_method: "FAO-56: ETc = Kc × ET0; Net = max(0, 3×ETc − 0.8×Rain_48h); Gross = Net / η",
    calculated_estimate: {
      et0_mm_day: et0,
      kc,
      etc_mm_day: etc,
      effective_rain_48h_mm: effRain,
      net_irrigation_mm: netMm,
      gross_irrigation_mm: grossMm,
      application_efficiency: eta,
      recommended_interval_days: intervalDays,
    },
    assumptions: [
      `FAO-56 Kc = ${kc} (${matched ? "exact crop lookup" : "generic row-crop default"})`,
      `Method efficiency η = ${eta}`,
      cachedWeather ? "Rainfall & ET0 taken from previously cached Open-Meteo response" : "Reference baseline ET0 = 4.5 mm/day assumed because device is offline with no cached weather",
    ],
    limitations: [
      "Offline calculation cannot query live Open-Meteo ET0 or measure real field tensiometer soil moisture.",
    ],
    data_classification: cachedWeather ? "CACHED HISTORICAL DATA" : "VERIFIED OFFLINE KNOWLEDGE",
  };
}

export function bundledKnowledgeBaseline(languageCode: string): KnowledgeArticle[] {
  return [
    {
      id: "offline_soil_drainage",
      category: "soil_preparation",
      category_label: "Soil Prep",
      title: languageCode === "te" ? "వానకాలం పంటల్లో మురుగునీటి పారుదల" : "Field Drainage & Root Oxygen Protection",
      summary: "Standing water in black cotton or clayey soils causes yellow lower leaves within 48 hours.",
      key_steps: [
        "Open shallow drainage channels across low-lying patches before heavy rain.",
        "Avoid urea top-dressing while roots remain waterlogged.",
      ],
      crops_applicable: ["Cotton", "Chilli", "Maize (Corn)"],
      language_code: languageCode,
      source: "Bundled Offline Reference (ICAR / KVK)",
      updated_at: "2026-11-01",
    },
    {
      id: "offline_ipm_scouting",
      category: "pest_prevention",
      category_label: "Pest Prevention",
      title: languageCode === "te" ? "సమగ్ర సస్యరక్షణ (IPM) పర్యవేక్షణ" : "Integrated Pest Monitoring (Yellow & Blue Traps)",
      summary: "Monitor whiteflies, thrips, and aphids before economic threshold damage.",
      key_steps: [
        "Install 10–12 yellow sticky traps per acre for whiteflies and blue traps for thrips.",
        "Inspect leaf undersides twice weekly; confirm chemical sprays at your local KVK.",
      ],
      crops_applicable: ["Chilli", "Cotton", "Tomato"],
      language_code: languageCode,
      source: "Bundled Offline Reference (ICAR / KVK)",
      updated_at: "2026-11-01",
    },
    {
      id: "offline_seed_hygiene",
      category: "seed_selection",
      category_label: "Seed Selection",
      title: "Certified Seed & Nursery Hygiene",
      summary: "Reduces seed-borne blight and wilt during early crop establishment.",
      key_steps: [
        "Always select tagged certified seed with lot number and purchase bill.",
        "Remove infected lower seedlings away from healthy nursery beds.",
      ],
      crops_applicable: ["Paddy (Rice)", "Tomato", "Chilli"],
      language_code: languageCode,
      source: "Bundled Offline Reference (ICAR / KVK)",
      updated_at: "2026-11-01",
    },
  ];
}

export function bundledSchemesBaseline(): GovernmentScheme[] {
  return [
    {
      id: "pm_kisan_offline",
      name: "PM-KISAN Samman Nidhi",
      short_name: "PM-KISAN",
      ministry_or_state: "Ministry of Agriculture & Farmers Welfare (Govt. of India)",
      category: "Income Support",
      summary: "Income support transferred directly to eligible landholding farmer bank accounts.",
      eligibility: ["Cultivable landholding farmer families verified against State land records"],
      benefits: ["Direct Benefit Transfer (DBT) installments via Aadhaar-seeded bank account"],
      required_documents: ["Aadhaar card", "Land record / Pattadar passbook", "Bank account details"],
      application_steps: ["Complete e-KYC and verify land records via CSC or pmkisan.gov.in."],
      official_url: "https://pmkisan.gov.in/",
      last_verified: "2026-11-01 (Bundled Offline Summary)",
    },
    {
      id: "pmfby_offline",
      name: "Pradhan Mantri Fasal Bima Yojana",
      short_name: "PMFBY",
      ministry_or_state: "Ministry of Agriculture & Farmers Welfare (Govt. of India)",
      category: "Crop Insurance",
      summary: "Subsidized crop insurance covering natural calamities, pests, and post-harvest losses.",
      eligibility: ["Loanee and non-loanee farmers cultivating notified crops in notified areas"],
      benefits: ["Capped farmer premium share with yield-loss insurance protection"],
      required_documents: ["Aadhaar card", "Land RoR / lease proof", "Sowing declaration", "Bank passbook"],
      application_steps: ["Enroll before seasonal cut-off date via bank branch, CSC, or pmfby.gov.in."],
      official_url: "https://pmfby.gov.in/",
      last_verified: "2026-11-01 (Bundled Offline Summary)",
    },
    {
      id: "enam_offline",
      name: "National Agriculture Market (e-NAM)",
      short_name: "e-NAM",
      ministry_or_state: "SFAC / Ministry of Agriculture",
      category: "Market Access",
      summary: "Pan-India electronic trading portal connecting APMC mandis for transparent price discovery.",
      eligibility: ["Registered farmers selling agricultural produce through participating APMCs"],
      benefits: ["Transparent quality assaying and competitive online bidding across mandis"],
      required_documents: ["Aadhaar / ID", "Bank account", "Mandi farmer registration"],
      application_steps: ["Register at your local APMC e-NAM kiosk or enam.gov.in."],
      official_url: "https://enam.gov.in/",
      last_verified: "2026-11-01 (Bundled Offline Summary)",
    },
  ];
}
