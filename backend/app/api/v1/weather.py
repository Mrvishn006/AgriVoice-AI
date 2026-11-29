from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_optional_current_user
from app.db.database import get_db
from app.db.models import User, UserSearchHistory
from app.providers.weather_provider import fetch_weather_with_cache, search_locations_open_meteo
from app.schemas.api_schemas import GeocodedLocationItem, WeatherResponse

router = APIRouter(prefix="/weather", tags=["Weather Intelligence"])


@router.get("/geocode", response_model=list[GeocodedLocationItem])
async def geocode_location(
    query: str = Query(..., min_length=2, max_length=120),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    try:
        items = await search_locations_open_meteo(query)
        if current_user is not None:
            db.add(UserSearchHistory(user_id=current_user.id, feature="weather", query_text=query.strip()))
            db.commit()
        return [GeocodedLocationItem(**item) for item in items]
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get("", response_model=WeatherResponse)
async def get_weather(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    location_name: Optional[str] = Query(default=None),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    try:
        data = await fetch_weather_with_cache(
            db=db,
            latitude=lat,
            longitude=lon,
            location_name=location_name,
        )
        return WeatherResponse(**data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
