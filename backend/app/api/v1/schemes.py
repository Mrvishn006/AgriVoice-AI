from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.db.models import User
from app.schemas.api_schemas import GovernmentScheme
from app.services.scheme_service import list_schemes

router = APIRouter(prefix="/schemes", tags=["Government Scheme Navigator"])


@router.get("", response_model=list[GovernmentScheme])
def get_government_schemes(
    category: Optional[str] = Query(default=None),
    query: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
):
    return [GovernmentScheme(**s) for s in list_schemes(category=category, query=query)]
