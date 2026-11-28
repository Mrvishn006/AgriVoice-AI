from datetime import date
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.services.mandi.cache import get_mandi_service


async def fetch_mandi_prices(
    db: Session,
    commodity: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    market: Optional[str] = None,
    variety: Optional[str] = None,
    price_date: Optional[date] = None,
    page: int = 1,
    page_size: int = 25,
    refresh: bool = False,
) -> dict[str, Any]:
    """Delegate to the modular zero-key multi-source MandiService."""
    service = get_mandi_service()
    return await service.fetch_prices(
        db=db,
        commodity=commodity,
        state=state,
        district=district,
        market=market,
        variety=variety,
        price_date=price_date,
        page=page,
        page_size=page_size,
        refresh=refresh,
    )
