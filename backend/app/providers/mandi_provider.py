import logging
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import MarketPriceRecord

logger = logging.getLogger(__name__)


def _safe_price(value: Any) -> float:
    if value is None:
        return 0.0
    text = str(value).strip().replace(",", "")
    if not text or text in ("-", "NR", "NA", "N/A"):
        return 0.0
    try:
        return max(0.0, float(text))
    except ValueError:
        return 0.0


async def fetch_mandi_prices(
    db: Session,
    commodity: Optional[str] = None,
    state: Optional[str] = None,
    market: Optional[str] = None,
) -> dict[str, Any]:
    """
    Retrieve Mandi prices from data.gov.in (Agmarknet) if DATA_GOV_API_KEY is configured.
    Otherwise, return clearly-labeled DEMONSTRATION / REFERENCE records.
    Never invents or mislabels live prices.
    """
    settings = get_settings()

    if settings.DATA_GOV_API_KEY.strip():
        try:
            url = f"https://api.data.gov.in/resource/{settings.DATA_GOV_MANDI_RESOURCE_ID}"
            params: dict[str, Any] = {
                "api-key": settings.DATA_GOV_API_KEY.strip(),
                "format": "json",
                "limit": 30,
            }
            if commodity and commodity.strip():
                params["filters[commodity]"] = commodity.strip()
            if state and state.strip():
                params["filters[state]"] = state.strip()
            if market and market.strip():
                params["filters[market]"] = market.strip()

            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.get(url, params=params)
                if resp.status_code in (401, 403):
                    return {
                        "items": [],
                        "is_live": False,
                        "is_demo": False,
                        "data_source": "Agmarknet (Authentication Failed)",
                        "notice": "Agmarknet API rejected DATA_GOV_API_KEY (HTTP 401/403). Verify key at data.gov.in.",
                        "last_updated": datetime.now(timezone.utc).isoformat(),
                    }
                resp.raise_for_status()
                body = resp.json()

            records = body.get("records", [])
            items = []
            for r in records:
                min_p = _safe_price(r.get("min_price"))
                max_p = _safe_price(r.get("max_price"))
                modal_p = _safe_price(r.get("modal_price"))
                if min_p == 0.0 and max_p == 0.0 and modal_p == 0.0:
                    continue
                items.append(
                    {
                        "commodity": r.get("commodity", commodity or "Unknown"),
                        "variety": r.get("variety"),
                        "market_name": r.get("market", "Unknown Market"),
                        "district": r.get("district", ""),
                        "state": r.get("state", ""),
                        "min_price_inr": min_p,
                        "max_price_inr": max_p,
                        "modal_price_inr": modal_p,
                        "unit": "Quintal",
                        "price_date": r.get("arrival_date", ""),
                        "data_source": "Agmarknet (data.gov.in Live)",
                        "is_live": True,
                        "is_demo": False,
                    }
                )
            return {
                "items": items,
                "is_live": True,
                "is_demo": False,
                "data_source": "Agmarknet (data.gov.in Live API)",
                "notice": (
                    "Live Agmarknet market prices (INR per Quintal)."
                    if items
                    else "No live mandi arrivals matched your selected crop/market filter."
                ),
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            logger.warning("Live Agmarknet API call failed: %s", exc)
            return {
                "items": [],
                "is_live": False,
                "is_demo": False,
                "data_source": "Agmarknet (Unavailable)",
                "notice": "Live mandi price feed is temporarily unreachable. Please retry shortly.",
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }

    # Unconfigured DATA_GOV_API_KEY -> query clearly labeled reference/demo records
    query = db.query(MarketPriceRecord)
    if commodity:
        query = query.filter(MarketPriceRecord.commodity.ilike(f"%{commodity.strip()}%"))
    if state:
        query = query.filter(MarketPriceRecord.state.ilike(f"%{state.strip()}%"))
    if market:
        query = query.filter(MarketPriceRecord.market_name.ilike(f"%{market.strip()}%"))

    rows = query.order_by(MarketPriceRecord.commodity.asc()).all()
    items = [
        {
            "commodity": row.commodity,
            "variety": row.variety,
            "market_name": row.market_name,
            "district": row.district,
            "state": row.state,
            "min_price_inr": float(row.min_price_inr),
            "max_price_inr": float(row.max_price_inr),
            "modal_price_inr": float(row.modal_price_inr),
            "unit": row.unit,
            "price_date": row.price_date.isoformat(),
            "data_source": row.data_source,
            "is_live": False,
            "is_demo": True,
        }
        for row in rows
    ]

    return {
        "items": items,
        "is_live": False,
        "is_demo": True,
        "data_source": "AgriVoice Demonstration Reference Dataset",
        "notice": (
            "DEMONSTRATION DATA ONLY: Live Agmarknet API key (DATA_GOV_API_KEY) is not configured. "
            "Do not use demonstration prices for commercial sale decisions."
            if items
            else "No demonstration market price found for that crop/market combination."
        ),
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }
