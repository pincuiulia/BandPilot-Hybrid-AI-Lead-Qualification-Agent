import json
from typing import Dict, Any, List, Optional
import httpx
from openai import OpenAI
from app.config import settings, Settings, ENV_FILE
from app.models.lead import Lead
from app.utils.logging_setup import logger

class AIExtractionService:
    """
    Service for AI-assisted extraction and reasoning using an LLM.
    """

    def __init__(self):
        self.enabled = settings.AI_ENABLED
        self.api_key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL
        self.provider = settings.AI_PROVIDER
        self.timeout_seconds = settings.AI_TIMEOUT_SECONDS
        self.last_error: Optional[str] = None
        
        if self.enabled and self.provider not in {"openai", "gemini"}:
            logger.warning(f"AI_PROVIDER={self.provider} is not supported. Supported providers: openai, gemini. AI extraction will be disabled.")
            self.enabled = False

        if self.enabled and not self.api_key:
            logger.warning("AI_ENABLED is True but LLM_API_KEY is missing. AI extraction will be disabled.")
            self.enabled = False

        if self.enabled:
            self.client = OpenAI(api_key=self.api_key) if self.provider == "openai" else None
        else:
            self.client = None

    def _reload_runtime_settings(self) -> None:
        """
        Reload settings from .env at runtime (useful in local debug so you don't need to restart).
        """
        try:
            fresh = Settings(_env_file=str(ENV_FILE))
        except Exception as e:
            logger.warning(f"Failed to reload .env settings at runtime: {e}")
            return

        enabled = fresh.AI_ENABLED
        provider = fresh.AI_PROVIDER
        api_key = fresh.LLM_API_KEY
        model = fresh.LLM_MODEL
        timeout_seconds = fresh.AI_TIMEOUT_SECONDS

        if enabled and provider not in {"openai", "gemini"}:
            enabled = False

        if enabled and not api_key:
            enabled = False

        needs_client_rebuild = (
            enabled != self.enabled
            or provider != self.provider
            or api_key != self.api_key
        )

        self.enabled = enabled
        self.provider = provider
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

        if needs_client_rebuild:
            self.client = OpenAI(api_key=self.api_key) if (self.enabled and self.provider == "openai") else None

    def get_prompt(self, 
                   latest_message: str, 
                   history: List[Dict[str, str]], 
                   current_state: Lead, 
                   active_bands: List[str]) -> str:
        """
        Generates the prompt for the LLM.
        """
        bands_list = ", ".join(active_bands)
        
        # Convert history to a readable string
        history_str = ""
        for msg in history[-5:]: # Last 5 messages for context
            role = "User" if msg["role"] == "user" else "Assistant"
            history_str += f"{role}: {msg['content']}\n"

        prompt = f"""
Ești un asistent virtual pentru o agenție de trupe de evenimente (nunti, botezuri, evenimente corporate).
Sarcina ta este să extragi informații structurate dintr-un mesaj în limba română și să propui următorii pași.

CONTEXT:
- Trupe active disponibile: [{bands_list}]
- Starea curentă a lead-ului: {current_state.model_dump_json()}
- Istoric conversație recentă:
{history_str}

MESAJ NOU DE LA UTILIZATOR:
"{latest_message}"

INSTRUCȚIUNI:
1. Extrage câmpurile: lead_name, event_date, city, guests (număr), budget, preferred_band, event_type.
2. Fii conservator: dacă o informație nu este clară, las-o null. Nu inventa detalii.
3. Identifică 'intent' (ex: "request_info", "provide_details", "greeting", "unknown").
4. 'missing_fields' trebuie să conțină etichetele câmpurilor obligatorii care lipsesc (data evenimentului, trupa preferată, orașul, numărul de invitați, bugetul).
5. 'suggested_next_action': ce ar trebui să întrebe asistentul în pasul următor.
6. 'reply_draft': un draft de răspuns natural, prietenos, în limba română, care să ceară politicos informațiile lipsă sau să confirme primirea detaliilor.
7. Dacă trupa menționată de utilizator nu este în lista de trupe active, notează asta în 'preferred_band' dar menționează în 'notes' că nu este o trupă oficială.

IMPORTANTE:
- Returnează EXCLUSIV un obiect JSON valid.
- Nu include explicații în afara JSON-ului.
- Limba de comunicare este Româna.

SCHEMA JSON AȘTEPTATĂ:
{{
    "lead_name": string or null,
    "event_date": string or null (format YYYY-MM-DD dacă e posibil, altfel text),
    "city": string or null,
    "guests": integer or null,
    "budget": string or null,
    "preferred_band": string or null,
    "event_type": string or null (ex: "nunta", "botez", "corporate"),
    "intent": string,
    "missing_fields": [string],
    "suggested_next_action": string,
    "reply_draft": string,
    "notes": string or null
}}
"""
        return prompt

    def _extract_json_from_text(self, text: str) -> Optional[str]:
        if not text:
            return None
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        return text[start : end + 1]

    def _validate_and_normalize(self, data: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(data, dict):
            return None

        allowed_keys = {
            "lead_name",
            "event_date",
            "city",
            "guests",
            "budget",
            "preferred_band",
            "event_type",
            "intent",
            "missing_fields",
            "suggested_next_action",
            "reply_draft",
            "notes",
        }

        normalized: Dict[str, Any] = {k: data.get(k) for k in allowed_keys}

        if normalized.get("guests") is not None and not isinstance(normalized["guests"], int):
            try:
                normalized["guests"] = int(str(normalized["guests"]).strip())
            except Exception:
                normalized["guests"] = None

        for key in ["lead_name", "event_date", "city", "budget", "preferred_band", "event_type", "intent", "suggested_next_action", "reply_draft", "notes"]:
            if normalized.get(key) is not None and not isinstance(normalized[key], str):
                normalized[key] = str(normalized[key])

        missing_fields = normalized.get("missing_fields")
        if missing_fields is None:
            normalized["missing_fields"] = []
        elif isinstance(missing_fields, list):
            normalized["missing_fields"] = [str(x) for x in missing_fields if x is not None]
        else:
            normalized["missing_fields"] = [str(missing_fields)]

        if not normalized.get("intent"):
            normalized["intent"] = "unknown"

        if not normalized.get("reply_draft"):
            normalized["reply_draft"] = ""

        return normalized

    async def _call_openai(self, prompt: str, latest_message: str) -> Optional[str]:
        if not self.client:
            return None
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "Ești un expert în extragerea de date structurate din mesaje în limba română."},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )
        return response.choices[0].message.content

    async def _call_gemini(self, prompt: str) -> Optional[str]:
        model_path = self.model if self.model.startswith("models/") else f"models/{self.model}"
        url = f"https://generativelanguage.googleapis.com/v1beta/{model_path}:generateContent"
        headers = {"content-type": "application/json"}
        payload = {
            "systemInstruction": {
                "parts": [
                    {
                        "text": "Ești un expert în extragerea de date structurate din mesaje în limba română. Returnează DOAR JSON valid."
                    }
                ]
            },
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }

        timeout = httpx.Timeout(self.timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(url, params={"key": self.api_key or ""}, headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()

        candidates = data.get("candidates") or []
        if not candidates:
            return None
        content = (candidates[0].get("content") or {})
        parts = content.get("parts") or []
        if not parts:
            return None
        text = parts[0].get("text")
        return text

    async def extract_info(self, 
                           latest_message: str, 
                           history: List[Dict[str, str]], 
                           current_state: Lead, 
                           active_bands: List[str]) -> Optional[Dict[str, Any]]:
        """
        Calls the LLM to extract information from the message.
        """
        self._reload_runtime_settings()
        self.last_error = None

        if not self.enabled:
            return None

        prompt = self.get_prompt(latest_message, history, current_state, active_bands)
        
        try:
            logger.info(f"Calling AI extraction (provider={self.provider}, model={self.model}) for message: {latest_message[:50]}...")
            if self.provider == "openai":
                raw_content = await self._call_openai(prompt, latest_message)
            elif self.provider == "gemini":
                raw_content = await self._call_gemini(prompt)
            else:
                return None

            logger.debug(f"AI raw output: {raw_content}")

            if not raw_content:
                return None

            json_text = raw_content if raw_content.lstrip().startswith("{") else self._extract_json_from_text(raw_content)
            if not json_text:
                logger.warning("AI response did not contain a JSON object.")
                return None

            parsed = json.loads(json_text)
            validated = self._validate_and_normalize(parsed)
            if not validated:
                logger.warning("AI JSON failed validation. Falling back to rules.")
                return None

            return validated

        except httpx.HTTPStatusError as e:
            body_preview = ""
            try:
                body_preview = (e.response.text or "")[:800]
            except Exception:
                body_preview = ""
            self.last_error = f"HTTP {e.response.status_code}: {body_preview}"
            logger.error(f"AI extraction failed: {self.last_error}")
            return None
        except Exception as e:
            self.last_error = str(e)
            logger.error(f"AI extraction failed: {self.last_error}")
            return None

ai_extraction_service = AIExtractionService()
