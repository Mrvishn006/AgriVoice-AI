from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from app.services.mandi.base import MandiStatus, NormalizedMandiRecord
from app.services.mandi.validator import (
    compute_record_hash,
    parse_arrival_date,
    today_ist_date,
    validate_price_tuple,
)

COMMODITY_ALIASES: dict[str, list[str]] = {
    "paddy": ["Paddy(Common)", "Paddy(Dhan)(Common)", "Paddy(Basmati)", "Paddy", "Rice"],
    "rice": ["Rice", "Paddy(Common)", "Paddy(Dhan)(Common)", "Paddy(Basmati)"],
    "cotton": ["Cotton", "Cotton Seed", "Kapas"],
    "chilli": ["Chillies(Red)", "Dry Chillies", "Green Chilli", "Chilli"],
    "chillies": ["Chillies(Red)", "Dry Chillies", "Green Chilli", "Chilli"],
    "wheat": ["Wheat", "Wheat Atta"],
    "tomato": ["Tomato"],
    "onion": ["Onion"],
    "potato": ["Potato"],
    "maize": ["Maize"],
    "groundnut": ["Groundnut", "Ground Nut Seed"],
    "soybean": ["Soyabean", "Soybean"],
    "soyabean": ["Soyabean", "Soybean"],
    "turmeric": ["Turmeric"],
    "brinjal": ["Brinjal"],
    "banana": ["Banana", "Banana - Green"],
    "mango": ["Mango", "Mango (Raw-Ripe)"],
    "sugarcane": ["Sugarcane"],
}


def expand_commodity_aliases(query: Optional[str]) -> list[str]:
    if not query or not query.strip():
        return []
    clean = query.strip()
    lower = clean.lower()
    for key, aliases in COMMODITY_ALIASES.items():
        if lower == key or lower in [a.lower() for a in aliases]:
            return list(dict.fromkeys([clean] + aliases))
    return [clean]


def _pick_field(raw: dict[str, Any], *keys: str) -> Any:
    lowered = {str(k).strip().lower(): v for k, v in raw.items()}
    for k in keys:
        if k in raw and raw[k] is not None:
            return raw[k]
        lk = k.lower()
        if lk in lowered and lowered[lk] is not None:
            return lowered[lk]
    return None


def normalize_raw_record(
    raw: dict[str, Any],
    *,
    source_label: str,
    adapter_name: str,
    is_official_daily: bool = True,
    ref_today: Optional[date] = None,
) -> Optional[NormalizedMandiRecord]:
    commodity = str(_pick_field(raw, "commodity", "Commodity") or "").strip()
    market_name = str(_pick_field(raw, "market", "Market", "market_name") or "").strip()
    district = str(_pick_field(raw, "district", "District") or "").strip()
    state = str(_pick_field(raw, "state", "State") or "").strip()

    if not commodity or not market_name or not state:
        return None
    if not district:
        district = market_name

    variety_raw = _pick_field(raw, "variety", "Variety")
    variety = str(variety_raw).strip() if variety_raw else None
    if variety and variety.upper() in {"NA", "NONE", "NULL", "-"}:
        variety = None

    grade_raw = _pick_field(raw, "grade", "Grade")
    grade = str(grade_raw).strip() if grade_raw else None
    if grade and grade.upper() in {"NA", "NONE", "NULL", "-"}:
        grade = None

    arrival_dt = parse_arrival_date(_pick_field(raw, "arrival_date", "Arrival_Date", "price_date"))
    if arrival_dt is None:
        return None

    prices = validate_price_tuple(
        _pick_field(raw, "min_price", "Min_Price", "Min_x0020_Price", "min_price_inr"),
        _pick_field(raw, "max_price", "Max_Price", "Max_x0020_Price", "max_price_inr"),
        _pick_field(raw, "modal_price", "Modal_Price", "Modal_x0020_Price", "modal_price_inr"),
    )
    if prices is None:
        return None
    p_min, p_max, p_modal = prices
    today = ref_today or today_ist_date()

    # Never report an older date as current-day LIVE OFFICIAL DATA
    if arrival_dt >= today - timedelta(days=1):
        status = MandiStatus.LIVE_OFFICIAL if is_official_daily else MandiStatus.PUBLIC_DATA
        is_live = True
    else:
        status = MandiStatus.HISTORICAL
        is_live = False

    rec_hash = compute_record_hash(
        state=state,
        district=district,
        market_name=market_name,
        commodity=commodity,
        variety=variety,
        grade=grade,
        arrival_date=arrival_dt,
    )

    return NormalizedMandiRecord(
        commodity=commodity,
        variety=variety,
        grade=grade,
        market_name=market_name,
        district=district,
        state=state,
        min_price_inr=p_min,
        max_price_inr=p_max,
        modal_price_inr=p_modal,
        price_per_kg_inr=round(p_modal / 100.0, 2),
        unit="Quintal",
        arrival_date=arrival_dt,
        data_source=source_label,
        source_adapter=adapter_name,
        source_status=status,
        is_live=is_live,
        is_demo=False,
        record_hash=rec_hash,
    )

