"""Health endpoint used by the frontend and deployment checks."""

from fastapi import APIRouter

from app.config import settings
from app.schemas.invoice import HealthResponse
from app.services.ocr_service import is_ocr_available


router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        ai_configured=settings.ai_is_configured,
        ocr_configured=is_ocr_available(),
        extraction_fallback="Demo mode: local rule parser when no LLM API key is configured.",
    )
