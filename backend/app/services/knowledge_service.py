from typing import Optional
from app.providers.languages import get_language_spec

KNOWLEDGE_ARTICLES = [
    {
        "id": "seed_selection_01",
        "category": "seed_selection",
        "category_label": {"en": "Seed Selection", "te": "విత్తన ఎంపిక", "hi": "बीज चयन"},
        "title": {
            "en": "Choosing Certified Seeds & Germination Testing",
            "te": "ధృవీకరించబడిన విత్తనాలు & మొలక పరీక్ష",
            "hi": "प्रमाणित बीज चयन और अंकुरण परीक्षण",
        },
        "summary": {
            "en": "Selecting disease-tolerant certified varieties suited to your district rainfall and doing a 100-seed wet-cloth test prevents crop failure.",
            "te": "మీ జిల్లా వర్షపాతానికి అనువైన ధృవీకరించిన విత్తనాలను ఎంచుకొని, విత్తే ముందు 100 విత్తనాలతో మొలక పరీక్ష చేయడం వల్ల నష్టం తగ్గుతుంది.",
            "hi": "अपने क्षेत्र के मौसम के अनुसार रोग-रोधी प्रमाणित बीज चुनें और बुवाई से पहले 100 बीजों का अंकुरण परीक्षण जरूर करें।",
        },
        "key_steps": {
            "en": [
                "Buy certified seeds with intact tag and expiry date from cooperative societies or authorized dealers.",
                "Test germination before sowing: wrap 100 seeds in a moist cloth for 4–5 days; aim for 80%+ sprouting.",
                "Choose short-duration or drought-tolerant hybrids if monsoon arrival is delayed.",
            ],
            "te": [
                "అధీకృత డీలర్లు లేదా సహకార సంఘాల నుండి ట్యాగ్ మరియు గడువు తేదీ ఉన్న ధృవీకరించిన విత్తనాలే కొనండి.",
                "విత్తే ముందు 100 విత్తనాలను తడి గుడ్డలో 4-5 రోజులు ఉంచి మొలక శాతం (80%+) పరీక్షించండి.",
                "వర్షాలు ఆలస్యమైతే స్వల్పకాలిక లేదా కరువును తట్టుకునే రకాలను ఎంచుకోండి.",
            ],
            "hi": [
                "सहकारी समिति या अधिकृत विक्रेता से टैग और समाप्ति तिथि देखकर ही प्रमाणित बीज खरीदें।",
                "बुवाई से पहले 100 बीजों को गीले कपड़े में 4–5 दिन रखकर कम से कम 80% अंकुरण जांचें।",
                "मानसून देर से आए तो कम अवधि या सूखा सहनशील किस्में चुनें।",
            ],
        },
        "crops_applicable": ["Cotton", "Paddy", "Maize", "Pulses"],
    },
    {
        "id": "soil_prep_01",
        "category": "soil_preparation",
        "category_label": {"en": "Soil Preparation", "te": "నేల తయారీ", "hi": "खेत की तैयारी"},
        "title": {
            "en": "Deep Summer Ploughing, Organic Matter & Soil Testing",
            "te": "లోతు దుక్కి, సేంద్రియ ఎరువులు & నేల పరీక్ష",
            "hi": "गहरी जुताई, जैविक खाद और मिट्टी जांच",
        },
        "summary": {
            "en": "Healthy soil structure improves root growth, water infiltration, and suppresses soil-borne pests naturally.",
            "te": "సరైన నేల తయారీ వేర్ల పెరుగుదల, నీటి నిల్వ సామర్థ్యం మరియు సహజంగా తెగుళ్ల నివారణకు సహాయపడుతుంది.",
            "hi": "सही खेत की तैयारी से जड़ों का विकास, जल धारण क्षमता और मिट्टी जनित कीटों से सुरक्षा बढ़ती है।",
        },
        "key_steps": {
            "en": [
                "Collect soil samples from 5–6 spots in a zig-zag pattern before sowing for Soil Health Card testing.",
                "Apply well-decomposed Farmyard Manure (FYM) or compost 2–3 weeks before sowing.",
                "Prepare proper drainage channels in black clay soils to prevent Kharif waterlogging.",
            ],
            "te": [
                "విత్తే ముందు పొలంలో 5-6 చోట్ల మట్టి నమూనాలు సేకరించి సాయిల్ హెల్త్ కార్డ్ పరీక్ష చేయించండి.",
                "విత్తడానికి 2-3 వారాల ముందు బాగా మాగిన పశువుల ఎరువు లేదా కంపోస్ట్ వేయండి.",
                "నల్ల రేగడి భూముల్లో వర్షపు నీరు నిలవకుండా మురుగునీటి కాలువలు ఏర్పాటు చేయండి.",
            ],
            "hi": [
                "बुवाई से पहले खेत के 5-6 स्थानों से मिट्टी का नमूना लेकर सॉइल हेल्थ कार्ड जांच कराएं।",
                "बुवाई से 2-3 सप्ताह पहले अच्छी तरह सड़ी गोबर की खाद या कम्पोस्ट मिलाएं।",
                "काली मिट्टी में जलभराव रोकने के लिए जल निकासी नालियां बनाएं।",
            ],
        },
        "crops_applicable": ["All Field Crops", "Vegetables"],
    },
    {
        "id": "fertilizer_01",
        "category": "fertilizer_management",
        "category_label": {"en": "Fertilizer Management", "te": "ఎరువుల యాజమాన్యం", "hi": "उर्वरक प्रबंधन"},
        "title": {
            "en": "Balanced NPK & Split Nitrogen Application",
            "te": "సమతుల్య NPK & విడతల వారీ నత్రజని వాడకం",
            "hi": "संतुलित NPK और किस्तों में नाइट्रोजन उपयोग",
        },
        "summary": {
            "en": "Applying all urea at once causes leaching and attracts sucking pests. Split dosing matches crop uptake.",
            "te": "ఒకేసారి మొత్తం యూరియా వేయడం వల్ల వృథా అవుతుంది మరియు రసం పీల్చే పురుగులు పెరుగుతాయి. విడతలుగా వేయడం ఉత్తమం.",
            "hi": "एक साथ सारा यूरिया डालने से पोषक तत्व बह जाते हैं और रस चूसने वाले कीट बढ़ते हैं। इसे किस्तों में दें।",
        },
        "key_steps": {
            "en": [
                "Apply Phosphorus and Potash mostly as basal dose near root zone during sowing/transplanting.",
                "Split Nitrogen (Urea) into 2–3 doses (basal, active vegetative, and pre-flowering).",
                "Include micronutrients like Zinc or Boron only when deficiency symptoms or soil tests indicate need.",
            ],
            "te": [
                "భాస్వరం (ఫాస్పరస్) మరియు పొటాష్ ఎరువులను విత్తే లేదా నాటే సమయంలో వేరు దగ్గర వేయండి.",
                "నత్రజని (యూరియా)ను 2-3 విడతలుగా (మొదటి దశ, పెరుగుదల దశ, పూత ముందు) వేయండి.",
                "నేల పరీక్ష లేదా ఆకు లోపం ఉంటేనే జింక్, బోరాన్ వంటి సూక్ష్మపోషకాలు వాడండి.",
            ],
            "hi": [
                "फास्फोरस और पोटाश की मुख्य मात्रा बुवाई या रोपाई के समय जड़ क्षेत्र के पास दें।",
                "नाइट्रोजन (यूरिया) को 2–3 किस्तों में (बुवाई, बढ़वार और फूल आने से पहले) बांटकर दें।",
                "जिंक या बोरोन जैसे सूक्ष्म पोषक तत्व मिट्टी जांच या लक्षण दिखने पर ही डालें।",
            ],
        },
        "crops_applicable": ["Paddy", "Wheat", "Cotton", "Maize"],
    },
    {
        "id": "cultivation_01",
        "category": "crop_cultivation",
        "category_label": {"en": "Crop Cultivation", "te": "పంట సాగు", "hi": "फसल की खेती"},
        "title": {
            "en": "Line Sowing, Spacing & Intercropping Benefits",
            "te": "వరుసల్లో విత్తడం, దూరం & అంతరపంట లాభాలు",
            "hi": "पंक्ति बुवाई, उचित दूरी और अंतःफसल के लाभ",
        },
        "summary": {
            "en": "Proper plant spacing improves sunlight penetration, reduces fungal humidity, and enables easy inter-cultivation.",
            "te": "మొక్కల మధ్య సరైన దూరం వల్ల సూర్యరశ్మి బాగా తగిలి తెగుళ్లు తగ్గుతాయి మరియు కలుపు తీయడం సులభమవుతుంది.",
            "hi": "पौधों के बीच सही दूरी से धूप और हवा अच्छी मिलती है, फफूंद रोग कम होते हैं और निराई आसान होती है।",
        },
        "key_steps": {
            "en": [
                "Follow crop-specific row-to-row and plant-to-plant spacing instead of dense broadcasting.",
                "Practice intercropping (e.g., Cotton + Redgram/Greengram) to reduce risk and improve nitrogen.",
                "Perform timely weeding at 20–25 days and 40–45 days after sowing.",
            ],
            "te": [
                "వెదజల్లడం కాకుండా పంటకు తగిన వరుస దూరం పాటించి విత్తండి.",
                "పత్తిలో కంది లేదా పెసర వంటి అంతరపంటలు వేయడం ద్వారా ఆదాయ భద్రత పెరుగుతుంది.",
                "విత్తిన 20-25 రోజులకు మరియు 40-45 రోజులకు కలుపు నివారణ చేయండి.",
            ],
            "hi": [
                "छिटकवां बुवाई के बजाय फसल के अनुसार पंक्ति और पौधे की सही दूरी रखें।",
                "जोखिम कम करने के लिए कपास के साथ अरहर या मूंग जैसी अंतःफसल अपनाएं।",
                "बुवाई के 20–25 दिन और 40–45 दिन पर समय से निराई-गुड़ाई करें।",
            ],
        },
        "crops_applicable": ["Cotton", "Pulses", "Groundnut", "Chilli"],
    },
    {
        "id": "pest_prev_01",
        "category": "pest_prevention",
        "category_label": {"en": "Pest Prevention", "te": "తెగుళ్ల నివారణ", "hi": "कीट रोकथाम"},
        "title": {
            "en": "Integrated Pest Management (IPM) Before Chemical Sprays",
            "te": "రసాయన పిచికారీ ముందు సమగ్ర సస్యరక్షణ (IPM)",
            "hi": "रासायनिक छिड़काव से पहले एकीकृत कीट प्रबंधन (IPM)",
        },
        "summary": {
            "en": "Early monitoring and biological/mechanical controls protect beneficial insects and lower input costs.",
            "te": "ముందుగానే ఎరలు వేసి గమనించడం వల్ల మిత్ర పురుగులు రక్షించబడి ఖర్చు తగ్గుతుంది.",
            "hi": "प्रारंभिक निगरानी और जैविक/यांत्रिक उपायों से मित्र कीट बचते हैं और खेती की लागत घटती है।",
        },
        "key_steps": {
            "en": [
                "Install pheromone traps (4–5 per acre) for bollworms or fruit borers and sticky traps for whiteflies/thrips.",
                "Grow border/trap crops like marigold or castor to divert pests from the main crop.",
                "Consult local KVK or agriculture officer before selecting any pesticide and follow safe waiting periods.",
            ],
            "te": [
                "కాయతొలుచు పురుగు కోసం ఎకరాకు 4-5 లింగాకర్షక బుట్టలు, రసం పీల్చే పురుగుల కోసం పసుపు/నీలం అంటుకునే రేకులు పెట్టండి.",
                "పొలం చుట్టూ బంతి లేదా ఆముదం వంటి ఎర పంటలు వేయండి.",
                "మందుల పిచికారీ ముందు KVK లేదా వ్యవసాయ అధికారి సలహా తీసుకోండి.",
            ],
            "hi": [
                "सुंडी/इल्ली के लिए 4–5 फेरोमोन ट्रैप प्रति एकड़ और सफेद मक्खी/थ्रिप्स के लिए पीले-नीले स्टिकी ट्रैप लगाएं।",
                "मुख्य फसल को बचाने के लिए खेत की मेड़ पर गेंदा या अरंडी जैसी ट्रैप फसल लगाएं।",
                "किसी भी कीटनाशक के चुनाव से पहले नजदीकी KVK या कृषि अधिकारी से सलाह लें।",
            ],
        },
        "crops_applicable": ["Cotton", "Chilli", "Tomato", "Paddy"],
    },
    {
        "id": "harvest_01",
        "category": "harvesting",
        "category_label": {"en": "Harvesting", "te": "పంట కోత", "hi": "कटाई प्रबंधन"},
        "title": {
            "en": "Right Maturity Indicators & Clean Harvesting",
            "te": "సరైన పక్వత గుర్తులు & శుభ్రమైన పంట కోత",
            "hi": "सही परिपक्वता पहचान और स्वच्छ कटाई",
        },
        "summary": {
            "en": "Harvesting too early reduces grain weight; harvesting too late causes shattering and quality loss.",
            "te": "ముందుగా కోస్తే గింజ బరువు తగ్గుతుంది; ఆలస్యమైతే రాలిపోయి నాణ్యత తగ్గుతుంది.",
            "hi": "जल्दी कटाई से दाने का वजन कम रहता है और देर से कटाई करने पर दाने झड़ने व गुणवत्ता घटने का खतरा रहता है।",
        },
        "key_steps": {
            "en": [
                "For Paddy, harvest when ~80–85% of spikelets turn golden yellow and grains are firm.",
                "For Cotton, pick dry, fully burst bolls during mid-morning after dew dries to preserve lint grade.",
                "Avoid harvesting immediately after rain to prevent fungal discoloration.",
            ],
            "te": [
                "వరిలో 80-85% వెన్నులు బంగారు రంగులోకి మారి గింజ గట్టిపడినప్పుడు కోయండి.",
                "పత్తిలో మంచు ఆరిన తర్వాత పూర్తిగా పగిలిన కాయలను శుభ్రంగా ఏరండి.",
                "వర్షం పడిన వెంటనే కోయడం వల్ల బూజు వచ్చే ప్రమాదం ఉంది కాబట్టి ఆగిన తర్వాత కోయండి.",
            ],
            "hi": [
                "धान की कटाई तब करें जब लगभग 80–85% बालियां सुनहरी पीली हो जाएं और दाने सख्त हों।",
                "कपास की चुनाई ओस सूखने के बाद पूरी तरह खिले सूखे टिंडों से करें ताकि रेशे की गुणवत्ता बनी रहे।",
                "बारिश के तुरंत बाद कटाई से बचें ताकि फफूंद और दाग न लगें।",
            ],
        },
        "crops_applicable": ["Paddy", "Cotton", "Wheat", "Chilli"],
    },
    {
        "id": "post_harvest_01",
        "category": "post_harvest",
        "category_label": {"en": "Post-Harvest Practices", "te": "కోత తర్వాత నిల్వ", "hi": "कटाई के बाद भंडारण"},
        "title": {
            "en": "Safe Drying, Grading & Moisture-Proof Storage",
            "te": "సురక్షిత ఆరబెట్టడం, గ్రేడింగ్ & నిల్వ పద్ధతులు",
            "hi": "सुरक्षित सुखाई, ग्रेडिंग और नमी-रहित भंडारण",
        },
        "summary": {
            "en": "Proper drying to safe moisture levels prevents aflatoxin, mold, and storage insect losses, helping fetch better mandi prices.",
            "te": "సరైన తేమ శాతం వచ్చే వరకు ఆరబెట్టి గ్రేడింగ్ చేయడం వల్ల బూజు రాకుండా మండిలో మంచి ధర లభిస్తుంది.",
            "hi": "सुरक्षित नमी स्तर तक सुखाने और ग्रेडिंग करने से फफूंद व कीट नुकसान रुकता है और मंडी में अच्छा भाव मिलता है।",
        },
        "key_steps": {
            "en": [
                "Sun-dry grains on clean tarpaulin sheets rather than bare soil to keep produce clean.",
                "Bring cereal grain moisture down to 12% or below before bagging.",
                "Clean and grade produce by size/color before bringing to Mandi; store bags on wooden pallets away from damp walls.",
            ],
            "te": [
                "మట్టిపై కాకుండా శుభ్రమైన టార్పాలిన్ పట్టాలపై పంటను ఆరబెట్టండి.",
                "ధాన్యం బస్తాలలో నింపే ముందు తేమ 12% లేదా అంతకంటే తక్కువగా ఉండేలా చూడండి.",
                "మండికి తీసుకెళ్లే ముందు గ్రేడింగ్ చేయండి మరియు చెక్క పల్లెట్లపై తడి గోడలకు దూరంగా నిల్వ చేయండి.",
            ],
            "hi": [
                "फसल को मिट्टी पर सुखाने के बजाय साफ तिरपाल पर धूप में सुखाएं।",
                "भंडारण से पहले अनाज की नमी 12% या उससे कम तक सुखाएं।",
                "मंडी ले जाने से पहले साफ-सफाई और ग्रेडिंग करें तथा बोरियों को नमी वाली दीवारों से दूर लकड़ी के तख्तों पर रखें।",
            ],
        },
        "crops_applicable": ["Paddy", "Wheat", "Maize", "Chilli", "Pulses"],
    },
]


def list_knowledge_articles(
    category: Optional[str] = None,
    query: Optional[str] = None,
    language_code: str = "en",
) -> list[dict]:
    lang = get_language_spec(language_code).code
    if lang not in ("en", "te", "hi"):
        lang = "en"

    localized = []
    for raw in KNOWLEDGE_ARTICLES:
        art = {
            "id": raw["id"],
            "category": raw["category"],
            "category_label": raw["category_label"].get(lang, raw["category_label"]["en"]),
            "title": raw["title"].get(lang, raw["title"]["en"]),
            "summary": raw["summary"].get(lang, raw["summary"]["en"]),
            "key_steps": raw["key_steps"].get(lang, raw["key_steps"]["en"]),
            "crops_applicable": raw["crops_applicable"],
            "language_code": lang,
            "source": raw.get("source", "ICAR / State Agricultural University & KVK Extension Guidelines"),
            "source_url": raw.get("source_url", "https://icar.org.in/"),
            "data_classification": "VERIFIED OFFLINE KNOWLEDGE",
            "updated_at": raw.get("updated_at", "2026-11-01"),
        }
        localized.append((raw, art))

    if category and category.lower() != "all":
        cat_l = category.strip().lower()
        localized = [(r, a) for r, a in localized if r["category"] == cat_l]

    if query and query.strip():
        q = query.strip().lower()
        localized = [
            (r, a)
            for r, a in localized
            if q in a["title"].lower()
            or q in a["summary"].lower()
            or q in a["category_label"].lower()
            or q in r["title"]["en"].lower()
            or q in r["summary"]["en"].lower()
            or any(q in s.lower() for s in a["key_steps"])
            or any(q in c.lower() for c in a["crops_applicable"])
        ]

    return [a for _, a in localized]
