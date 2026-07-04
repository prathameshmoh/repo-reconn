"""
Search endpoints. No business logic or HTTP calls here -- only calls into
services.
"""
from fastapi import APIRouter

from app.schemas.search import SearchRequest, SearchResponse
from app.services.search_service import run_search

router = APIRouter(prefix="/api/search", tags=["search"])


@router.post("", response_model=SearchResponse)
async def search_repositories(payload: SearchRequest) -> SearchResponse:
    return await run_search(
        domain=payload.domain,
        description=payload.description,
        filters=payload.filters,
    )
