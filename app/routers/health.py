from fastapi import APIRouter
from app.config import settings

router = APIRouter()

@router.get("/")
async def root():
    """
    Simple root endpoint for health check or welcome message.
    """
    return {
        "status": "online",
        "project": settings.PROJECT_NAME,
        "version": "1.0.0"
    }

@router.get("/health")
async def health():
    """
    Detailed health endpoint for monitoring service status.
    """
    return {
        "status": "healthy",
        "service": "backend-api",
        "components": {
            "database": "not_implemented",
            "google_sheets": "placeholder",
            "google_calendar": "placeholder"
        }
    }
