from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_current_user
from app.core.rate_limiter import enforce_ai_rate_limit
from app.db.database import get_db
from app.db.models import User
from app.schemas.api_schemas import (
    CropDoctorHealthResponse,
    CropDoctorModelInfoResponse,
    CropDoctorResponse,
    CropDoctorSupportedCropItem,
    DiseaseKnowledgeItem,
)
from app.services.crop_doctor_service import CropDoctorService
from ml.inference.disease_engine import get_crop_doctor_engine, get_disease_registry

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
    current_user: Optional[User] = Depends(get_optional_current_user),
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


@router.get("/crops", response_model=list[CropDoctorSupportedCropItem])
def get_crop_doctor_supported_crops(current_user: Optional[User] = Depends(get_optional_current_user)):
    return [CropDoctorSupportedCropItem(**c) for c in get_disease_registry().list_crops()]


@router.get("/diseases", response_model=list[DiseaseKnowledgeItem])
def get_crop_doctor_diseases(
    crop: Optional[str] = Query(default=None),
    model_supported: Optional[bool] = Query(default=None),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    rows = get_disease_registry().list_all(crop=crop, model_supported=model_supported)
    return [DiseaseKnowledgeItem(**r) for r in rows]


@router.get("/diseases/{disease_id}", response_model=DiseaseKnowledgeItem)
def get_crop_doctor_disease_detail(
    disease_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    row = get_disease_registry().get_by_id(disease_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disease entry not found.")
    return DiseaseKnowledgeItem(**row)


@router.get("/model-info", response_model=CropDoctorModelInfoResponse)
def get_crop_doctor_model_info(current_user: Optional[User] = Depends(get_optional_current_user)):
    return CropDoctorModelInfoResponse(**get_crop_doctor_engine().model_info())


@router.get("/health", response_model=CropDoctorHealthResponse)
def get_crop_doctor_health(current_user: Optional[User] = Depends(get_optional_current_user)):
    engine = get_crop_doctor_engine()
    reg = get_disease_registry()
    ai_diag = crop_doctor_service.ai_provider.provider_diagnostics()
    return CropDoctorHealthResponse(
        status="ok",
        local_onnx_ready=engine.is_ready(),
        registry_diseases_count=len(reg.list_all()),
        cloud_vision_configured=bool(
            ai_diag["gemini_configured"] or ai_diag["openai_configured"] or ai_diag["huggingface_vision_configured"]
        ),
    )
