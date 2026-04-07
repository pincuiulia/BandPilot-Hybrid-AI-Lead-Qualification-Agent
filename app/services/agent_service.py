import json
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from app.models.lead import Lead, AgentState
from app.services.calendar_service import calendar_service
from app.services.lead_parser import lead_parser
from app.services.ai_extraction_service import ai_extraction_service
from app.utils.logging_setup import logger

class AgentService:
    """
    Advanced rule-based agent logic with state management and next action decision.
    """

    REQUIRED_FIELDS = {
        "event_date": "data evenimentului",
        "preferred_band": "trupa preferată",
        "city": "orașul",
        "guests": "numărul de invitați",
        "budget": "bugetul estimat"
    }

    async def process_message(
        self, 
        message: str, 
        state: AgentState, 
        history: List[Dict[str, str]],
        active_bands: List[str] = []
    ) -> AgentState:
        """
        Orchestrates AI extraction + Rule-based logic.
        """
        current_lead = state.extracted_data
        state.ai_used = False
        state.ai_raw_output = None
        state.reply_source = "rules_only"
        
        # 1. AI Extraction (if enabled)
        ai_data = None
        if ai_extraction_service.enabled:
            ai_data = await ai_extraction_service.extract_info(
                latest_message=message,
                history=history,
                current_state=current_lead,
                active_bands=active_bands
            )
            if ai_data:
                state.ai_used = True
                state.ai_raw_output = json.dumps(ai_data, ensure_ascii=False)
                logger.info(f"AI Extracted: {ai_data}")
            else:
                if ai_extraction_service.last_error:
                    logger.info(f"AI fallback used. Reason: {ai_extraction_service.last_error}")

        # 2. Rule-based fallback/complement
        rule_data = lead_parser.parse_business_info(message)
        logger.info(f"Rule-based parsed: {rule_data}")

        # 3. SAFE MERGE
        # Priority 1: AI (if available and not null)
        # Priority 2: Rule-based (if not null)
        # Never erase existing good values with nulls
        fields_to_merge = ["lead_name", "event_date", "city", "guests", "budget", "preferred_band", "event_type", "intent"]
        
        for field in fields_to_merge:
            ai_val = ai_data.get(field) if ai_data else None
            rule_val = rule_data.get(field) if field in rule_data else None
            
            # Decide which value to use
            new_val = ai_val if ai_val is not None else rule_val
            
            # Only update if new_val is not None and current field is empty
            if new_val is not None and not getattr(current_lead, field):
                setattr(current_lead, field, new_val)
                logger.info(f"Field '{field}' merged with value: {new_val}")

        # 4. Backend Rules - SOURCE OF TRUTH
        # Re-calculate missing fields, status, calendar check, etc.
        self.update_state(state)

        # 5. Check Calendar if ready (already handled in DebugChatService, but good to keep it consistent)
        # We'll let the orchestrator handle external service calls like Calendar/Sheets for now
        # to keep AgentService focused on logic.

        # 6. Generate Reply Draft
        # Use AI reply_draft if available, otherwise rule-based
        if ai_data and ai_data.get("reply_draft"):
            state.last_agent_reply = ai_data["reply_draft"]
            state.reply_source = "ai_draft_plus_rules"
        else:
            await self.generate_reply(state)
            state.reply_source = "rules_only"

        return state

    def update_state(self, state: AgentState) -> AgentState:
        """
        Updates missing fields, lead status, and decides the next action based on current data.
        """
        lead = state.extracted_data
        
        # 1. Compute missing fields
        state.missing_fields = []
        for field, label in self.REQUIRED_FIELDS.items():
            if not getattr(lead, field):
                state.missing_fields.append(label)

        # 2. Logic for Status and Next Action
        if not lead.event_date:
            state.lead_status = "NEEDS_DATE"
            state.next_action = "ask_for_event_date"
        elif not lead.preferred_band:
            state.lead_status = "NEEDS_BAND"
            state.next_action = "ask_for_preferred_band"
        elif not lead.city:
            state.lead_status = "NEEDS_CITY"
            state.next_action = "ask_for_city"
        elif not lead.guests:
            state.lead_status = "NEEDS_GUESTS"
            state.next_action = "ask_for_guest_count"
        elif not lead.budget:
            state.lead_status = "NEEDS_BUDGET"
            state.next_action = "ask_for_budget"
        else:
            state.lead_status = "READY_FOR_AVAILABILITY_CHECK"
            state.next_action = "check_calendar_availability"

        # 3. Handle Availability results if they exist
        if lead.availability_status == "AVAILABLE":
            if not state.missing_fields:
                state.lead_status = "READY_FOR_OFFER"
                state.next_action = "offer_next_step"
        elif lead.availability_status == "BUSY":
            if state.alternative_bands:
                state.lead_status = "BAND_BUSY"
                state.next_action = "suggest_alternative_bands"
            else:
                state.lead_status = "READY_FOR_HUMAN_HANDOFF"
                state.next_action = "handoff_to_human"
        
        state.updated_at = datetime.now(timezone.utc)
        return state

    async def generate_reply(self, state: AgentState) -> str:
        """
        Generates a natural Romanian reply based on the current next_action.
        """
        lead = state.extracted_data
        if state.meeting_decision == "OFFER_LINK" and state.booking_link:
            if state.ai_used and state.reply_source == "ai_draft_plus_rules" and state.last_agent_reply:
                reply = f"{state.last_agent_reply}\n\nLink programare: {state.booking_link}"
                state.last_agent_reply = reply
                return reply
            reply = f"Perfect, pe baza detaliilor oferite putem merge mai departe cu o discuție scurtă. Îți las aici linkul pentru programare: {state.booking_link}"
            state.last_agent_reply = reply
            state.reply_source = "rules_only"
            return reply
        if state.meeting_decision == "HUMAN_REVIEW":
            reply = "Am notat toate detaliile și revenim foarte curând cu un răspuns exact."
            state.last_agent_reply = reply
            state.reply_source = "rules_only"
            return reply
        action = state.next_action

        replies = {
            "ask_for_event_date": "Sigur! Ca să putem verifica disponibilitatea, ne puteți spune data exactă a evenimentului?",
            "ask_for_preferred_band": "Perfect. Aveți o trupă preferată (ex: Showtime, The Mood) sau doriți să vă recomandăm noi o variantă?",
            "ask_for_city": f"În ce oraș va avea loc evenimentul din data de {lead.event_date}?",
            "ask_for_guest_count": "Aproximativ câte persoane vor fi la eveniment? Ne ajută mult pentru a dimensiona corect echipa tehnică.",
            "ask_for_budget": "Ne puteți spune și un buget orientativ? Astfel vă putem propune varianta de pachet cea mai potrivită.",
            "suggest_alternative_bands": f"Din păcate, trupa {lead.preferred_band} este deja ocupată pe data de {lead.event_date}. Totuși, am verificat și avem disponibile alte variante superbe pentru dvs: {', '.join(state.alternative_bands)}. Doriți să vă trimitem o ofertă pentru una dintre ele?",
            "handoff_to_human": f"Din păcate, trupa {lead.preferred_band} este ocupată pe {lead.event_date}, iar momentan nu am găsit o altă variantă disponibilă automat. Putem continua printr-o verificare manuală a echipei noastre?",
            "offer_next_step": f"Veste bună! Trupa {lead.preferred_band} este disponibilă pe {lead.event_date} în {lead.city}. Putem programa un scurt apel pentru a discuta detaliile finale?",
            "check_calendar_availability": f"Am notat toate detaliile. Verificăm acum disponibilitatea trupei {lead.preferred_band} și revenim imediat!"
        }

        reply = replies.get(action, "Vă mulțumim pentru detalii! Un consultant va analiza solicitarea și va reveni în cel mai scurt timp.")
        state.last_agent_reply = reply
        return reply

agent_service = AgentService()
