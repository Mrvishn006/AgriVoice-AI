from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import asyncio
import logging
import os
import time
from typing import Any
import uuid

import httpx
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.email_config import get_email_config
from app.core.logging_config import setup_logging
from app.db.database import SessionLocal, init_db
from app.db.seed import seed_initial_data
from app.providers.ai_provider import ConfigurableAIProvider

settings = get_settings()
setup_logging(debug=settings.DEBUG)
logger = logging.getLogger(__name__)

APP_VERSION = "1.0.0"


async def _mandi_background_sync_worker() -> None:
    from app.services.mandi.cache import get_mandi_service

    svc = get_mandi_service()
    await asyncio.sleep(5)
    while True:
        try:
            with SessionLocal() as db:
                await svc.fetch_prices(db=db, page=1, page_size=50, refresh=True)
            logger.info("Scheduled Mandi incremental sync completed cleanly.")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Scheduled Mandi sync failed: %s", exc)
        await asyncio.sleep(max(300, settings.MANDI_CACHE_TTL_MINUTES * 60))


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s (env=%s)", settings.APP_NAME, settings.APP_ENV)
    prod_issues = settings.production_config_issues()
    if settings.APP_ENV.lower() == "production" and prod_issues:
        for issue in prod_issues:
            logger.warning("PRODUCTION CONFIG WARNING: %s", issue)
    init_db()
    with SessionLocal() as db:
        seed_initial_data(db)
    settings.upload_path  # ensure upload directory exists
    sync_task = (
        asyncio.create_task(_mandi_background_sync_worker())
        if settings.ENABLE_MANDI_BACKGROUND_SYNC
        else None
    )
    try:
        yield
    finally:
        if sync_task is not None:
            sync_task.cancel()
            try:
                await sync_task
            except asyncio.CancelledError:
                pass
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version=APP_VERSION,
    description="Multilingual AI Agricultural Assistant Backend for AgriVoice AI Android App",
    lifespan=lifespan,
)

cors_origins = settings.cors_origin_list
allow_wildcard = cors_origins == ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=not allow_wildcard,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
)

_rate_buckets: dict[str, deque[float]] = defaultdict(deque)
_readiness_weather_cache: dict[str, Any] = {"status": "unknown", "checked_at": 0.0}


def reset_rate_limiter() -> None:
    _rate_buckets.clear()
    _readiness_weather_cache["checked_at"] = 0.0


@app.middleware("http")
async def sliding_window_rate_limit(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    start_ts = time.perf_counter()
    if request.url.path.startswith("/api/v1/"):
        limit = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "180"))
        if limit > 0:
            client_ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            bucket = _rate_buckets[client_ip]
            cutoff = now - 60.0
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(60 - (now - bucket[0])))
                elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
                logger.warning(
                    "req_id=%s method=%s path=%s status=429 ms=%.2f error_category=rate_limited",
                    req_id, request.method, request.url.path, elapsed_ms,
                )
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    headers={"Retry-After": str(retry_after), "X-Request-ID": req_id},
                    content={"detail": "Too many requests. Please retry shortly."},
                )
            bucket.append(now)

    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
    response.headers["X-Request-ID"] = req_id
    if not request.url.path.startswith("/docs") and not request.url.path.startswith("/openapi"):
        logger.info(
            "req_id=%s method=%s path=%s status=%s ms=%.2f db=%s",
            req_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            "mysql" if settings.is_mysql else "sqlite",
        )
    return response

app.include_router(api_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": APP_VERSION,
        "database_backend": "mysql" if settings.is_mysql else "sqlite",
    }


@app.get("/health/live", tags=["Health"])
def liveness_check():
    return {
        "status": "live",
        "version": APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health/ready", tags=["Health"])
async def readiness_check():
    """Safe dependency readiness check without exposing secrets or connection strings."""
    db_status = "error"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_status = "ok"
    except Exception as exc:
        logger.error("Readiness DB check failed: %s", exc)

    storage_status = "ok"
    try:
        probe = settings.upload_path / ".ready_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
    except Exception as exc:
        logger.error("Readiness storage check failed: %s", exc)
        storage_status = "error"

    active_ai = ConfigurableAIProvider()._active_text_provider()
    ai_status = "fallback_rule_based" if active_ai == "rule_based" else f"configured:{active_ai}"

    now_mono = time.monotonic()
    if (now_mono - float(_readiness_weather_cache["checked_at"])) < 30.0:
        weather_status = str(_readiness_weather_cache["status"])
    else:
        weather_status = "unreachable"
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                r = await client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={"latitude": 20.59, "longitude": 78.96, "current": "temperature_2m"},
                )
                if r.status_code == 200:
                    weather_status = "reachable"
        except Exception as exc:
            logger.warning("Readiness weather probe failed: %s", exc)
            weather_status = "unreachable"
        _readiness_weather_cache["status"] = weather_status
        _readiness_weather_cache["checked_at"] = now_mono

    market_status = (
        "live_agmarknet"
        if bool(settings.DATA_GOV_API_KEY.strip() or settings.DATA_GOV_USE_PUBLIC_FALLBACK)
        else "demo_reference_only"
    )
    email_status = "configured" if get_email_config().is_configured else "unconfigured"

    overall_ready = db_status == "ok" and storage_status == "ok"
    payload = {
        "status": "ready" if overall_ready else "degraded",
        "version": APP_VERSION,
        "database_backend": "mysql" if settings.is_mysql else "sqlite",
        "checks": {
            "database": db_status,
            "storage": storage_status,
            "ai_provider": ai_status,
            "weather_provider": weather_status,
            "market_provider": market_status,
            "email_provider": email_status,
        },
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if overall_ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload,
    )
