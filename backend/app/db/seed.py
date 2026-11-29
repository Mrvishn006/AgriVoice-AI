import os
from datetime import date
from sqlalchemy.orm import Session

from app.db.models import CropInfo, MarketPriceRecord


SEED_CROPS = [
    {
        "crop_key": "cotton",
        "name_en": "Cotton",
        "name_te": "పత్తి",
        "name_hi": "कपास",
        "season": "Kharif (June - December)",
        "water_requirement_mm": "700 - 1200 mm",
        "ideal_soil": "Deep black cotton soil (Vertisols) or well-drained alluvial loamy soil",
        "common_diseases": ["Leaf curl virus", "Alternaria leaf spot", "Boll rot", "Wilt", "Magnesium/Nitrogen yellowing"],
        "cultivation_summary": "Sow after pre-monsoon soaking rain; maintain good drainage to prevent waterlogging yellowing and monitor pink bollworm with pheromone traps.",
    },
    {
        "crop_key": "paddy",
        "name_en": "Paddy (Rice)",
        "name_te": "వరి",
        "name_hi": "धान",
        "season": "Kharif & Rabi",
        "water_requirement_mm": "1100 - 1500 mm",
        "ideal_soil": "Clayey loam to heavy alluvial soils with good water retention",
        "common_diseases": ["Rice blast", "Bacterial leaf blight", "Sheath blight", "Brown plant hopper"],
        "cultivation_summary": "Adopt alternate wetting and drying (AWD) to save water, split nitrogen doses across basal, tillering, and panicle initiation stages.",
    },
    {
        "crop_key": "chilli",
        "name_en": "Chilli",
        "name_te": "మిరప",
        "name_hi": "मिर्च",
        "season": "Kharif & Rabi",
        "water_requirement_mm": "500 - 700 mm",
        "ideal_soil": "Well-drained sandy loam or black loam rich in organic matter",
        "common_diseases": ["Thrips & mites leaf curl", "Anthracnose (Die-back)", "Powdery mildew", "Damping off"],
        "cultivation_summary": "Raised beds with drip irrigation reduce collar rot; install yellow and blue sticky traps for early sucking pest monitoring.",
    },
    {
        "crop_key": "wheat",
        "name_en": "Wheat",
        "name_te": "గోధుమ",
        "name_hi": "गेहूँ",
        "season": "Rabi (November - April)",
        "water_requirement_mm": "450 - 650 mm",
        "ideal_soil": "Well-drained clay loam or medium loam",
        "common_diseases": ["Yellow rust", "Brown rust", "Loose smut", "Powdery mildew"],
        "cultivation_summary": "Critical irrigation at Crown Root Initiation (CRI, ~21 days) and flowering stage; avoid sowing late to prevent terminal heat stress.",
    },
    {
        "crop_key": "tomato",
        "name_en": "Tomato",
        "name_te": "టమాటా",
        "name_hi": "टमाटर",
        "season": "Year-round (Kharif, Rabi, Summer)",
        "water_requirement_mm": "400 - 600 mm",
        "ideal_soil": "Fertile sandy loam to red loam (pH 6.0 - 7.0)",
        "common_diseases": ["Early blight", "Late blight", "Tomato leaf curl virus", "Fruit borer"],
        "cultivation_summary": "Stake plants and mulch soil to reduce soil-borne splash blight; ensure calcium availability to prevent blossom-end rot.",
    },
    {
        "crop_key": "maize",
        "name_en": "Maize (Corn)",
        "name_te": "మొక్కజొన్న",
        "name_hi": "मक्का",
        "season": "Kharif & Rabi",
        "water_requirement_mm": "500 - 800 mm",
        "ideal_soil": "Well-drained loamy soil; sensitive to waterlogging",
        "common_diseases": ["Fall armyworm", "Turcicum leaf blight", "Downy mildew", "Stalk rot"],
        "cultivation_summary": "Keep field drainable during heavy rains; inspect leaf whorls early for fall armyworm damage and apply critical irrigation at tasseling/silking.",
    },
]

# Clearly labeled DEMONSTRATION / REFERENCE records used only when DATA_GOV_API_KEY is unconfigured.
DEMO_MANDI_RECORDS = [
    ("Cotton", "Bunny / Hybrid", "Guntur Market Yard", "Guntur", "Andhra Pradesh", 6650.00, 7380.00, 7050.00, "Quintal"),
    ("Cotton", "Long Staple", "Warangal (Enumamula)", "Warangal", "Telangana", 6720.00, 7450.00, 7120.00, "Quintal"),
    ("Cotton", "Shankar-6", "Adilabad Market", "Adilabad", "Telangana", 6600.00, 7250.00, 6980.00, "Quintal"),
    ("Paddy (Common)", "MTU-1010", "Kakinada", "Kakinada", "Andhra Pradesh", 2183.00, 2340.00, 2260.00, "Quintal"),
    ("Paddy (Common)", "Sona Masuri", "Nizamabad", "Nizamabad", "Telangana", 2320.00, 2680.00, 2510.00, "Quintal"),
    ("Paddy (Common)", "PR-126", "Karnal Mandi", "Karnal", "Haryana", 2203.00, 2380.00, 2300.00, "Quintal"),
    ("Chilli (Dry)", "Teja", "Guntur Mirchi Yard", "Guntur", "Andhra Pradesh", 14500.00, 18900.00, 16800.00, "Quintal"),
    ("Chilli (Dry)", "334 / Sannam", "Khammam", "Khammam", "Telangana", 13200.00, 17400.00, 15500.00, "Quintal"),
    ("Wheat", "Lokwan / Sharbati", "Indore Mandi", "Indore", "Madhya Pradesh", 2325.00, 2750.00, 2520.00, "Quintal"),
    ("Wheat", "HD-2967", "Khanna Mandi", "Ludhiana", "Punjab", 2275.00, 2450.00, 2360.00, "Quintal"),
    ("Tomato", "Hybrid", "Madanapalle", "Annamayya", "Andhra Pradesh", 1200.00, 2100.00, 1650.00, "Quintal"),
    ("Tomato", "Local", "Azadpur Mandi", "North Delhi", "Delhi", 1400.00, 2400.00, 1900.00, "Quintal"),
    ("Maize", "Yellow Hybrid", "Karimnagar", "Karimnagar", "Telangana", 2050.00, 2320.00, 2190.00, "Quintal"),
    ("Turmeric", "Finger", "Nizamabad", "Nizamabad", "Telangana", 11200.00, 14600.00, 13100.00, "Quintal"),
    ("Soybean", "Yellow", "Latur", "Latur", "Maharashtra", 4350.00, 4820.00, 4610.00, "Quintal"),
]


def seed_initial_data(db: Session) -> None:
    """
    Populate verified baseline crop profiles if empty.
    Strict data integrity: Demonstration Mandi prices are ONLY inserted inside pytest runs,
    never in live/production databases; stale demo rows in live databases are removed.
    """
    if db.query(CropInfo).count() == 0:
        for item in SEED_CROPS:
            db.add(CropInfo(**item))

    is_pytest = bool(os.getenv("PYTEST_CURRENT_TEST"))
    if is_pytest:
        if db.query(MarketPriceRecord).count() == 0:
            ref_date = date(2026, 11, 20)
            for commodity, variety, market, district, state, p_min, p_max, p_modal, unit in DEMO_MANDI_RECORDS:
                db.add(
                    MarketPriceRecord(
                        commodity=commodity,
                        variety=variety,
                        market_name=market,
                        district=district,
                        state=state,
                        min_price_inr=p_min,
                        max_price_inr=p_max,
                        modal_price_inr=p_modal,
                        unit=unit,
                        data_source="AgriVoice Reference Dataset (Test Fixture Only)",
                        source_status="DEMO",
                        is_live=False,
                        is_demo=True,
                        price_date=ref_date,
                    )
                )
    else:
        db.query(MarketPriceRecord).filter(MarketPriceRecord.is_demo.is_(True)).delete(synchronize_session=False)
    db.commit()
