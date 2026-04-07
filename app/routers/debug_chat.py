from fastapi import APIRouter, HTTPException, Request, Body
from fastapi.responses import HTMLResponse
from app.services.debug_chat_service import debug_chat_service
from app.services.agent_service import agent_service
from app.utils.logging_setup import logger
from typing import Dict, Any, Optional
import os

router = APIRouter(prefix="/debug")

@router.get("/chat-ui", response_class=HTMLResponse)
async def get_chat_ui():
    """
    Serves the debug chat UI HTML file.
    """
    template_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "debug_chat.html")
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        logger.error(f"Failed to load chat UI template: {e}")
        return f"<html><body><h1>Error loading Chat UI</h1><p>{str(e)}</p></body></html>"

@router.post("/chat")
async def post_debug_chat(
    conversation_id: str = Body(...),
    message: str = Body(...),
    save_to_sheet: bool = Body(False),
    calendar_check: bool = Body(True)
):
    """
    Processes a debug chat message and returns the full structured state.
    """
    try:
        result = await debug_chat_service.process_message(
            conversation_id=conversation_id,
            message=message,
            save_to_sheet=save_to_sheet,
            calendar_check=calendar_check
        )
        return result
    except Exception as e:
        logger.error(f"Debug chat processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/chat/{conversation_id}")
async def get_chat_history(conversation_id: str):
    """
    Returns the conversation history and current structured state.
    """
    conv = debug_chat_service.get_conversation(conversation_id)
    state = conv["state"]
    return {
        "history": conv["history"],
        "state": state.model_dump(),
        "extracted_data": state.extracted_data.model_dump(),
        "missing_fields": state.missing_fields,
        "lead_status": state.lead_status,
        "next_action": state.next_action,
        "ai_used": state.ai_used,
        "ai_raw_output": state.ai_raw_output,
        "reply_source": state.reply_source,
        "meeting_offer_eligible": state.meeting_offer_eligible,
        "meeting_decision": state.meeting_decision,
        "booking_link": state.booking_link,
        "booking_reason": state.booking_reason,
        "booking_confidence": state.booking_confidence,
        "booking_readiness_score": state.booking_readiness_score,
        "lead_readiness_signals": state.lead_readiness_signals,
        "blockers_for_booking": state.blockers_for_booking
    }

@router.post("/chat/reset")
async def reset_chat(conversation_id: str = Body(..., embed=True)):
    """
    Resets both history and structured state for a given ID.
    """
    debug_chat_service.reset_conversation(conversation_id)
    return {"status": "success", "message": f"Conversation {conversation_id} and state cleared."}
