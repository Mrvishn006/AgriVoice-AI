from typing import Any, Optional
from sqlalchemy.orm import Session

from app.providers.languages import get_language_spec
from app.providers.weather_provider import fetch_weather_with_cache


async def compute_irrigation_advice(
    db: Session,
    crop: str,
    soil_type: str,
    irrigation_method: str,
    growth_stage: str,
    location_name: Optional[str],
    latitude: Optional[float],
    longitude: Optional[float],
    language_code: str,
) -> dict[str, Any]:
    """
    Generate explainable smart irrigation advice combining crop water sensitivity,
    soil retention, irrigation method efficiency, and live/cached local weather.
    Explicitly flags insufficient information when required inputs are missing.
    """
    lang = get_language_spec(language_code).code

    missing_fields: list[str] = []
    if not crop or not crop.strip():
        missing_fields.append("crop")
    if not soil_type or not soil_type.strip():
        missing_fields.append("soil_type")
    if not irrigation_method or not irrigation_method.strip():
        missing_fields.append("irrigation_method")

    if missing_fields:
        msg_en = (
            f"More information is needed before recommending irrigation timing. Please provide: {', '.join(missing_fields)}."
        )
        msg_te = (
            f"సరైన నీటిపారుదల సలహా ఇవ్వడానికి దయచేసి ఈ వివరాలు ఇవ్వండి: {', '.join(missing_fields)}."
        )
        msg_hi = (
            f"सटीक सिंचाई सलाह देने के लिए कृपया यह जानकारी भरें: {', '.join(missing_fields)}।"
        )
        rec = msg_te if lang == "te" else msg_hi if lang == "hi" else msg_en
        return {
            "recommendation": rec,
            "action_status": "insufficient_info",
            "next_window": "Provide missing crop, soil type, and irrigation method details.",
            "estimated_water_note": "Cannot estimate irrigation cycle without crop and soil type.",
            "reasons": [
                "Irrigation requirements vary widely across crops, soil water retention, and drip vs flood methods.",
                f"Missing required field(s): {', '.join(missing_fields)}.",
            ],
            "weather_considered": None,
            "water_saving_tips": [
                "Measure soil moisture 10 cm deep by hand before running pumps.",
            ],
            "sufficient_info": False,
            "missing_fields": missing_fields,
        }

    weather_summary: Optional[dict[str, Any]] = None
    rain_today = 0.0
    rain_next_48h = 0.0
    temp_c = 30.0
    humidity = 55.0

    if latitude is not None and longitude is not None:
        try:
            weather_summary = await fetch_weather_with_cache(db, latitude, longitude, location_name)
            rain_today = float(weather_summary.get("rainfall_mm", 0.0))
            forecast = weather_summary.get("forecast", [])
            rain_next_48h = sum(float(d.get("rain_mm", 0.0)) for d in forecast[:2])
            temp_c = float(weather_summary.get("temperature_c", 30.0))
            humidity = float(weather_summary.get("humidity_pct", 55.0))
        except Exception:
            weather_summary = None

    soil_l = soil_type.lower()
    method_l = irrigation_method.lower()
    stage_l = growth_stage.lower()
    crop_l = crop.lower()

    reasons: list[str] = []
    if weather_summary is not None:
        reasons.append(
            f"Local weather shows {temp_c:.1f}°C, {humidity:.0f}% humidity, and {rain_next_48h:.1f} mm expected rain in the next 48 hours ({weather_summary['data_source']})."
        )
    else:
        reasons.append("Live GPS weather was unavailable; advice uses soil retention and crop stage principles.")

    if "clay" in soil_l or "black" in soil_l:
        soil_interval = "Every 6–8 days"
        reasons.append("Black/clay soil holds moisture longer; over-irrigation can cause root oxygen stress and yellowing.")
    elif "sand" in soil_l or "red" in soil_l:
        soil_interval = "Every 3–4 days (lighter, frequent cycles)"
        reasons.append("Sandy/red soil drains faster and holds less water, needing shorter intervals with lower volume per cycle.")
    else:
        soil_interval = "Every 4–6 days"
        reasons.append("Loamy soil has balanced drainage and moisture retention.")

    if "drip" in method_l:
        method_note = "Run drip lines for 45–60 minutes in early morning; saves 30–50% water vs flood irrigation."
        reasons.append("Drip irrigation delivers water directly to the root zone with minimal evaporation.")
    elif "sprinkler" in method_l:
        method_note = "Run sprinklers early morning or evening when wind is low to reduce drift loss."
        reasons.append("Sprinkler efficiency drops if operated during hot midday winds.")
    else:
        method_note = "Use alternate-furrow or shallow flood irrigation; avoid standing water unless paddy."
        reasons.append("Flood/furrow irrigation loses more water to evaporation and deep percolation.")

    critical_stage = any(k in stage_l for k in ["flower", "boll", "panicle", "grain", "fruit", "cri", "tassel", "pod"])
    if critical_stage:
        reasons.append(f"The '{growth_stage}' stage of {crop} is moisture-critical; severe dry stress now directly reduces yield.")

    if rain_today >= 8.0 or rain_next_48h >= 15.0:
        action_status = "delay_rain_expected"
        next_window = "Delay irrigation by 48–72 hours and check topsoil moisture after rain."
        if lang == "te":
            rec = f"{crop} పంటకు ప్రస్తుతానికి నీరు పెట్టడం వాయిదా వేయండి. రాబోయే 48 గంటల్లో వర్షం ({rain_next_48h:.1f} mm) సూచన ఉంది."
        elif lang == "hi":
            rec = f"{crop} की सिंचाई अभी 48 घंटे के लिए टाल दें, क्योंकि {rain_next_48h:.1f} मिमी बारिश का पूर्वानुमान है।"
        else:
            rec = f"Delay irrigation for {crop} right now. Significant rainfall ({rain_next_48h:.1f} mm) is recorded or forecast within 48 hours."
    elif temp_c >= 36.0 and humidity < 45.0:
        action_status = "irrigate_today"
        next_window = "Irrigate early tomorrow morning (5:30 AM – 8:30 AM) or late evening."
        if lang == "te":
            rec = f"ఎండ ఎక్కువగా మరియు గాలిలో తేమ తక్కువగా ఉన్నందున {crop} పంటకు ఉదయం లేదా సాయంత్రం తగినంత నీరు పెట్టండి."
        elif lang == "hi":
            rec = f"तेज गर्मी और कम नमी के कारण {crop} में सुबह या शाम को हल्की से मध्यम सिंचाई करें।"
        else:
            rec = f"Irrigate {crop} in the early morning or late evening. High temperature ({temp_c:.1f}°C) and dry air increase crop water demand."
    elif critical_stage and "paddy" not in crop_l:
        action_status = "light_irrigation"
        next_window = soil_interval
        if lang == "te":
            rec = f"{crop} ({growth_stage} దశ) కోసం నేలలో తేమ తగ్గినట్లయితే {soil_interval} ప్రకారం తేలికపాటి నీరు పెట్టండి."
        elif lang == "hi":
            rec = f"{crop} की '{growth_stage}' अवस्था संवेदनशील है; मिट्टी की नमी जांचकर {soil_interval} के अनुसार सिंचाई करें।"
        else:
            rec = f"Maintain consistent moisture for {crop} during its critical '{growth_stage}' stage ({soil_interval})."
    else:
        action_status = "monitor"
        next_window = soil_interval
        if lang == "te":
            rec = f"వేలితో 3-4 అంగుళాల లోతులో నేల తేమను పరీక్షించండి. నేల పొడిగా ఉంటే {soil_interval} ప్రకారం నీరు పెట్టండి."
        elif lang == "hi":
            rec = f"3-4 इंच गहराई पर मिट्टी की नमी जांचें। मिट्टी सूखी होने पर {soil_interval} के अनुसार सिंचाई करें।"
        else:
            rec = f"Check soil moisture 3–4 inches deep before irrigating {crop}. Typical schedule for your soil is {soil_interval}."

    return {
        "recommendation": rec,
        "action_status": action_status,
        "next_window": next_window,
        "estimated_water_note": method_note,
        "reasons": reasons,
        "weather_considered": weather_summary,
        "water_saving_tips": [
            "Irrigate between 5:30–9:00 AM or after 5:00 PM to cut evaporation.",
            "Use organic crop-residue mulching between rows to retain soil moisture.",
            "Check soil moisture by hand-feel at 10 cm depth before starting the pump.",
        ],
        "sufficient_info": True,
        "missing_fields": [],
    }
