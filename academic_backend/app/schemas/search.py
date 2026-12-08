from typing import List, Optional

from pydantic import BaseModel, Field


class SearchHitResponse(BaseModel):
    kind: str
    id: int
    title: str
    snippet: str
    link: str
    is_published: bool
    created_at: Optional[str] = None
    status: Optional[str] = None


class SearchResponse(BaseModel):
    query: str
    scope: str
    total: int
    results: List[SearchHitResponse] = []


class SearchSuggestionsResponse(BaseModel):
    """Short list used for the header dropdown."""

    query: str
    suggestions: List[str] = []
