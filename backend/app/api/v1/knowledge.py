from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_optional_current_user
from app.db.models import User
from app.schemas.api_schemas import KnowledgeArticle
from app.services.knowledge_service import list_knowledge_articles

router = APIRouter(prefix="/knowledge", tags=["Farming Knowledge Assistant"])


@router.get("", response_model=list[KnowledgeArticle])
def get_knowledge_articles(
    category: Optional[str] = Query(default=None),
    query: Optional[str] = Query(default=None),
    lang: str = Query(default="en"),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    return [
        KnowledgeArticle(**a)
        for a in list_knowledge_articles(category=category, query=query, language_code=lang)
    ]
