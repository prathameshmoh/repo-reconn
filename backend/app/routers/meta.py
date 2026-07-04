from fastapi import APIRouter

from app.core.config import get_settings
from app.core.database import db_available
from app.schemas.search import HealthCheckResponse

router = APIRouter(prefix="/api/meta", tags=["meta"])
settings = get_settings()


@router.get("/health", response_model=HealthCheckResponse)
async def health_check() -> HealthCheckResponse:
    return HealthCheckResponse(
        status="ok",
        database_available=db_available,
        groq_configured=bool(settings.GROQ_API_KEY),
        github_token_configured=bool(settings.GITHUB_TOKEN),
        embedding_model=settings.EMBEDDING_MODEL,
    )
