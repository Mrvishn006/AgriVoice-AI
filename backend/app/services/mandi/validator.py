from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

IST_OFFSET = timezone(timedelta(hours=5, minutes=30))


def today_ist_date() -> date:
    return datetime.now(IST_OFFSET).date()


def parse_price_inr(value: Any) -> Optional[float]:
    """
    Parse INR/quintal values strictly. Handles comma formatting ('6,800'),
    rejects 'NR', '-', 'NA', blanks, negative numbers, and corrupted spikes (> 500,000 INR/qtl).
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    cleaned = (
        text.replace(",", "")
        .replace("₹", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .strip()
        .upper()
    )
    if cleaned in {"NR", "NA", "N/A", "-", "--", "NIL", "NULL", "NONE", "NAN"}:
        return None
    try:
        num = float(cleaned)
    except ValueError:
        return None
    if num <= 0.0 or num > 500000.0:
        return None
    return round(num, 2)


def validate_price_tuple(
    min_raw: Any, max_raw: Any, modal_raw: Any
) -> Optional[tuple[float, float, float]]:
    """
    Validate min/max/modal quintal prices:
    - All three must parse positively, OR if min & max are valid and modal is missing, reject?
      Enforce: min <= modal <= max strictly so inverted or fabricated figures never pass.
    """
    p_min = parse_price_inr(min_raw)
    p_max = parse_price_inr(max_raw)
    p_modal = parse_price_inr(modal_raw)

    if p_min is None or p_max is None or p_modal is None:
        return None
    if p_min > p_max:
        return None
    if p_modal < p_min or p_modal > p_max:
        return None
    return p_min, p_max, p_modal


def parse_arrival_date(raw: Any) -> Optional[date]:
    """Parse Indian OGD date formats safely; reject missing, malformed, or distant-future dates."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        parsed = raw.date()
    elif isinstance(raw, date):
        parsed = raw
    else:
        text = str(raw).strip()
        if not text:
            return None
        parsed = None
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d", "%d %b %Y"):
            try:
                parsed = datetime.strptime(text[:11].strip(), fmt).date()
                break
            except ValueError:
                continue
        if parsed is None:
            return None

    # Allow +1 day grace for UTC/IST boundaries
    if parsed > today_ist_date() + timedelta(days=1) or parsed.year < 2000:
        return None
    return parsed


def compute_record_hash(
    *,
    state: str,
    district: str,
    market_name: str,
    commodity: str,
    variety: Optional[str],
    grade: Optional[str],
    arrival_date: date,
) -> str:
    key = "|".join(
        [
            state.strip().lower(),
            district.strip().lower(),
            market_name.strip().lower(),
            commodity.strip().lower(),
            (variety or "").strip().lower(),
            (grade or "").strip().lower(),
            arrival_date.isoformat(),
        ]
    )
    return hashlib.sha256(key.encode("utf-8")).hexdigest()

