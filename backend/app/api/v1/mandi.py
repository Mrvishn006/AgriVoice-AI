from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import get_db
from app.db.models import User
from app.providers.mandi_provider import fetch_mandi_prices
from app.schemas.api_schemas import MandiPriceResponse

router = APIRouter(prefix="/mandi", tags=["Mandi Market Intelligence"])


@router.get("/prices", response_model=MandiPriceResponse)
async def get_mandi_prices(
    commodity: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = await fetch_mandi_prices(
        db=db,
        commodity=commodity,
        state=state,
        market=market,
    )
    return MandiPriceResponse(**result)
