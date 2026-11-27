from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.rate_limiter import enforce_ai_rate_limit
from app.db.database import get_db
from app.db.models import User
from app.schemas.api_schemas import CropDoctorResponse
from app.services.crop_doctor_service import CropDoctorService

router = APIRouter(prefix="/crop-doctor", tags=["Crop Doctor AI"])
crop_doctor_service = CropDoctorService()


@router.post(
    "/analyze",
    response_model=CropDoctorResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
)
async def analyze_crop_photo(
    image: UploadFile = File(...),
    crop_type: Optional[str] = Form(default=None),
    crop_age_days: Optional[int] = Form(default=None),
    symptoms: Optional[str] = Form(default=None),
    affected_area: Optional[str] = Form(default=None),
    language_code: str = Form(default="en"),
    retain_image: bool = Form(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw = await image.read()
    try:
        res = await crop_doctor_service.analyze_upload(
            db=db,
            user=current_user,
            image_bytes=raw,
            original_filename=image.filename or "crop.jpg",
            crop_type=crop_type,
            crop_age_days=crop_age_days,
            symptoms=symptoms,
            affected_area=affected_area,
            language_code=language_code,
            retain_image=retain_image,
        )
        return CropDoctorResponse(**res)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/history", response_model=list[CropDoctorResponse])
def get_crop_doctor_history(
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = crop_doctor_service.list_history(db=db, user_id=current_user.id, limit=limit)
    return [CropDoctorResponse(**r) for r in rows]


@router.delete("/history/{analysis_id}")
def delete_crop_doctor_record(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = crop_doctor_service.delete_record(db=db, user_id=current_user.id, analysis_id=analysis_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found.")
    return {"status": "deleted", "analysis_id": analysis_id}
