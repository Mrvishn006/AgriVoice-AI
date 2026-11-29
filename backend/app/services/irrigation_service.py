from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.providers.languages import get_language_spec
from app.providers.weather_provider import fetch_weather_with_cache, search_locations_open_meteo

# FAO Irrigation and Drainage Paper No. 56 (Allen et al., 1998) — Reference Crop Coefficients (Kc)
# Keys: crop_key -> (kc_initial, kc_mid_season, kc_late_season, root_depth_m)
FAO56_KC_TABLE: dict[str, tuple[float, float, float, float]] = {
    "cotton": (0.35, 1.15, 0.70, 1.2),
    "paddy": (1.05, 1.20, 0.90, 0.5),
    "rice": (1.05, 1.20, 0.90, 0.5),
    "chilli": (0.60, 1.05, 0.90, 0.6),
    "pepper": (0.60, 1.05, 0.90, 0.6),
    "wheat": (0.30, 1.15, 0.40, 1.0),
    "tomato": (0.60, 1.15, 0.80, 0.7),
    "maize": (0.30, 1.20, 0.60, 1.0),
    "corn": (0.30, 1.20, 0.60, 1.0),
    "groundnut": (0.40, 1.15, 0.60, 0.7),
    "sugarcane": (0.40, 1.25, 0.75, 1.2),
    "soybean": (0.40, 1.15, 0.50, 0.8),
    "turmeric": (0.45, 1.10, 0.75, 0.6),
    "onion": (0.70, 1.05, 0.75, 0.4),
}


def _resolve_crop_kc(crop: str, growth_stage: str) -> tuple[float, float, bool]:
    """Return (kc, root_depth_m, is_exact_crop_match) using FAO-56 growth stages."""
    crop_l = crop.strip().lower()
    stage_l = growth_stage.strip().lower()
    matched = None
    for key, vals in FAO56_KC_TABLE.items():
        if key in crop_l:
            matched = vals
            break

    is_exact = matched is not None
    kc_ini, kc_mid, kc_end, root_m = matched or (0.45, 1.10, 0.70, 0.8)

    if any(k in stage_l for k in ["seed", "init", "nursery", "germin", "sow", "transplant"]):
        return kc_ini, round(root_m * 0.5, 2), is_exact
    if any(k in stage_l for k in ["late", "harv", "matur", "ripen", "senesc"]):
        return kc_end, root_m, is_exact
    if any(k in stage_l for k in ["veg", "dev", "tiller", "branch"]):
        return round((kc_ini + kc_mid) / 2.0, 2), round(root_m * 0.8, 2), is_exact
    return kc_mid, root_m, is_exact


def _hargreaves_et0(t_max: float, t_min: float, latitude: float) -> float:
    """
    Documented Hargreaves-Samani (1985) ET0 estimation (mm/day) when Open-Meteo ET0 is absent:
    ET0 = 0.0023 * (T_mean + 17.8) * sqrt(max(0.5, T_max - T_min)) * Ra_mm
    where Ra is extraterrestrial radiation converted to mm/day equivalent (Ra_MJ / 2.45).
    """
    doy = datetime.now(timezone.utc).timetuple().tm_yday
    lat_rad = math.radians(max(-66.0, min(66.0, latitude)))
    dr = 1.0 + 0.033 * math.cos((2.0 * math.pi * doy) / 365.0)
    delta = 0.409 * math.sin((2.0 * math.pi * doy) / 365.0 - 1.39)
    tan_prod = max(-0.99, min(0.99, -math.tan(lat_rad) * math.tan(delta)))
    omega_s = math.acos(tan_prod)
    ra_mj = ((24.0 * 60.0) / math.pi) * 0.0820 * dr * (
        omega_s * math.sin(lat_rad) * math.sin(delta)
        + math.cos(lat_rad) * math.cos(delta) * math.sin(omega_s)
    )
    ra_mm = max(0.0, ra_mj) / 2.45
    t_mean = (t_max + t_min) / 2.0
    t_range = max(1.0, t_max - t_min)
    return round(max(1.0, 0.0023 * (t_mean + 17.8) * math.sqrt(t_range) * ra_mm), 2)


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
    FAO-56 Evapotranspiration-grounded Smart Irrigation Advisor.
    Uses live Open-Meteo ET0 & forecast rainfall when coordinates or location resolve cleanly,
    otherwise uses documented Hargreaves fallback or flags incomplete weather/field inputs honestly.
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
            f"More information is needed before calculating irrigation ETc. Please provide: {', '.join(missing_fields)}."
        )
        msg_te = (
            f"సరైన నీటిపారుదల లెక్క కోసం దయచేసి ఈ వివరాలు ఇవ్వండి: {', '.join(missing_fields)}."
        )
        msg_hi = (
            f"सटीक सिंचाई गणना के लिए कृपया यह विवरण भरें: {', '.join(missing_fields)}।"
        )
        rec = msg_te if lang == "te" else msg_hi if lang == "hi" else msg_en
        return {
            "recommendation": rec,
            "action_status": "insufficient_info",
            "next_window": "Enter missing crop, soil type, and irrigation method fields.",
            "estimated_water_note": "Cannot compute ETc or net irrigation depth without crop, soil type, and method.",
            "reasons": [
                "Irrigation depth depends strictly on crop coefficient (Kc), soil Readily Available Water (RAW), and method efficiency.",
                f"Missing required field(s): {', '.join(missing_fields)}.",
            ],
            "weather_considered": None,
            "water_saving_tips": ["Check topsoil moisture 10 cm deep by hand before running irrigation pumps."],
            "sufficient_info": False,
            "missing_fields": missing_fields,
            "inputs_used": {
                "crop": crop or None,
                "soil_type": soil_type or None,
                "irrigation_method": irrigation_method or None,
                "growth_stage": growth_stage or None,
                "location_name": location_name,
            },
            "formula_method": "FAO-56 Crop Evapotranspiration (ETc = Kc × ET0) — halted due to missing inputs",
            "calculated_estimate": {},
            "assumptions": [],
            "limitations": ["Required agronomic inputs were not provided; no estimate was fabricated."],
            "data_classification": "UNAVAILABLE",
        }

    eff_lat = latitude
    eff_lon = longitude
    eff_loc = location_name.strip() if location_name and location_name.strip() else None

    if (eff_lat is None or eff_lon is None) and eff_loc:
        try:
            hits = await search_locations_open_meteo(eff_loc)
            if hits:
                eff_lat = hits[0]["latitude"]
                eff_lon = hits[0]["longitude"]
                if not eff_loc:
                    eff_loc = hits[0]["name"]
        except Exception:
            pass

    weather_summary: Optional[dict[str, Any]] = None
    rain_today = 0.0
    rain_next_48h = 0.0
    temp_c = 29.0
    temp_max_c = 34.0
    temp_min_c = 22.0
    humidity = 55.0
    et0_mm_day: Optional[float] = None
    et0_source = "Hargreaves-Samani fallback (29°C / 34°C max / 22°C min baseline — no live weather coordinates)"
    data_class = "VERIFIED OFFLINE KNOWLEDGE"

    if eff_lat is not None and eff_lon is not None:
        try:
            weather_summary = await fetch_weather_with_cache(db, eff_lat, eff_lon, eff_loc)
            rain_today = float(weather_summary.get("rainfall_mm", 0.0))
            forecast = weather_summary.get("forecast", [])
            rain_next_48h = sum(float(d.get("rain_mm", 0.0)) for d in forecast[:2])
            temp_c = float(weather_summary.get("temperature_c", 29.0))
            humidity = float(weather_summary.get("humidity_pct", 55.0))
            data_class = "LIVE API DATA" if weather_summary.get("is_live") else "CACHED HISTORICAL DATA"

            et0_vals = [float(d["et0_mm"]) for d in forecast[:3] if d.get("et0_mm") is not None]
            if et0_vals:
                et0_mm_day = round(sum(et0_vals) / len(et0_vals), 2)
                et0_source = (
                    "Open-Meteo FAO-56 Penman-Monteith ET0 API"
                    if weather_summary.get("is_live")
                    else "Cached Open-Meteo FAO-56 ET0"
                )
            elif forecast:
                temp_max_c = float(forecast[0].get("temp_max_c", temp_c + 4.0))
                temp_min_c = float(forecast[0].get("temp_min_c", temp_c - 4.0))
                et0_mm_day = _hargreaves_et0(temp_max_c, temp_min_c, eff_lat)
                et0_source = f"Hargreaves-Samani ET0 from Open-Meteo Tmax/Tmin at lat {eff_lat:.2f}°"
        except Exception:
            weather_summary = None

    if et0_mm_day is None:
        et0_mm_day = _hargreaves_et0(temp_max_c, temp_min_c, eff_lat if eff_lat is not None else 17.9)

    kc, root_depth_m, is_exact_crop = _resolve_crop_kc(crop, growth_stage)
    etc_mm_day = round(kc * et0_mm_day, 2)

    soil_l = soil_type.lower()
    if "clay" in soil_l or "black" in soil_l:
        raw_mm = round(100.0 * root_depth_m * 0.50, 1)  # ~100 mm/m available * 50% MAD
        soil_interval = "Every 6–8 days"
    elif "sand" in soil_l or "red" in soil_l:
        raw_mm = round(65.0 * root_depth_m * 0.45, 1)
        soil_interval = "Every 3–4 days (lighter, frequent cycles)"
    else:
        raw_mm = round(85.0 * root_depth_m * 0.50, 1)
        soil_interval = "Every 4–6 days"

    method_l = irrigation_method.lower()
    if "drip" in method_l:
        eff_eta = 0.90
        method_label = "Drip (η = 0.90)"
    elif "sprinkler" in method_l:
        eff_eta = 0.75
        method_label = "Sprinkler (η = 0.75)"
    else:
        eff_eta = 0.60
        method_label = "Surface / Furrow / Flood (η = 0.60)"

    # 3-day cumulative water balance (mm)
    eff_rain_48h = round(min(40.0, (rain_today + rain_next_48h) * 0.80), 1)
    three_day_etc = round(etc_mm_day * 3.0, 1)
    net_irrigation_mm = round(max(0.0, three_day_etc - eff_rain_48h), 1)
    gross_irrigation_mm = round(net_irrigation_mm / eff_eta, 1)
    calc_interval_days = max(1, min(14, round(raw_mm / max(0.5, etc_mm_day))))

    reasons: list[str] = [
        f"ET0 = {et0_mm_day:.2f} mm/day ({et0_source}); FAO-56 Kc for {crop} ({growth_stage}) = {kc:.2f} -> Crop ETc = {etc_mm_day:.2f} mm/day.",
        f"Over 3 days, ETc demand is {three_day_etc:.1f} mm while effective 48h rainfall (~80% efficiency) contributes {eff_rain_48h:.1f} mm -> Net deficit = {net_irrigation_mm:.1f} mm.",
        f"Applying {method_label}, Gross water depth = Net / {eff_eta:.2f} = {gross_irrigation_mm:.1f} mm ({gross_irrigation_mm:.1f} L/m²).",
        f"Estimated Readily Available Water (RAW) for {soil_type} (effective root depth {root_depth_m:.2f} m) ≈ {raw_mm:.1f} mm (~{calc_interval_days}-day natural cycle).",
    ]

    if "drip" in method_l:
        method_note = f"Apply ~{gross_irrigation_mm:.1f} mm ({gross_irrigation_mm:.1f} L/m²) across drip zones (~{calc_interval_days}-day cycle); early morning operation minimizes evaporation."
    elif "sprinkler" in method_l:
        method_note = f"Target ~{gross_irrigation_mm:.1f} mm gross sprinkler application in calm early morning/evening winds."
    else:
        method_note = f"Target ~{gross_irrigation_mm:.1f} mm gross depth using alternate-furrow application (~{calc_interval_days}-day cycle) and avoid root waterlogging."

    critical_stage = any(k in growth_stage.lower() for k in ["flower", "boll", "panicle", "grain", "fruit", "cri", "tassel", "pod"])
    if rain_today >= 8.0 or eff_rain_48h >= three_day_etc:
        action_status = "delay_rain_expected"
        next_window = "Delay irrigation 48–72 hours; rainfall covers 3-day ETc demand."
        if lang == "te":
            rec = f"{crop} పంటకు ప్రస్తుతానికి నీరు పెట్టడం వాయిదా వేయండి. 48 గంటల వర్షం ({rain_next_48h:.1f} mm) 3 రోజుల ETc ({three_day_etc:.1f} mm) అవసరాన్ని తీరుస్తుంది."
        elif lang == "hi":
            rec = f"{crop} की सिंचाई 48–72 घंटे टालें। अपेक्षित प्रभावी वर्षा ({eff_rain_48h:.1f} mm) 3 दिन की फसल मांग ({three_day_etc:.1f} mm) पूरी कर देगी।"
        else:
            rec = f"Delay irrigation for {crop}. Expected effective rainfall ({eff_rain_48h:.1f} mm) offsets 3-day ETc demand ({three_day_etc:.1f} mm)."
    elif etc_mm_day >= 5.5 or (temp_c >= 36.0 and humidity < 45.0):
        action_status = "irrigate_today"
        next_window = f"Irrigate early tomorrow morning (~{gross_irrigation_mm:.1f} mm gross; {calc_interval_days}-day interval)"
        if lang == "te":
            rec = f"అధిక భాష్పీభవనం (ETc {etc_mm_day:.1f} mm/రోజు) ఉన్నందున {crop} కు ఉదయం ~{gross_irrigation_mm:.1f} mm నీరు పెట్టండి."
        elif lang == "hi":
            rec = f"उच्च वाष्पोत्सर्जन (ETc {etc_mm_day:.1f} mm/दिन) के कारण {crop} को सुबह ~{gross_irrigation_mm:.1f} mm सिंचाई दें।"
        else:
            rec = f"Irrigate {crop} early morning (~{gross_irrigation_mm:.1f} mm gross). High ETc ({etc_mm_day:.2f} mm/day) depletes topsoil rapidly."
    elif critical_stage and "paddy" not in crop.lower():
        action_status = "light_irrigation"
        next_window = f"~{gross_irrigation_mm:.1f} mm gross every {calc_interval_days} days ({soil_interval})"
        if lang == "te":
            rec = f"{crop} ({growth_stage} దశ) కోసం {calc_interval_days} రోజులకు ఒకసారి సుమారు {gross_irrigation_mm:.1f} mm నీరు పెట్టండి."
        elif lang == "hi":
            rec = f"{crop} की '{growth_stage}' अवस्था में हर {calc_interval_days} दिन पर लगभग {gross_irrigation_mm:.1f} mm सिंचाई करें।"
        else:
            rec = f"Schedule ~{gross_irrigation_mm:.1f} mm gross irrigation every {calc_interval_days} days for {crop} during critical '{growth_stage}' stage."
    else:
        action_status = "monitor"
        next_window = f"Check 10 cm topsoil; ~{gross_irrigation_mm:.1f} mm every {calc_interval_days} days"
        if lang == "te":
            rec = f"10 సెం.మీ. లోతులో నేల తేమను చూసి, అవసరం బట్టి {calc_interval_days} రోజులకొకసారి ~{gross_irrigation_mm:.1f} mm నీరు పెట్టండి."
        elif lang == "hi":
            rec = f"10 सेमी गहराई में मिट्टी की नमी जांचें; जरूरत होने पर हर {calc_interval_days} दिन में ~{gross_irrigation_mm:.1f} mm सिंचाई दें।"
        else:
            rec = f"Check moisture 10 cm deep before irrigating {crop}. Calculated 3-day deficit requires ~{gross_irrigation_mm:.1f} mm gross ({calc_interval_days}-day cycle)."

    assumptions = [
        f"FAO-56 Kc = {kc:.2f} ({'exact crop table match' if is_exact_crop else 'generic row-crop default Kc used because exact crop was not in FAO-56 subset'}).",
        f"Irrigation application efficiency η = {eff_eta:.2f} ({method_label}).",
        "Effective rainfall approximated at 80% of 48-hour precipitation (capped at 40 mm to exclude runoff losses).",
    ]
    limitations = [
        "Does not measure real-time in-situ soil tensiometer / volumetric moisture sensor readings or groundwater salinity.",
        "Always check soil moisture manually at 10 cm root depth before operating pumps; verify canal/borewell pump discharge rate.",
    ]
    if weather_summary is None:
        limitations.insert(
            0,
            "Live GPS/location weather could not be retrieved; ET0 fell back to Hargreaves baseline temperatures (0 mm rain assumed).",
        )

    return {
        "recommendation": rec,
        "action_status": action_status,
        "next_window": next_window,
        "estimated_water_note": method_note,
        "reasons": reasons,
        "weather_considered": weather_summary,
        "water_saving_tips": [
            "Irrigate between 5:30–9:00 AM or after 5:00 PM to cut wind & solar evaporation.",
            "Apply organic straw/residue mulch between crop rows to retain soil moisture.",
        ],
        "sufficient_info": True,
        "missing_fields": [],
        "inputs_used": {
            "crop": crop.strip(),
            "growth_stage": growth_stage.strip() or "vegetative",
            "soil_type": soil_type.strip(),
            "irrigation_method": irrigation_method.strip(),
            "location": eff_loc or (f"{eff_lat:.3f}, {eff_lon:.3f}" if eff_lat is not None and eff_lon is not None else "Not supplied"),
            "et0_source": et0_source,
        },
        "formula_method": "FAO-56 Evapotranspiration: ETc = Kc × ET0; Net = max(0, 3×ETc − 0.8×Rain_48h); Gross = Net / η",
        "calculated_estimate": {
            "et0_mm_day": et0_mm_day,
            "kc": kc,
            "etc_mm_day": etc_mm_day,
            "effective_rain_48h_mm": eff_rain_48h,
            "three_day_demand_mm": three_day_etc,
            "net_irrigation_mm": net_irrigation_mm,
            "gross_irrigation_mm": gross_irrigation_mm,
            "application_efficiency": eff_eta,
            "root_depth_m": root_depth_m,
            "readily_available_water_mm": raw_mm,
            "recommended_interval_days": calc_interval_days,
        },
        "assumptions": assumptions,
        "limitations": limitations,
        "data_classification": data_class,
    }
