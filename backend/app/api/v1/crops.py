from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_optional_current_user
from app.db.database import get_db
from app.db.models import CropInfo, User
from app.schemas.api_schemas import CropInfoItem

router = APIRouter(prefix="/crops", tags=["Crop Information"])


@router.get("", response_model=list[CropInfoItem])
def list_crops(
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(CropInfo).order_by(CropInfo.name_en.asc()).all()
    return [
        CropInfoItem(
            crop_key=c.crop_key,
            name_en=c.name_en,
            name_te=c.name_te,
            name_hi=c.name_hi,
            season=c.season,
            water_requirement_mm=c.water_requirement_mm,
            ideal_soil=c.ideal_soil,
            common_diseases=c.common_diseases or [],
            cultivation_summary=c.cultivation_summary,
        )
        for c in rows
    ]
