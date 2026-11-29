from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_optional_current_user
from app.core.config import get_settings
from app.core.diagnostics import get_diagnostics_registry
from app.core.email_config import get_email_config
from app.db.database import get_db
from app.db.models import MarketPriceRecord, User, WeatherRecord
from app.providers.ai_provider import ConfigurableAIProvider
from app.providers.weather_provider import fetch_weather_with_cache
from app.schemas.api_schemas import ServiceDiagnosticItem
from app.services.mandi.cache import get_mandi_service
from ml.inference.disease_engine import get_crop_doctor_engine

router = APIRouter(prefix="/diagnostics", tags=["Live Data Source Monitor"])


@router.get("", response_model=list[ServiceDiagnosticItem])
def list_service_diagnostics(
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    """
    Live Data Source Monitor telemetry across Database, Weather, Mandi, Crop Doctor ONNX, AI & Email.
    Never exposes API keys, passwords, or internal connection credentials.
    """
    reg = get_diagnostics_registry()
    settings = get_settings()

    # Refresh baseline DB and local ML indicators passively without heavy network calls
    try:
        db.execute(text("SELECT 1"))
        mandi_cached = db.query(MarketPriceRecord).filter(MarketPriceRecord.is_demo.is_(False)).count()
        weather_cached = db.query(WeatherRecord).count()
        reg.record_success(
            "database",
            data_source="MySQL 8.0" if settings.is_mysql else "SQLite (Dev Fallback)",
            api_response_status="200 OK",
            cache_status=f"{mandi_cached} mandi rows, {weather_cached} weather rows",
            records_retrieved=mandi_cached + weather_cached,
            updated_data=False,
        )
    except Exception as exc:
        reg.record_failure("database", error=str(exc), connection_status="offline", api_response_status="DB_ERROR")

    engine = get_crop_doctor_engine()
    if engine.is_ready():
        reg.record_success(
            "crop_doctor",
            data_source="MobileNetV3-Small ONNX v1.0 (35 classes, 15 crops)",
            api_response_status="READY",
            cache_status="onnx_loaded",
            updated_data=False,
        )

    email_cfg = get_email_config()
    if not email_cfg.is_configured:
        reg.record_failure(
            "email",
            error="RESEND_API_KEY not configured on server (optional for OTP emails)",
            connection_status="unconfigured",
            api_response_status="UNCONFIGURED",
            cache_status="none",
        )

    return [ServiceDiagnosticItem(**item) for item in reg.snapshot()]


@router.post("/test/{service_id}", response_model=ServiceDiagnosticItem)
async def test_service_connection(
    service_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    """Actively test connectivity/readiness for an individual backend service."""
    reg = get_diagnostics_registry()
    settings = get_settings()
    sid = service_id.strip().lower()

    if sid == "database":
        try:
            db.execute(text("SELECT 1"))
            rows = db.query(MarketPriceRecord).filter(MarketPriceRecord.is_demo.is_(False)).count()
            reg.record_success(
                "database",
                data_source="MySQL 8.0" if settings.is_mysql else "SQLite (Dev Fallback)",
                api_response_status="200 OK",
                cache_status="connected",
                records_retrieved=rows,
                updated_data=True,
            )
        except Exception as exc:
            reg.record_failure("database", error=str(exc), connection_status="offline", api_response_status="ERROR")

    elif sid == "weather":
        try:
            res = await fetch_weather_with_cache(db, 17.385, 78.4867, "Hyderabad Probe")
            reg.record_success(
                "weather",
                data_source=res["data_source"],
                api_response_status="200 OK" if res["is_live"] else "CACHE_FALLBACK",
                cache_status="live" if res["is_live"] else "cached",
                records_retrieved=len(res.get("forecast", [])),
                updated_data=bool(res["is_live"]),
            )
        except Exception as exc:
            reg.record_failure("weather", error=str(exc), connection_status="offline", api_response_status="503")

    elif sid == "mandi":
        res = await get_mandi_service().fetch_prices(db=db, page=1, page_size=5, refresh=True)
        if res["status"] in ("LIVE OFFICIAL DATA", "PUBLIC DATA", "HISTORICAL", "CACHED"):
            reg.record_success(
                "mandi",
                data_source=res["data_source"],
                api_response_status="200 OK" if res["is_live"] else res["status"],
                cache_status=res["status"],
                records_retrieved=len(res["items"]),
                updated_data=bool(res["is_live"]),
            )
        else:
            reg.record_failure(
                "mandi",
                error=res["notice"],
                connection_status="offline",
                api_response_status="UNAVAILABLE",
                cache_status="miss",
                records_retrieved=0,
            )

    elif sid == "crop_doctor":
        eng = get_crop_doctor_engine()
        if eng.is_ready():
            info = eng.model_info()
            reg.record_success(
                "crop_doctor",
                data_source="MobileNetV3-Small ONNX v1.0",
                api_response_status="200 OK",
                cache_status="loaded",
                records_retrieved=int(info.get("num_classes", 35)),
                updated_data=False,
                extra_notes="Held-out accuracy ~63.53% top-1; preliminary triage only.",
            )
        else:
            reg.record_failure(
                "crop_doctor",
                error="crop_doctor_mobilenetv3.onnx missing or runtime unavailable",
                connection_status="offline",
                api_response_status="UNAVAILABLE",
            )

    elif sid == "ai_provider":
        diag = ConfigurableAIProvider().provider_diagnostics()
        active = diag["active_text_provider"]
        reg.record_success(
            "ai_provider",
            data_source=f"Active: {active} (+ Offline Verified ICAR Knowledge Retrieval)",
            api_response_status="CONFIGURED" if diag["any_live_ai_configured"] else "LOCAL_RETRIEVAL_ONLY",
            cache_status="knowledge_indexed",
            records_retrieved=1,
            updated_data=False,
        )

    elif sid == "email":
        cfg = get_email_config()
        if cfg.is_configured:
            reg.record_success(
                "email",
                data_source="Resend API (Configured)",
                api_response_status="KEY_PRESENT",
                cache_status="transactional_only",
                updated_data=False,
            )
        else:
            reg.record_failure(
                "email",
                error="RESEND_API_KEY not set in backend/.env",
                connection_status="unconfigured",
                api_response_status="UNCONFIGURED",
                cache_status="none",
            )
    else:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown service '{service_id}'.")

    item = reg.get_one(sid)
    assert item is not None
    return ServiceDiagnosticItem(**item)
