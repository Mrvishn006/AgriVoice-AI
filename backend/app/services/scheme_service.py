from typing import Optional

VERIFIED_SCHEMES = [
    {
        "id": "pm_kisan",
        "name": "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
        "short_name": "PM-KISAN",
        "ministry_or_state": "Ministry of Agriculture & Farmers Welfare, Govt. of India",
        "category": "Income Support",
        "summary": "Provides ₹6,000 per year in three equal four-monthly installments of ₹2,000 directly into eligible landholding farmers' bank accounts.",
        "eligibility": [
            "Cultivable landholding farmer families as per state land records.",
            "Aadhaar-linked active bank account with e-KYC completed.",
        ],
        "benefits": [
            "₹6,000 annual direct benefit transfer (DBT) in 3 installments of ₹2,000.",
        ],
        "required_documents": [
            "Aadhaar Card",
            "Land ownership records (RoR / Pattadar Passbook)",
            "Bank passbook (Aadhaar-seeded)",
            "Mobile number for e-KYC OTP",
        ],
        "application_steps": [
            "Visit the official PM-KISAN portal (pmkisan.gov.in) or nearest Common Service Centre (CSC).",
            "Select 'New Farmer Registration' and enter Aadhaar & state details.",
            "Upload land record details and complete mandatory e-KYC.",
        ],
        "official_url": "https://pmkisan.gov.in/",
        "last_verified": "2026-11-01",
    },
    {
        "id": "pmfby",
        "name": "Pradhan Mantri Fasal Bima Yojana (PMFBY)",
        "short_name": "PMFBY Crop Insurance",
        "ministry_or_state": "Ministry of Agriculture & Farmers Welfare, Govt. of India",
        "category": "Crop Insurance",
        "summary": "Comprehensive crop insurance covering yield losses due to non-preventable natural risks from pre-sowing to post-harvest.",
        "eligibility": [
            "All farmers growing notified crops in notified areas, including sharecroppers and tenant farmers.",
        ],
        "benefits": [
            "Low farmer premium cap: 2% for Kharif, 1.5% for Rabi, and 5% for annual commercial/horticultural crops.",
            "Remaining premium is subsidized by Central and State Governments.",
        ],
        "required_documents": [
            "Aadhaar Card",
            "Bank account details",
            "Land record / lease agreement",
            "Sowing certificate",
        ],
        "application_steps": [
            "Apply before the seasonal cut-off date via pmfby.gov.in, your bank branch, or CSC.",
            "Ensure crop and survey number details are entered accurately.",
            "Report localized crop damage within 72 hours via the Crop Insurance app or helpline.",
        ],
        "official_url": "https://pmfby.gov.in/",
        "last_verified": "2026-11-01",
    },
    {
        "id": "kcc",
        "name": "Kisan Credit Card (KCC)",
        "short_name": "KCC",
        "ministry_or_state": "Ministry of Agriculture & Ministry of Finance, Govt. of India",
        "category": "Credit & Interest Subvention",
        "summary": "Timely short-term credit for seeds, fertilizers, cultivation expenses, and allied activities at subsidized interest rates.",
        "eligibility": [
            "Owner cultivators, tenant farmers, oral lessees, sharecroppers, and SHGs/JLGs.",
            "Also extended to animal husbandry and fisheries farmers.",
        ],
        "benefits": [
            "Revolving credit limit based on crop scale of finance.",
            "Interest subvention making effective interest rate as low as 4% per annum for prompt repayment (up to ₹3 lakh).",
        ],
        "required_documents": [
            "Application form & passport photos",
            "Aadhaar / Voter ID / PAN",
            "Land holding / cultivation proof",
        ],
        "application_steps": [
            "Approach your nearest Cooperative Bank, Regional Rural Bank (RRB), or Commercial Bank, or apply via JanSamarth / PM-KISAN KCC.",
            "Submit KYC and land/crop details for limit assessment.",
        ],
        "official_url": "https://www.myscheme.gov.in/schemes/kcc",
        "last_verified": "2026-11-01",
    },
    {
        "id": "soil_health_card",
        "name": "Soil Health Card (SHC) Scheme",
        "short_name": "Soil Health Card",
        "ministry_or_state": "Department of Agriculture & Farmers Welfare, Govt. of India",
        "category": "Soil & Fertilizer",
        "summary": "Provides field-specific soil nutrient status (12 parameters) and crop-wise fertilizer recommendations to cut unnecessary input cost.",
        "eligibility": ["All farmers across India."],
        "benefits": [
            "Soil testing across macro/micro nutrients and pH/EC.",
            "Personalized fertilizer & organic amendment recommendations.",
        ],
        "required_documents": ["Aadhaar Card", "Land survey / plot details", "Mobile number"],
        "application_steps": [
            "Contact your village agriculture extension worker or local Krishi Vigyan Kendra (KVK) for soil sample collection.",
            "Download your Soil Health Card online from soilhealth.dac.gov.in.",
        ],
        "official_url": "https://soilhealth.dac.gov.in/",
        "last_verified": "2026-11-01",
    },
    {
        "id": "pmksy_pdmc",
        "name": "Pradhan Mantri Krishi Sinchayee Yojana – Per Drop More Crop",
        "short_name": "PMKSY Micro-Irrigation",
        "ministry_or_state": "Department of Agriculture & Farmers Welfare, Govt. of India",
        "category": "Irrigation Subsidy",
        "summary": "Financial assistance to farmers for installing drip and sprinkler micro-irrigation systems to save water and boost yield.",
        "eligibility": [
            "Farmers with cultivable land and an assured water source (borewell, well, pond, or canal).",
        ],
        "benefits": [
            "Substantial subsidy (varies by state and small/marginal vs other farmer category) on drip and sprinkler installations.",
        ],
        "required_documents": [
            "Aadhaar Card",
            "Land ownership document",
            "Bank passbook",
            "Water source proof & quotation from empaneled vendor",
        ],
        "application_steps": [
            "Apply through your State Horticulture / Micro-Irrigation portal or District Agriculture Office.",
            "Install system only after work-order approval and complete geo-tagged verification.",
        ],
        "official_url": "https://pmksy.gov.in/",
        "last_verified": "2026-11-01",
    },
    {
        "id": "enam",
        "name": "National Agriculture Market (e-NAM)",
        "short_name": "e-NAM",
        "ministry_or_state": "Small Farmers' Agribusiness Consortium (SFAC), Govt. of India",
        "category": "Market Access",
        "summary": "Pan-India electronic trading portal connecting existing APMC mandis for transparent price discovery and online payment.",
        "eligibility": ["Farmers bringing produce to e-NAM integrated APMC mandis."],
        "benefits": [
            "Transparent auction bidding across multiple buyers.",
            "Quality assaying and direct online settlement to farmer bank account.",
        ],
        "required_documents": ["Aadhaar / ID Proof", "Bank Account & IFSC", "Mobile number"],
        "application_steps": [
            "Register at enam.gov.in or at the e-NAM helpdesk inside an integrated APMC mandi.",
            "Get lot number and quality assaying at the mandi gate before e-bidding.",
        ],
        "official_url": "https://www.enam.gov.in/",
        "last_verified": "2026-11-01",
    },
]


def list_schemes(category: Optional[str] = None, query: Optional[str] = None) -> list[dict]:
    items = VERIFIED_SCHEMES
    if category and category.lower() != "all":
        cat_l = category.strip().lower()
        items = [s for s in items if cat_l in s["category"].lower()]
    if query and query.strip():
        q = query.strip().lower()
        items = [
            s
            for s in items
            if q in s["name"].lower()
            or q in s["short_name"].lower()
            or q in s["summary"].lower()
            or q in s["category"].lower()
        ]
    return [
        {
            **s,
            "source_url": s.get("source_url", s["official_url"]),
            "verification_status": s.get(
                "verification_status",
                "VERIFIED OFFLINE KNOWLEDGE (Static official portal reference; verify live deadlines on official .gov.in URL)",
            ),
        }
        for s in items
    ]
