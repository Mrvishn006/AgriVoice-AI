package com.agrivoice.ai.ml

import com.agrivoice.ai.data.remote.AssistantAskResponseDto
import com.agrivoice.ai.data.remote.GovernmentSchemeDto
import com.agrivoice.ai.data.remote.IrrigationAdviceRequestDto
import com.agrivoice.ai.data.remote.IrrigationAdviceResponseDto
import com.agrivoice.ai.data.remote.KnowledgeArticleDto
import com.agrivoice.ai.data.remote.WeatherResponseDto

object OfflineAgronomyEngine {

    fun isSimpleGreeting(text: String): Boolean {
        val clean = text.trim().lowercase().trim('!', '.', '?', ',')
        return clean in setOf(
            "hi", "hii", "hello", "helo", "hey", "namaste", "namaskaram",
            "good morning", "good evening", "నమస్కారం", "హలో", "హాయ్", "नमस्ते", "नमस्कार", "हेलो"
        )
    }

    fun answerOffline(
        question: String,
        languageCode: String,
        sessionId: String,
        cropContext: Map<String, Any>? = null
    ): AssistantAskResponseDto? {
        val lang = languageCode.lowercase()
        val bcp = when (lang) {
            "te" -> "te-IN"
            "hi" -> "hi-IN"
            else -> "en-IN"
        }

        // 1) Grounded follow-up on Crop Doctor scan context works completely offline
        if (cropContext != null && cropContext.isNotEmpty()) {
            return answerCropFollowUp(question.lowercase(), lang, bcp, sessionId, cropContext)
        }

        val q = question.lowercase()
        if (isSimpleGreeting(question)) {
            val (ans, followUps) = when (lang) {
                "te" -> "నమస్కారం! నేను అగ్రివాయిస్ AI. ఇంటర్నెట్ లేకపోయినా ఆకు స్కాన్, వరి/పత్తి ప్రాథమిక సూచనలు, మరియు సేవ్ చేసిన ధరలు చూపుతాను." to
                    listOf("వరి పంటకు ఎంత నీరు అవసరం?", "పత్తి ఆకులు పసుపు రంగులోకి మారాయి")
                "hi" -> "नमस्कार! मैं एग्रीवॉइस AI हूँ। बिना इंटरनेट के भी आप फसल रोग स्कैन, धान/कपास सलाह और सेव मंडी/मौसम जानकारी देख सकते हैं।" to
                    listOf("धान की फसल को कितना पानी चाहिए?", "कपास के पत्ते पीले हो रहे हैं")
                else -> "Namaskaram! I am AgriVoice AI. Even offline, you can scan crop leaves with ONNX AI, check cached mandi/weather, and get core agronomy guidance." to
                    listOf("How much water does paddy need?", "Cotton lower leaves are turning yellow")
            }
            return AssistantAskResponseDto(
                sessionId = sessionId,
                languageCode = lang,
                bcp47Locale = bcp,
                answerText = ans,
                intent = "general",
                followUpQuestions = followUps,
                confidenceNote = "Offline local agronomy assistant (connect to AgriVoice server for full cloud features).",
                providerUsed = "offline_agronomy_engine",
                isLiveAi = false,
                createdAt = ""
            )
        }

        // 2) Core Indian farming offline agronomy guidance
        if (listOf("paddy", "rice", "వరి", "धान").any { q.contains(it) } &&
            listOf("water", "irrigat", "నీరు", "पानी", "सिंचाई").any { q.contains(it) }
        ) {
            val ans = when (lang) {
                "te" -> "వరి పంటకు నాట్లు వేసిన తర్వాత పొలంలో 2-5 సెం.మీ. నీటి నిల్వ సరిపోతుంది. పిలకలు మరియు కంకి దశల్లో నీటి ఎద్దడి లేకుండా చూసి, కోతకు 10-15 రోజుల ముందు నీరు ఆపండి."
                "hi" -> "धान में रोपाई के बाद 2–5 सेमी पानी बनाए रखें। कल्ले और बाली की अवस्था में नमी बनाए रखें और कटाई से 10–15 दिन पहले सिंचाई बंद करें।"
                else -> "Keep 2–5 cm standing water during active paddy tillering and panicle initiation, drain excess water to prevent rot, and stop irrigation 10–15 days before harvest."
            }
            return AssistantAskResponseDto(
                sessionId = sessionId,
                languageCode = lang,
                bcp47Locale = bcp,
                answerText = ans,
                intent = "irrigation",
                followUpQuestions = listOf("Use Irrigation Advisor for soil & weather-adjusted timing."),
                confidenceNote = "Offline ICAR extension water-management reference (no internet required).",
                providerUsed = "offline_agronomy_engine",
                isLiveAi = false,
                createdAt = ""
            )
        }

        if (listOf("yellow", "పసుపు", "पील", "nitrogen", "urea", "spot", "మచ్చ").any { q.contains(it) }) {
            val ans = when (lang) {
                "te" -> "ఆకులు పసుపు రంగులోకి మారడం నీటి నిల్వ, నత్రజని లోపం లేదా రసం పీల్చే పురుగుల వల్ల కావచ్చు. ఆకుల అడుగు భాగాన్ని పరీక్షించి, స్పష్టమైన పగటి వెలుతురులో Crop Doctor ఫోటో తీసి స్థానిక KVK సలహా తీసుకోండి."
                "hi" -> "पत्तियों का पीला पड़ना जलभराव, नाइट्रोजन की कमी या रस चूसक कीटों के कारण हो सकता है। पत्तियों के निचले हिस्से को देखें और दिन की रोशनी में Crop Doctor से स्कैन करें।"
                else -> "Leaf yellowing commonly arises from waterlogging/drainage stress, nitrogen deficiency (older lower leaves first), or sucking pests under leaves. Check soil drainage and leaf undersides, and use Crop Doctor in daylight or consult KVK."
            }
            return AssistantAskResponseDto(
                sessionId = sessionId,
                languageCode = lang,
                bcp47Locale = bcp,
                answerText = ans,
                intent = "crop_health",
                followUpQuestions = listOf(
                    "Are yellow leaves mostly lower/older or upper/young?",
                    "Is water standing near the roots?"
                ),
                confidenceNote = "Offline ICAR triage guidance; never spray unverified dosages without KVK confirmation.",
                providerUsed = "offline_agronomy_engine",
                isLiveAi = false,
                createdAt = ""
            )
        }

        return null
    }

    private fun answerCropFollowUp(
        q: String,
        lang: String,
        bcp: String,
        sessionId: String,
        cropCtx: Map<String, Any>
    ): AssistantAskResponseDto {
        val cropName = (cropCtx["crop_type"] as? String).orEmpty().ifBlank { "Crop" }
        val conf = (cropCtx["confidence_level"] as? String).orEmpty().ifBlank { "preliminary" }
        val steps = (cropCtx["safe_next_steps"] as? List<*>)?.mapNotNull { it?.toString() }.orEmpty()
        val prev = (cropCtx["prevention_guidance"] as? List<*>)?.mapNotNull { it?.toString() }.orEmpty()
        val causes = (cropCtx["possible_causes"] as? List<*>)
            ?.mapNotNull { (it as? Map<*, *>)?.get("name")?.toString() }
            .orEmpty()
        val leadCause = causes.firstOrNull() ?: "preliminary foliar stress pattern"

        val ans = when {
            listOf("prevent", "again", "future", "నివారణ", "మళ్ళీ", "रोक", "बचाव").any { q.contains(it) } -> {
                val pts = prev.take(3).joinToString("; ").ifBlank { "Use certified seed, proper drainage, and sticky traps." }
                when (lang) {
                    "te" -> "$cropName పంటలో మళ్లీ రాకుండా: $pts"
                    "hi" -> "$cropName में दोबारा बचाव के लिए: $pts"
                    else -> "To help prevent this issue in $cropName: $pts"
                }
            }
            listOf("do now", "next", "treat", "spray", "ఏం చేయ", "చర్య", "क्या कर", "उपचार").any { q.contains(it) } -> {
                val pts = steps.take(3).joinToString("; ").ifBlank { "Inspect field leaves in daylight and consult your nearest KVK." }
                when (lang) {
                    "te" -> "$cropName కోసం తక్షణ సురక్షిత చర్యలు ($conf నమ్మకం): $pts"
                    "hi" -> "$cropName के लिए सुरक्षित अगले कदम ($conf स्तर): $pts"
                    else -> "Safe next steps for $cropName ($conf confidence): $pts"
                }
            }
            else -> when (lang) {
                "te" -> "మీ $cropName ఆఫ్‌లైన్ విశ్లేషణ ($conf నమ్మకం): $leadCause. నిర్ధారణకు పొలంలో ఆకుల అడుగు భాగం మరియు నీటి నిల్వ పరిశీలించండి."
                "hi" -> "आपकी $cropName ऑफ़लाइन जांच ($conf स्तर): $leadCause। पक्की पुष्टि के लिए पत्तियों के नीचे और जल निकासी देखें।"
                else -> "From your $cropName scan ($conf confidence), leading possibility is: $leadCause. Confirm in field daylight and consult your local KVK before spraying."
            }
        }
        return AssistantAskResponseDto(
            sessionId = sessionId,
            languageCode = lang,
            bcp47Locale = bcp,
            answerText = ans,
            intent = "crop_health",
            followUpQuestions = listOf("What should I do now?", "Can I prevent this from happening again?"),
            confidenceNote = "Offline Crop Doctor consultation grounded in local scan results (no server required).",
            providerUsed = "offline_crop_consultation",
            isLiveAi = false,
            createdAt = ""
        )
    }

    fun calculateIrrigationOffline(
        req: IrrigationAdviceRequestDto,
        cachedWeather: WeatherResponseDto?
    ): IrrigationAdviceResponseDto {
        val missing = mutableListOf<String>()
        if (req.crop.isBlank()) missing.add("crop")
        if (req.soilType.isBlank()) missing.add("soil_type")
        if (req.irrigationMethod.isBlank()) missing.add("irrigation_method")
        if (missing.isNotEmpty()) {
            return IrrigationAdviceResponseDto(
                recommendation = "Please provide missing details before planning irrigation: ${missing.joinToString(", ")}.",
                actionStatus = "insufficient_info",
                nextWindow = "Fill crop, soil type, and irrigation method.",
                estimatedWaterNote = "Estimated calculation requires crop, soil, and irrigation method.",
                reasons = listOf("Soil moisture holding capacity and irrigation method determine safe watering frequency."),
                waterSavingTips = listOf("Check topsoil moisture at 10 cm depth by hand before running pump."),
                sufficientInfo = false,
                missingFields = missing
            )
        }

        val soilLow = req.soilType.lowercase()
        val interval = when {
            soilLow.contains("black") || soilLow.contains("clay") -> "Every 6–8 days"
            soilLow.contains("sand") || soilLow.contains("red") -> "Every 3–4 days (lighter cycles)"
            else -> "Every 4–6 days"
        }
        val methodNote = when {
            req.irrigationMethod.contains("drip", ignoreCase = true) ->
                "Run drip for 45–60 min in early morning; cut evaporation loss vs flood."
            req.irrigationMethod.contains("sprinkler", ignoreCase = true) ->
                "Irrigate early morning/evening in calm wind to prevent drift."
            else ->
                "Use alternate-furrow irrigation and drain excess standing water (except paddy)."
        }

        val rain48 = cachedWeather?.forecast?.take(2)?.sumOf { it.rainMm.toDouble() } ?: 0.0
        val tempC = cachedWeather?.temperatureC ?: 30f
        val reasons = mutableListOf<String>()
        if (cachedWeather != null) {
            reasons.add("Calculated offline using last cached weather for ${cachedWeather.locationName}: ${cachedWeather.temperatureC}°C, expected 48h rain ${"%.1f".format(rain48)} mm (cached ${cachedWeather.lastUpdated.take(16)}).")
        } else {
            reasons.add("Estimated offline calculation (no cached local weather saved yet): relies on soil texture, irrigation method, and crop growth stage.")
        }
        reasons.add("Soil (${req.soilType}) standard schedule: $interval.")

        val delayForRain = rain48 >= 15.0 || (cachedWeather?.rainfallMm ?: 0f) >= 8f
        val (status, nextWin, rec) = when {
            delayForRain -> Triple(
                "delay_rain_expected",
                "Delay 48–72 hours; recheck soil moisture after rain",
                "Estimated Offline Advice: Delay irrigation for ${req.crop}. Cached forecast shows significant rain (${"%.1f".format(rain48)} mm)."
            )
            tempC >= 36f -> Triple(
                "irrigate_today",
                "Irrigate early morning (5:30–8:30 AM) or evening",
                "Estimated Offline Advice: ${req.crop} (${req.growthStage}) faces warm conditions (${tempC}°C). Plan irrigation $interval."
            )
            else -> Triple(
                "monitor",
                interval,
                "Estimated Offline Advice: Check moisture 3–4 inches deep for ${req.crop} (${req.growthStage}); schedule $interval via ${req.irrigationMethod}."
            )
        }

        return IrrigationAdviceResponseDto(
            recommendation = rec,
            actionStatus = status,
            nextWindow = nextWin,
            estimatedWaterNote = methodNote,
            reasons = reasons,
            waterSavingTips = listOf(
                "Water between 5:30–9:00 AM to reduce evaporation.",
                "Mulch crop rows with dry straw residues to conserve soil moisture."
            ),
            sufficientInfo = true,
            missingFields = emptyList()
        )
    }

    fun bundledKnowledgeBaseline(languageCode: String): List<KnowledgeArticleDto> = listOf(
        KnowledgeArticleDto(
            id = "offline_soil_drainage",
            category = "soil_preparation",
            categoryLabel = "Soil Prep",
            title = if (languageCode == "te") "వానకాలం పంటల్లో మురుగునీటి పారుదల" else "Field Drainage & Root Oxygen Protection",
            summary = "Standing water in black cotton or clayey soils causes yellow lower leaves within 48 hours.",
            keySteps = listOf(
                "Open shallow drainage channels across low-lying field patches before heavy rain.",
                "Avoid urea top-dressing while roots sit in waterlogged mud."
            ),
            cropsApplicable = listOf("Cotton", "Chilli", "Maize (Corn)"),
            languageCode = languageCode,
            source = "Bundled Offline Reference (ICAR / KVK)",
            updatedAt = "2026-11-01"
        ),
        KnowledgeArticleDto(
            id = "offline_ipm_scouting",
            category = "pest_prevention",
            categoryLabel = "Pest Prevention",
            title = if (languageCode == "te") "సమగ్ర సస్యరక్షణ (IPM) పర్యవేక్షణ" else "Integrated Pest Monitoring (Yellow & Blue Traps)",
            summary = "Monitor whiteflies, thrips, and aphids before economic threshold damage occurs.",
            keySteps = listOf(
                "Place 10–12 yellow sticky traps per acre for whiteflies/aphids and blue traps for thrips.",
                "Inspect leaf undersides twice a week; confirm chemical doses at your KVK."
            ),
            cropsApplicable = listOf("Chilli", "Cotton", "Tomato"),
            languageCode = languageCode,
            source = "Bundled Offline Reference (ICAR / KVK)",
            updatedAt = "2026-11-01"
        ),
        KnowledgeArticleDto(
            id = "offline_seed_treatment",
            category = "seed_selection",
            categoryLabel = "Seed Selection",
            title = "Certified Seed & Nursery Hygiene",
            summary = "Reduces seed-borne blight and wilt incidence during early establishment.",
            keySteps = listOf(
                "Always buy tagged certified seed with lot number and bill.",
                "Remove infected lower leaves away from healthy nursery beds."
            ),
            cropsApplicable = listOf("Paddy (Rice)", "Tomato", "Chilli"),
            languageCode = languageCode,
            source = "Bundled Offline Reference (ICAR / KVK)",
            updatedAt = "2026-11-01"
        )
    )

    fun bundledSchemesBaseline(): List<GovernmentSchemeDto> = listOf(
        GovernmentSchemeDto(
            id = "pm_kisan_offline",
            name = "PM-KISAN Samman Nidhi",
            shortName = "PM-KISAN",
            ministryOrState = "Ministry of Agriculture & Farmers Welfare (Govt. of India)",
            category = "Income Support",
            summary = "Income support benefit transferred directly to eligible landholding farmer bank accounts.",
            eligibility = listOf("Cultivable landholding farmer families as verified in State land records"),
            benefits = listOf("Direct Benefit Transfer (DBT) instalments via Aadhaar-seeded bank account"),
            requiredDocuments = listOf("Aadhaar card", "Land record / Pattadar passbook", "Bank account details"),
            applicationSteps = listOf("Complete e-KYC and verify land records via CSC or official portal."),
            officialUrl = "https://pmkisan.gov.in/",
            lastVerified = "2026-11-01 (Bundled Offline Summary)"
        ),
        GovernmentSchemeDto(
            id = "pmfby_offline",
            name = "Pradhan Mantri Fasal Bima Yojana",
            shortName = "PMFBY",
            ministryOrState = "Ministry of Agriculture & Farmers Welfare (Govt. of India)",
            category = "Crop Insurance",
            summary = "Subsidized crop insurance covering natural calamities, pests, and post-harvest losses.",
            eligibility = listOf("All loanee and non-loanee farmers cultivating notified crops in notified areas"),
            benefits = listOf("Capped farmer premium share with yield-loss compensation"),
            requiredDocuments = listOf("Aadhaar card", "Land RoR / lease proof", "Sowing declaration", "Bank passbook"),
            applicationSteps = listOf("Enroll before seasonal cut-off date through bank branch, CSC, or PMFBY portal."),
            officialUrl = "https://pmfby.gov.in/",
            lastVerified = "2026-11-01 (Bundled Offline Summary)"
        ),
        GovernmentSchemeDto(
            id = "enam_offline",
            name = "National Agriculture Market (e-NAM)",
            shortName = "e-NAM",
            ministryOrState = "SFAC / Ministry of Agriculture",
            category = "Market Access",
            summary = "Pan-India electronic trading portal connecting APMC mandis for transparent price discovery.",
            eligibility = listOf("Registered farmers selling agricultural produce through participating APMCs"),
            benefits = listOf("Transparent assaying and competitive online bidding across mandis"),
            requiredDocuments = listOf("Aadhaar / ID", "Bank account", "Mandi farmer registration"),
            applicationSteps = listOf("Register at local APMC mandi e-NAM kiosk or portal."),
            officialUrl = "https://enam.gov.in/",
            lastVerified = "2026-11-01 (Bundled Offline Summary)"
        )
    )
}
