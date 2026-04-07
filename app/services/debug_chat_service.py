from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from app.models.lead import Lead, AgentState
from app.services.lead_parser import lead_parser
from app.services.calendar_service import calendar_service
from app.services.sheets_service import sheets_service
from app.services.agent_service import agent_service
from app.services.meeting_qualification_service import meeting_qualification_service
from app.utils.logging_setup import logger

class DebugChatService:
    """
    Manages structured AgentState and conversation history across messages.
    """
    def __init__(self):
        # Dict keyed by conversation_id
        # { "+407...": { "history": [], "state": AgentState } }
        self._conversations: Dict[str, Dict[str, Any]] = {}

    def get_conversation(self, conversation_id: str) -> Dict[str, Any]:
        """Returns the full conversation container (history + state)."""
        if conversation_id not in self._conversations:
            initial_lead = Lead(phone=conversation_id, raw_message="", source="debug_chat")
            self._conversations[conversation_id] = {
                "history": [],
                "state": AgentState(
                    conversation_id=conversation_id,
                    extracted_data=initial_lead
                )
            }
        return self._conversations[conversation_id]

    async def process_message(
        self, 
        conversation_id: str, 
        message: str, 
        save_to_sheet: bool = False, 
        calendar_check: bool = True
    ) -> Dict[str, Any]:
        """
        Processes a new user message, MERGES state, and runs agent logic.
        """
        conv = self.get_conversation(conversation_id)
        history = conv["history"]
        agent_state = conv["state"]
        current_lead = agent_state.extracted_data

        # 1. Add user message to history
        history.append({
            "role": "user",
            "content": message,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

        current_lead.raw_message = message # Keep last raw message for reference

        active_band_records = await calendar_service.get_active_bands()
        active_bands = [
            str(r.get("band_name")).strip()
            for r in (active_band_records or [])
            if isinstance(r, dict) and r.get("band_name")
        ]
        
        # 3. Process message with Agent Service (AI + Rules)
        await agent_service.process_message(
            message=message,
            state=agent_state,
            history=history,
            active_bands=active_bands
        )

        # 4. Check calendar if enabled and band/date are ready
        if calendar_check and current_lead.preferred_band and current_lead.event_date:
            logger.info(f"State Check: Running availability for {current_lead.preferred_band}")
            availability = await calendar_service.check_band_availability(
                current_lead.preferred_band, 
                current_lead.event_date
            )
            current_lead.availability_status = availability["status"]
            current_lead.matched_calendar_id = availability["calendar_id"]
            agent_state.availability_status = availability["status"]
            agent_state.matched_calendar_id = availability["calendar_id"]

            # 4.1 If preferred band is BUSY, find alternatives
            if availability["status"] == "BUSY":
                logger.info(f"State Check: {current_lead.preferred_band} is BUSY. Finding alternatives.")
                alternatives = await calendar_service.find_alternatives(
                    excluded_band=current_lead.preferred_band,
                    event_date_str=current_lead.event_date
                )
                agent_state.alternative_bands = alternatives
                if alternatives:
                    agent_state.recommendation_reason = f"Trupa {current_lead.preferred_band} este ocupată."
                else:
                    agent_state.recommendation_reason = "Nicio altă trupă disponibilă automat."
            else:
                # Clear alternatives if band becomes available (e.g. date changed)
                agent_state.alternative_bands = []
                agent_state.recommendation_reason = None

        meeting_qualification_service.evaluate(agent_state)
        reply = agent_state.last_agent_reply
        if agent_state.meeting_decision in ["OFFER_LINK", "HUMAN_REVIEW"]:
            reply = await agent_service.generate_reply(agent_state)

        # 6. Add assistant reply to history
        history.append({
            "role": "assistant",
            "content": reply,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

        # 7. Save to sheet if requested
        if save_to_sheet:
            await sheets_service.append_lead(current_lead)

        return {
            "history": history,
            "state": agent_state.model_dump(),
            "extracted_data": current_lead.model_dump(),
            "missing_fields": agent_state.missing_fields,
            "lead_status": agent_state.lead_status,
            "next_action": agent_state.next_action,
            "reply": reply,
            "ai_used": agent_state.ai_used,
            "ai_raw_output": agent_state.ai_raw_output,
            "reply_source": agent_state.reply_source,
            "meeting_offer_eligible": agent_state.meeting_offer_eligible,
            "meeting_decision": agent_state.meeting_decision,
            "booking_link": agent_state.booking_link,
            "booking_reason": agent_state.booking_reason,
            "booking_confidence": agent_state.booking_confidence,
            "booking_readiness_score": agent_state.booking_readiness_score,
            "lead_readiness_signals": agent_state.lead_readiness_signals,
            "blockers_for_booking": agent_state.blockers_for_booking
        }

    def reset_conversation(self, conversation_id: str):
        """Clears the conversation history and state."""
        if conversation_id in self._conversations:
            del self._conversations[conversation_id]
            logger.info(f"Conversation {conversation_id} reset.")

debug_chat_service = DebugChatService()
