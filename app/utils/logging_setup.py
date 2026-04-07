import logging
import sys
from app.config import settings

def setup_logging():
    """
    Configure structured, readable logging.
    Avoids printing secrets by using standard logging levels.
    """
    logging.basicConfig(
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    # Optional: silence noisy third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    
    logger = logging.getLogger("band-leads")
    logger.info("Logging initialized with level %s", settings.LOG_LEVEL)
    return logger

logger = setup_logging()
