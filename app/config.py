from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BASE_DIR / ".env"

class Settings(BaseSettings):
    # WhatsApp Webhook Verification Token
    VERIFY_TOKEN: str = "your_verify_token_here"

    # WhatsApp API Credentials
    WHATSAPP_ACCESS_TOKEN: Optional[str] = None
    WHATSAPP_PHONE_NUMBER_ID: Optional[str] = None

    # Google Integration
    GOOGLE_SHEETS_SPREADSHEET_ID: Optional[str] = None
    GOOGLE_SHEETS_WORKSHEET_NAME: str = "Leads"
    GOOGLE_SERVICE_ACCOUNT_FILE: Optional[str] = None

    # App Configuration
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    PROJECT_NAME: str = "Band Leads V1"

    # AI Configuration
    AI_ENABLED: bool = False
    LLM_API_KEY: Optional[str] = None
    LLM_MODEL: str = "gpt-4o"
    AI_PROVIDER: str = "openai"
    AI_TIMEOUT_SECONDS: int = 25
    PREMIUM_BOOKING_LINK: Optional[str] = None
    STANDARD_BOOKING_LINK: Optional[str] = None
    BOOKING_BUDGET_THRESHOLD: int = 7000

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        extra="ignore",
        env_file_encoding='utf-8'
    )

settings = Settings()
