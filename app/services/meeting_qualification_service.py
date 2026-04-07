from typing import List, Dict, Any
from app.models.lead import AgentState
from app.config import settings
from app.utils.logging_setup import logger

class MeetingQualificationService:
    def _parse_budget_value(self, budget_raw: str) -> int:
        if not budget_raw:
            return 0
        s = "".join(ch for ch in budget_raw if ch.isdigit())
        try:
            return int(s) if s else 0
        except Exception:
            return 0

    def _has_strong_intent(self, state: AgentState) -> bool:
        intent = (state.extracted_data.intent or "").lower()
        if intent in ["provide_details", "request_info"]:
            pass
        text = (state.extracted_data.raw_message or "").lower()
        phrases = [
            "putem vorbi",
            "vreau sa discutam",
            "când putem stabili un apel",
            "cand putem stabili un apel",
            "vreau oferta",
            "dorim o ofertă",
            "dorim o oferta",
            "suntem interesați",
            "suntem interesati"
        ]
        return any(p in text for p in phrases) or intent in ["provide_details"]

    def evaluate(self, state: AgentState) -> AgentState:
        signals: List[str] = []
        blockers: List[str] = []
        score = 0

        lead = state.extracted_data
        budget_val = self._parse_budget_value(lead.budget or "")
        threshold = settings.BOOKING_BUDGET_THRESHOLD or 7000
        critical_labels = {"data evenimentului", "orașul", "trupa preferată", "bugetul estimat"}
        critical_missing_count = len([lbl for lbl in (state.missing_fields or []) if lbl in critical_labels])
        has_any_details = any([lead.event_date, lead.city, lead.guests, lead.budget, lead.preferred_band, lead.event_type])

        if state.availability_status == "AVAILABLE":
            score += 30
            signals.append("Trupa preferată disponibilă")
        elif state.availability_status == "BUSY":
            score -= 30
            blockers.append("Trupa preferată ocupată")
            if not state.alternative_bands:
                score -= 20
                blockers.append("Nu există alternative disponibile")

        if lead.event_date:
            score += 15
            signals.append("Data evenimentului definită")
        else:
            blockers.append("Lipsește data evenimentului")

        if lead.city:
            score += 10
            signals.append("Oraș definit")
        else:
            blockers.append("Lipsește orașul")

        if lead.guests:
            score += 5
            signals.append("Număr invitați prezent")
        else:
            blockers.append("Lipsește numărul de invitați")

        if lead.preferred_band:
            score += 10
            signals.append("Trupă preferată prezentă")
        else:
            blockers.append("Lipsește trupa preferată")

        if budget_val >= threshold:
            score += 25
            signals.append("Buget compatibil")
        elif budget_val == 0:
            blockers.append("Buget neclar")
        elif budget_val < int(threshold * 0.6):
            score -= 15
            blockers.append("Buget probabil insuficient")

        if self._has_strong_intent(state):
            score += 25
            signals.append("Intent puternic pentru discuție")

        if state.missing_fields:
            if any(lbl in state.missing_fields for lbl in ["data evenimentului", "orașul", "trupa preferată", "bugetul estimat"]):
                score -= 15
                blockers.append("Lipsesc câmpuri critice")

        if state.next_action == "handoff_to_human" or state.lead_status == "READY_FOR_HUMAN_HANDOFF":
            state.meeting_decision = "HUMAN_REVIEW"
            state.meeting_offer_eligible = False
            state.booking_link = None
            state.booking_reason = "Caz marcat pentru preluare umană"
            state.booking_confidence = "LOW"
            state.booking_readiness_score = max(score, 0)
            state.lead_readiness_signals = signals
            state.blockers_for_booking = blockers
            logger.info("Meeting decision: HUMAN_REVIEW (handoff requested)")
            return state

        score = max(min(score, 100), 0)
        confidence = "HIGH" if score >= 70 else "MEDIUM" if score >= 50 else "LOW"

        decision = "WAIT_FOR_MORE_INFO"
        booking_reason = "Mai sunt necesare detalii înainte de a propune o discuție."

        if not has_any_details:
            decision = "WAIT_FOR_MORE_INFO"
            booking_reason = "Lead la început (salut/intro) — colectăm întâi detalii de bază."
        elif state.availability_status == "BUSY" and not state.alternative_bands:
            decision = "HUMAN_REVIEW"
            booking_reason = "Trupa preferată este ocupată și nu există alternative disponibile automat."
        elif critical_missing_count >= 2:
            decision = "WAIT_FOR_MORE_INFO"
            booking_reason = "Lead promițător, dar lipsesc detalii critice."
        elif score < 40 and state.missing_fields:
            decision = "WAIT_FOR_MORE_INFO"
            booking_reason = "Avem nevoie de mai mult context ca să recomandăm un apel."
        elif state.availability_status == "AVAILABLE" and budget_val >= threshold and len(state.missing_fields) <= 1 and self._has_strong_intent(state) and score >= 60:
            decision = "OFFER_LINK"
            booking_reason = "Lead calificat: disponibilitate + buget + intent."
        elif score >= 70 and not state.missing_fields and budget_val > 0:
            decision = "OFFER_LINK"
            booking_reason = "Lead complet și suficient de pregătit pentru apel."
        else:
            decision = "HUMAN_REVIEW"
            booking_reason = "Caz ambiguu sau sensibil comercial; preferăm verificare umană."

        booking_link = None
        if decision == "OFFER_LINK":
            if budget_val >= threshold and confidence == "HIGH" and settings.PREMIUM_BOOKING_LINK:
                booking_link = settings.PREMIUM_BOOKING_LINK
                booking_reason = "Buget și disponibilitate compatibile; lead pregătit"
            elif settings.STANDARD_BOOKING_LINK:
                booking_link = settings.STANDARD_BOOKING_LINK
                booking_reason = "Lead promițător și detalii suficiente"
            else:
                decision = "WAIT_FOR_MORE_INFO"
                booking_reason = "Nu există link configurat"

        state.meeting_offer_eligible = decision == "OFFER_LINK" and booking_link is not None
        state.meeting_decision = decision
        state.booking_link = booking_link
        state.booking_reason = booking_reason
        state.booking_confidence = confidence
        state.booking_readiness_score = score
        state.lead_readiness_signals = signals
        state.blockers_for_booking = blockers

        logger.info(f"Meeting evaluation: score={score}, decision={decision}, confidence={confidence}, link={'yes' if booking_link else 'no'}")
        if blockers:
            logger.info(f"Booking blockers: {', '.join(blockers)}")
        if signals:
            logger.info(f"Booking positive signals: {', '.join(signals)}")

        return state

meeting_qualification_service = MeetingQualificationService()
