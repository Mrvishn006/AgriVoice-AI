from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import get_db
from app.db.models import User, UserAlert
from app.providers.weather_provider import fetch_weather_with_cache
from app.schemas.api_schemas import CreateAlertRequest, UserAlertItem

router = APIRouter(prefix="/alerts", tags=["Farmer Alerts & Notifications"])


@router.get("", response_model=list[UserAlertItem])
def list_alerts(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(UserAlert).filter(UserAlert.user_id == current_user.id)
    if unread_only:
        query = query.filter(UserAlert.is_read.is_(False))
    rows = query.order_by(UserAlert.created_at.desc()).limit(30).all()
    return [
        UserAlertItem(
            id=r.id,
            alert_type=r.alert_type,
            severity=r.severity,
            title=r.title,
            message=r.message,
            language_code=r.language_code,
            is_read=r.is_read,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("", response_model=UserAlertItem, status_code=status.HTTP_201_CREATED)
def create_alert(
    payload: CreateAlertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = UserAlert(
        user_id=current_user.id,
        alert_type=payload.alert_type,
        severity=payload.severity,
        title=payload.title.strip(),
        message=payload.message.strip(),
        language_code=payload.language_code,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return UserAlertItem(
        id=alert.id,
        alert_type=alert.alert_type,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        language_code=alert.language_code,
        is_read=alert.is_read,
        created_at=alert.created_at,
    )


@router.post("/sync-weather", response_model=list[UserAlertItem])
async def sync_weather_alerts(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    location_name: str = Query(default="My Farm"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Persist live weather & crop advisories into user_alerts if not already present today."""
    try:
        weather = await fetch_weather_with_cache(db, lat, lon, location_name)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    lang = current_user.preferences.preferred_language if current_user.preferences else "en"
    existing_titles = {
        a.title
        for a in db.query(UserAlert).filter(UserAlert.user_id == current_user.id).order_by(UserAlert.created_at.desc()).limit(15).all()
    }
    for fa in weather.get("farming_alerts", []):
        title = f"{location_name}: {fa['title']}"
        if title not in existing_titles:
            db.add(
                UserAlert(
                    user_id=current_user.id,
                    alert_type="weather",
                    severity=fa.get("severity", "info"),
                    title=title,
                    message=fa.get("message", ""),
                    language_code=lang,
                )
            )
    db.commit()
    return list_alerts(unread_only=False, current_user=current_user, db=db)


@router.patch("/{alert_id}/read", response_model=UserAlertItem)
def mark_alert_read(
    alert_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(UserAlert)
        .filter(UserAlert.id == alert_id, UserAlert.user_id == current_user.id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    alert.is_read = True
    db.commit()
    db.refresh(alert)
    return UserAlertItem(
        id=alert.id,
        alert_type=alert.alert_type,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        language_code=alert.language_code,
        is_read=alert.is_read,
        created_at=alert.created_at,
    )
