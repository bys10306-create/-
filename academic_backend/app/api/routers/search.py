from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routers.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.search import SearchHitResponse, SearchResponse
from app.services.search_service import SCOPE_ALL, SCOPES, SearchService

router = APIRouter(prefix="/search", tags=["Search"])


@router.get("", response_model=SearchResponse)
async def search(
    q: str = Query(..., min_length=1, max_length=200),
    scope: str = Query(SCOPE_ALL),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search published courses and the user's own exam papers.

    Results are ranked: a title match beats a description match, which beats a
    match inside generated AI content.
    """
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if scope not in SCOPES:
        raise HTTPException(
            status_code=400,
            detail=f"scope must be one of: {', '.join(sorted(SCOPES))}",
        )

    hits = SearchService(db).search(q, current_user, scope=scope, limit=limit)
    return SearchResponse(
        query=q,
        scope=scope,
        total=len(hits),
        results=[
            SearchHitResponse(
                kind=hit.kind,
                id=hit.id,
                title=hit.title,
                snippet=hit.snippet,
                link=hit.link,
                is_published=hit.is_published,
                created_at=hit.created_at,
                status=hit.status,
            )
            for hit in hits
        ],
    )
