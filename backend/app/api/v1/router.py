from fastapi import APIRouter

from app.api.v1 import (
    alerts,
    assistant,
    auth,
    crop_doctor,
    crops,
    diagnostics,
    email_routes,
    irrigation,
    knowledge,
    mandi,
    profile,
    schemes,
    voice,
    weather,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(email_routes.router)
api_router.include_router(profile.router)
api_router.include_router(crops.router)
api_router.include_router(alerts.router)
api_router.include_router(voice.router)
api_router.include_router(assistant.router)
api_router.include_router(crop_doctor.router)
api_router.include_router(weather.router)
api_router.include_router(mandi.router)
api_router.include_router(irrigation.router)
api_router.include_router(knowledge.router)
api_router.include_router(schemes.router)
api_router.include_router(diagnostics.router)
