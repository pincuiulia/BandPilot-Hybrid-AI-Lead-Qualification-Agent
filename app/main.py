from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from app.config import settings
from app.routers import health, webhook, debug_chat
from app.utils.logging_setup import logger

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan event handler for application startup and shutdown.
    """
    logger.info("Application starting up...")
    yield
    logger.info("Application shutting down...")

def create_app() -> FastAPI:
    """
    Initializes the FastAPI application and includes routers.
    """
    app = FastAPI(
        title=settings.PROJECT_NAME,
        description="WhatsApp lead intake system for event bands agency.",
        version="1.0.0",
        lifespan=lifespan
    )

    # Include Routers
    app.include_router(health.router)
    app.include_router(webhook.router)
    app.include_router(debug_chat.router)

    return app

app = create_app()

if __name__ == "__main__":
    # Run the application locally
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )
