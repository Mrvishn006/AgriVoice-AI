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

  const commodity = commodities.find(([, keys]) => keys.some((k) => q.includes(k)))?.[0];
  let state = states.find(([, keys]) => keys.some((k) => q.includes(k)))?.[0];
  const market = markets.find(([, keys]) => keys.some((k) => q.includes(k)))?.[0];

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

export function answerOfflineAgronomy(
  question: string,
  languageCode: string,
  sessionId: string,
  cropAnalysis?: CropDoctorResponse | null
): AssistantAskResponse | null {
  const lang = languageCode.toLowerCase();
  const bcp = lang === "te" ? "te-IN" : lang === "hi" ? "hi-IN" : "en-IN";
  const nowIso = new Date().toISOString();
  const q = question.toLowerCase();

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
      confidence_note: "Offline ICAR preliminary triage guidance; confirm chemical dosing with local KVK.",
      provider_used: "offline_agronomy_engine",
      is_live_ai: false,
      created_at: nowIso,
    };
  }

  return null;
}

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
      recommendation: `Please provide missing details before planning irrigation: ${missing.join(", ")}.`,
      action_status: "insufficient_info",
      next_window: "Enter crop, soil type, and irrigation method.",
      estimated_water_note: "Calculation requires crop, soil type, and method.",
      reasons: ["Irrigation timing depends strongly on soil retention and irrigation method efficiency."],
      water_saving_tips: ["Check soil moisture 10 cm deep before running pump."],
      sufficient_info: false,
      missing_fields: missing,
    };
  }

  const soilLow = req.soil_type.toLowerCase();
  const interval =
    soilLow.includes("black") || soilLow.includes("clay")
      ? "Every 6–8 days"
      : soilLow.includes("sand") || soilLow.includes("red")
        ? "Every 3–4 days (lighter cycles)"
        : "Every 4–6 days";

  const methodNote = req.irrigation_method.toLowerCase().includes("drip")
    ? "Run drip lines for 45–60 minutes early morning to cut evaporation loss vs flood irrigation."
    : req.irrigation_method.toLowerCase().includes("sprinkler")
      ? "Run sprinklers early morning or evening in calm wind to prevent drift."
      : "Use alternate-furrow irrigation and prevent prolonged root stagnation (except paddy).";

  const rain48 = cachedWeather ? cachedWeather.forecast.slice(0, 2).reduce((sum, d) => sum + (d.rain_mm || 0), 0) : 0;
  const tempC = cachedWeather ? cachedWeather.temperature_c : 30;
  const reasons: string[] = [];
  if (cachedWeather) {
    reasons.push(
      `Calculated offline using cached weather for ${cachedWeather.location_name}: ${cachedWeather.temperature_c}°C, 48h forecast rain ${rain48.toFixed(1)} mm (cached ${cachedWeather.last_updated.slice(0, 16)}).`
    );
  } else {
    reasons.push("Estimated offline calculation (no cached weather saved): based strictly on soil texture, method efficiency, and growth stage.");
  }
  reasons.push(`Baseline interval for ${req.soil_type}: ${interval}.`);

  const delayForRain = rain48 >= 15 || (cachedWeather?.rainfall_mm ?? 0) >= 8;
  const action_status = delayForRain ? "delay_rain_expected" : tempC >= 36 ? "irrigate_today" : "monitor";
  const next_window = delayForRain ? "Delay 48–72 hours; recheck topsoil after rain" : tempC >= 36 ? "Early morning (5:30–8:30 AM)" : interval;
  const recommendation = delayForRain
    ? `Estimated Offline Advice: Delay irrigation for ${req.crop}. Cached forecast indicates ${rain48.toFixed(1)} mm rainfall.`
    : tempC >= 36
      ? `Estimated Offline Advice: Warm conditions (${tempC}°C) increase transpiration; irrigate ${req.crop} (${req.growth_stage}) ${interval}.`
      : `Estimated Offline Advice: Check moisture 3–4 inches deep for ${req.crop} (${req.growth_stage}); follow ${interval} via ${req.irrigation_method}.`;

  return {
    recommendation,
    action_status,
    next_window,
    estimated_water_note: methodNote,
    reasons,
    weather_considered: cachedWeather ? { location_name: cachedWeather.location_name, temperature_c: tempC, rain_48h_mm: rain48, cached: true } : null,
    water_saving_tips: [
      "Irrigate between 5:30–9:00 AM or after 5:00 PM to cut evaporation.",
      "Apply organic crop-residue mulch along furrows to preserve moisture.",
    ],
    sufficient_info: true,
    missing_fields: [],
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
