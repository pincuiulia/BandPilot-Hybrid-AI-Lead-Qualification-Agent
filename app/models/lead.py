from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime, timezone
from typing import Optional, List

class Lead(BaseModel):
    """
    Internal lead schema for storing and processing lead information.
    """
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = "whatsapp"
    lead_name: Optional[str] = None
    phone: str
    raw_message: str
    event_date: Optional[str] = None
    city: Optional[str] = None
    guests: Optional[int] = None
    budget: Optional[str] = None
    preferred_band: Optional[str] = None
    event_type: Optional[str] = None
    intent: Optional[str] = None
    availability_status: Optional[str] = "pending"
    matched_calendar_id: Optional[str] = None
    lead_status: str = "new"
    notes: Optional[str] = None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "lead_name": "John Doe",
                "phone": "1234567890",
                "raw_message": "Hi, I'm interested in booking a band for my wedding on July 4th.",
                "event_date": "2024-07-04",
                "city": "New York",
                "guests": 150,
                "budget": "5000",
                "preferred_band": "The Jazz Quartet"
            }
        }
    )

class AgentState(BaseModel):
    """
    State tracking for the conversational agent.
    """
    conversation_id: str
    extracted_data: Lead
    missing_fields: List[str] = []
    lead_status: str = "NEW"
    availability_status: str = "UNKNOWN"
    matched_calendar_id: Optional[str] = None
    alternative_bands: List[str] = []
    recommendation_reason: Optional[str] = None
    next_action: str = "ask_for_info"
    last_agent_reply: Optional[str] = None
    ai_used: bool = False
    ai_raw_output: Optional[str] = None
    reply_source: str = "rules_only"
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    meeting_offer_eligible: bool = False
    meeting_decision: Optional[str] = None
    booking_link: Optional[str] = None
    booking_reason: Optional[str] = None
    booking_confidence: Optional[str] = None
    booking_readiness_score: int = 0
    lead_readiness_signals: List[str] = []
    blockers_for_booking: List[str] = []
