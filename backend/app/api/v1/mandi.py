from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import get_db
from app.db.models import User
from app.providers.mandi_provider import fetch_mandi_prices
from app.schemas.api_schemas import (
    MandiCommodityItem,
    MandiCompareResponse,
    MandiHealthResponse,
    MandiMarketItem,
    MandiPriceResponse,
    MandiSourceStatusItem,
)
from app.services.mandi.cache import get_mandi_service

router = APIRouter(prefix="/mandi", tags=["Mandi Market Intelligence"])


@router.get("/prices", response_model=MandiPriceResponse)
async def get_mandi_prices(
    commodity: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    variety: Optional[str] = Query(default=None),
    price_date: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1, le=100),
    page_size: int = Query(default=25, ge=1, le=100),
    refresh: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = await fetch_mandi_prices(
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
    return MandiPriceResponse(**result)


@router.get("/commodities", response_model=list[MandiCommodityItem])
def get_mandi_commodities(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [MandiCommodityItem(**item) for item in get_mandi_service().list_commodities(db)]


@router.get("/markets", response_model=list[MandiMarketItem])
def get_mandi_markets(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [
        MandiMarketItem(**item)
        for item in get_mandi_service().list_markets(db, state=state, district=district)
    ]


@router.get("/compare", response_model=MandiCompareResponse)
async def compare_mandi_prices(
    commodity: str = Query(..., min_length=2, max_length=100),
    state: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=2, le=25),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = await get_mandi_service().compare_markets(db, commodity=commodity, state=state, limit=limit)
    return MandiCompareResponse(**res)


@router.get("/sources", response_model=list[MandiSourceStatusItem])
def get_mandi_sources(current_user: User = Depends(get_current_user)):
    return [MandiSourceStatusItem(**s) for s in get_mandi_service().get_sources_status()]


@router.get("/health", response_model=MandiHealthResponse)
def get_mandi_health(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return MandiHealthResponse(**get_mandi_service().get_health(db))
