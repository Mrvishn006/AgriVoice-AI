from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_optional_current_user
from app.db.database import get_db
from app.db.models import User
from app.schemas.api_schemas import IrrigationAdviceRequest, IrrigationAdviceResponse
from app.services.irrigation_service import compute_irrigation_advice

router = APIRouter(prefix="/irrigation", tags=["Smart Irrigation Advisor"])


@router.post("/advise", response_model=IrrigationAdviceResponse)
async def advise_irrigation(
    payload: IrrigationAdviceRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    result = await compute_irrigation_advice(
        db=db,
        crop=payload.crop,
        soil_type=payload.soil_type,
        irrigation_method=payload.irrigation_method,
        growth_stage=payload.growth_stage,
        location_name=payload.location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        language_code=payload.language_code,
    )
    return IrrigationAdviceResponse(**result)
