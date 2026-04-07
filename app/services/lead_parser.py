import re
from app.models.lead import Lead
from app.utils.logging_setup import logger
from typing import List, Dict, Any, Optional

class LeadParser:
    """
    Parser service to extract lead information from WhatsApp messages using heuristics and regex.
    Supports Romanian language patterns.
    """
    
    # Simple hardcoded list of bands for V1
    KNOWN_BANDS = ["Showtime", "The Humans", "The Jazz Quartet", "Band One", "The Mood", "Raluca Dan Music"]

    @staticmethod
    def extract_field(text: str, patterns: List[str], ignore_case: bool = True) -> Optional[str]:
        """Helper to extract a field based on multiple regex patterns."""
        flags = re.IGNORECASE if ignore_case else 0
        for pattern in patterns:
            match = re.search(pattern, text, flags)
            if match:
                # Return the first capturing group if it exists, otherwise the whole match
                return match.group(1) if match.groups() else match.group(0)
        return None

    def parse_business_info(self, message: str) -> Dict[str, Any]:
        """
        Extracts specific business fields from a raw message using Romanian patterns.
        """
        info = {
            "event_date": None,
            "city": None,
            "guests": None,
            "budget": None,
            "preferred_band": None
        }

        # 1. Event Date Heuristics (Romanian months/patterns)
        # Patterns like: "20 iulie", "pe 12 august", "14 septembrie 2026"
        date_patterns = [
            r"(\d{1,2}\s+(?:ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie)(?:\s+\d{4})?)",
            r"pe\s+(\d{1,2}\s+(?:ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie)(?:\s+\d{4})?)",
            r"data(?:\s+de)?\s+(\d{1,2}\.\d{1,2}\.\d{2,4})"
        ]
        info["event_date"] = self.extract_field(message, date_patterns)

        # 2. City Heuristics
        # Patterns like: "in Brasov", "la Bucuresti", "in Cluj-Napoca"
        # Also handle short messages that are just the city name (e.g., "Bucuresti")
        city_patterns = [
            r"în\s+([A-Z][a-z]+(?:[- ][A-Z][a-z]+)?)",
            r"in\s+([A-Z][a-z]+(?:[- ][A-Z][a-z]+)?)",
            r"la\s+([A-Z][a-z]+(?:[- ][A-Z][a-z]+)?)"
        ]
        city = self.extract_field(message, city_patterns, ignore_case=False)
        
        # Fallback: if message is very short (1-3 words) and contains a capitalized word that isn't a known month or band
        if not city and len(message.split()) <= 3:
            # Look for a capitalized word that looks like a city
            words = message.split()
            for word in words:
                # Basic city check: Capitalized, at least 3 chars, not in months or bands
                clean_word = word.strip(".,!?:")
                if clean_word.istitle() and len(clean_word) >= 3:
                    months = ["Ianuarie", "Februarie", "Martie", "Aprilie", "Mai", "Iunie", "Iulie", "August", "Septembrie", "Octombrie", "Noiembrie", "Decembrie"]
                    if clean_word not in months and clean_word not in self.KNOWN_BANDS:
                        city = clean_word
                        break
        
        info["city"] = city

        # 3. Guests Heuristics
        # Patterns like: "180 persoane", "150 invitati"
        # Also handle just the number if message is very short
        guests_patterns = [
            r"(\d+)\s+persoane",
            r"(\d+)\s+invitati",
            r"(\d+)\s+oameni"
        ]
        guests_str = self.extract_field(message, guests_patterns)
        
        if not guests_str and len(message.split()) == 1:
            # If message is just a number
            if message.isdigit():
                guests_str = message

        if guests_str:
            try:
                info["guests"] = int(guests_str)
            except ValueError:
                pass

        # 4. Budget Heuristics
        # Patterns like: "3500 euro", "4000€", "5000 lei"
        budget_patterns = [
            r"(\d+)\s*(?:euro|€|lei|ron)",
            r"buget(?:\s+de)?\s+(\d+)"
        ]
        budget = self.extract_field(message, budget_patterns)
        
        if not budget and len(message.split()) == 1:
            # If message is just a number (assuming it's the budget if we already have guests)
            if message.isdigit():
                budget = message
        
        info["budget"] = budget

        # 5. Preferred Band Heuristics
        # Simple match against known bands
        for band in self.KNOWN_BANDS:
            if re.search(rf"\b{re.escape(band)}\b", message, re.IGNORECASE):
                info["preferred_band"] = band
                break
        
        return info

    def parse_from_payload(self, payload: Dict[str, Any]) -> List[Lead]:
        """
        Parses a payload and returns a list of Lead objects with extracted business info.
        """
        leads = []
        
        # 1. Check for real WhatsApp structure
        if "object" in payload and "entry" in payload:
            logger.info("Parsing real WhatsApp payload structure.")
            for entry in payload.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    if "messages" in value:
                        for msg in value.get("messages", []):
                            phone = msg.get("from")
                            message_text = ""
                            if msg.get("type") == "text":
                                message_text = msg.get("text", {}).get("body", "")
                            
                            if phone and message_text:
                                # Extract business info
                                business_info = self.parse_business_info(message_text)
                                logger.info(f"Extracted info: {business_info}")
                                
                                lead = Lead(
                                    phone=phone,
                                    raw_message=message_text,
                                    source="whatsapp",
                                    lead_status="new",
                                    **business_info
                                )
                                leads.append(lead)

        # 2. Check for simple local test structure
        elif "phone" in payload and "message" in payload:
            logger.info("Parsing local test payload structure.")
            message_text = payload["message"]
            business_info = self.parse_business_info(message_text)
            logger.info(f"Extracted info from test: {business_info}")
            
            lead = Lead(
                phone=payload["phone"],
                raw_message=message_text,
                source="whatsapp",
                lead_status="NEW",
                **business_info
            )
            leads.append(lead)
            
        return leads

lead_parser = LeadParser()
