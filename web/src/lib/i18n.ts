export interface LanguageSpec {
  code: string;
  bcp47Locale: string;
  englishName: string;
  nativeName: string;
  priorityTested: boolean;
  uiLocalized: boolean;
}

export const CORE_LANGUAGES: LanguageSpec[] = [
  { code: "te", bcp47Locale: "te-IN", englishName: "Telugu", nativeName: "తెలుగు", priorityTested: true, uiLocalized: true },
  { code: "hi", bcp47Locale: "hi-IN", englishName: "Hindi", nativeName: "हिन्दी", priorityTested: true, uiLocalized: true },
  { code: "en", bcp47Locale: "en-IN", englishName: "English", nativeName: "English", priorityTested: true, uiLocalized: true },
  { code: "ta", bcp47Locale: "ta-IN", englishName: "Tamil", nativeName: "தமிழ்", priorityTested: false, uiLocalized: false },
  { code: "kn", bcp47Locale: "kn-IN", englishName: "Kannada", nativeName: "ಕನ್ನಡ", priorityTested: false, uiLocalized: false },
  { code: "mr", bcp47Locale: "mr-IN", englishName: "Marathi", nativeName: "मराठी", priorityTested: false, uiLocalized: false },
];

export function findLanguageSpec(code: string): LanguageSpec {
  return CORE_LANGUAGES.find((l) => l.code === code.toLowerCase()) ?? CORE_LANGUAGES[2];
}

export interface UiCopy {
  appName: string;
  tagline: string;
  homeGreeting: string;
  tapAndSpeak: string;
  offlineBanner: string;
  navHome: string;
  navAssistant: string;
  navCropDoctor: string;
  navMandi: string;
  navProfile: string;
  weatherTitle: string;
  mandiTitle: string;
  cropDoctorTitle: string;
  irrigationTitle: string;
  knowledgeTitle: string;
  schemesTitle: string;
  profileTitle: string;
  listeningPrompt: string;
  speakOrType: string;
  clearHistory: string;
}

const EN_COPY: UiCopy = {
  appName: "AgriVoice AI",
  tagline: "Your Language. Your Farm. Your Intelligent Farming Partner.",
  homeGreeting: "Namaskaram! How can I help your farm today?",
  tapAndSpeak: "Tap & Speak",
  offlineBanner: "Offline mode active — showing saved records & local ONNX/agronomy tools.",
  navHome: "Home",
  navAssistant: "Assistant",
  navCropDoctor: "Crop Doctor",
  navMandi: "Mandi",
  navProfile: "Profile",
  weatherTitle: "Weather Intelligence",
  mandiTitle: "Mandi Live Prices",
  cropDoctorTitle: "Crop Doctor AI",
  irrigationTitle: "Irrigation Advisor",
  knowledgeTitle: "Knowledge Center",
  schemesTitle: "Govt Schemes",
  profileTitle: "Profile & Settings",
  listeningPrompt: "Listening… speak clearly",
  speakOrType: "Ask in Telugu, Hindi, or English…",
  clearHistory: "Clear Chat History",
};

const TE_COPY: UiCopy = {
  appName: "అగ్రివాయిస్ AI",
  tagline: "మీ భాష. మీ పొలం. మీ స్మార్ట్ వ్యవసాయ నేస్తం.",
  homeGreeting: "నమస్కారం! ఈరోజు మీ పొలానికి నేను ఎలా సహాయపడగలను?",
  tapAndSpeak: "నొక్కి మాట్లాడండి",
  offlineBanner: "ఆఫ్‌లైన్ మోడ్ — సేవ్ చేసిన సమాచారం & లోకల్ ఆకు స్కాన్ అందుబాటులో ఉన్నాయి.",
  navHome: "హోమ్",
  navAssistant: "సహాయకుడు",
  navCropDoctor: "పంట డాక్టర్",
  navMandi: "మండి",
  navProfile: "ప్రొఫైల్",
  weatherTitle: "వాతావరణ సమాచారం",
  mandiTitle: "మండి మార్కెట్ ధరలు",
  cropDoctorTitle: "పంట డాక్టర్ AI",
  irrigationTitle: "నీటిపారుదల సలహా",
  knowledgeTitle: "వ్యవసాయ విజ్ఞానం",
  schemesTitle: "ప్రభుత్వ పథకాలు",
  profileTitle: "ప్రొఫైల్ & సెట్టింగ్స్",
  listeningPrompt: "వింటున్నాను… స్పష్టంగా మాట్లాడండి",
  speakOrType: "తెలుగు, హిందీ లేదా ఇంగ్లీష్‌లో అడగండి…",
  clearHistory: "చరిత్రను క్లియర్ చేయండి",
};

const HI_COPY: UiCopy = {
  appName: "एग्रीवॉइस AI",
  tagline: "आपकी भाषा। आपका खेत। आपका स्मार्ट कृषि साथी।",
  homeGreeting: "नमस्कार! आज मैं आपकी खेती में क्या मदद कर सकता हूँ?",
  tapAndSpeak: "बोलने के लिए टैप करें",
  offlineBanner: "ऑफ़लाइन मोड — सेव जानकारी और लोकल फसल जांच उपलब्ध हैं।",
  navHome: "होम",
  navAssistant: "सहायक",
  navCropDoctor: "फसल डॉक्टर",
  navMandi: "मंडी",
  navProfile: "प्रोफ़ाइल",
  weatherTitle: "मौसम जानकारी",
  mandiTitle: "मंडी लाइव भाव",
  cropDoctorTitle: "फसल डॉक्टर AI",
  irrigationTitle: "सिंचाई सलाहकार",
  knowledgeTitle: "कृषि ज्ञान केंद्र",
  schemesTitle: "सरकारी योजनाएं",
  profileTitle: "प्रोफ़ाइल और सेटिंग्स",
  listeningPrompt: "सुन रहा हूँ… साफ़ बोलें",
  speakOrType: "तेलुगु, हिंदी या अंग्रेजी में पूछें…",
  clearHistory: "इतिहास साफ़ करें",
};

export function getUiCopy(langCode: string): UiCopy {
  switch (langCode.toLowerCase()) {
    case "te":
      return TE_COPY;
    case "hi":
      return HI_COPY;
    default:
      return EN_COPY;
  }
}
