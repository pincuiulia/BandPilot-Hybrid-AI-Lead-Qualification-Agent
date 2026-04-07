# Band Leads V1 (local) — Hybrid AI + Rules Intake Agent

This repo is a local, testable “WhatsApp-style” lead intake agent for an event bands agency (weddings / corporate events).

## Why this project matters

Most "AI sales agents" are just chat wrappers around an LLM.
This project explores a safer, more reliable architecture for business automation:

- AI for language understanding
- deterministic backend rules for business-critical decisions
- tool usage (calendar, sheets, booking logic)
- human handoff and approval flow
- local simulation before real-world deployment

The result is a more trustworthy lead intake agent that can be iterated safely before production rollout.

## What makes this an agent

This project is not just a chatbot.

It behaves as an agent because it:
- maintains structured conversation state
- extracts and merges information across turns
- determines missing business-critical fields
- uses external tools (Google Sheets / Google Calendar)
- evaluates lead readiness
- decides whether to:
  - continue automatically
  - wait for more info
  - offer a booking link
  - or hand off to a human

## Decision flow

1. Receive message
2. Parse with rules
3. Optionally enrich with AI extraction
4. Merge into structured conversation state
5. Compute missing fields and lead status
6. Run calendar availability check if ready
7. Recommend alternative bands if needed
8. Evaluate meeting readiness
9. Decide:
   - continue
   - offer booking link
   - or hand off to human

The key idea is **hybrid orchestration**:
- **AI assists** with messy Romanian text understanding + extraction + optional reply drafting.
- **Backend rules remain the source of truth** for business-critical decisions:
  - lead status & missing fields
  - calendar checks & alternative bands
  - next action selection
  - meeting booking link eligibility (offer / wait / human review)

## Safety & scope
- No real WhatsApp sending (debug simulator only).
- No automatic meeting creation.
- No autonomous actions: AI never triggers business-critical actions directly.
- Secrets are read from `.env` only (never hardcoded).

## Agent behavior (high level)
1) **Message intake + state**  
   Each conversation has a persistent `AgentState` keyed by `conversation_id`.

2) **Hybrid extraction**  
   - `lead_parser` (rules/regex) extracts structured values as a stable fallback.
   - `ai_extraction_service` calls an LLM (Gemini/OpenAI) to extract fields from messy Romanian messages, returning strict JSON.
   - Safe merge: never overwrites known-good fields with null/empty values.

3) **Rules-driven decisioning (source of truth)**  
   - Missing required fields → ask the next best question.
   - If ready → optionally run calendar availability and recommend alternatives if BUSY.

4) **Meeting qualification (safe backend logic)**  
   The backend computes a booking readiness score + decision:
   - `OFFER_LINK` (only when the lead is truly qualified)
   - `WAIT_FOR_MORE_INFO`
   - `HUMAN_REVIEW` (commercially sensitive / ambiguous / blocked)

## Quick start
```bash
cd band-leads-v1
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
./venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

UI (debug chat simulator):
- http://localhost:8000/debug/chat-ui

Health:
- http://localhost:8000/health

## Environment config (.env)
```bash
cp .env.example .env
```

Minimal useful settings:
- AI:
  - `AI_ENABLED=true`
  - `AI_PROVIDER=gemini`
  - `LLM_API_KEY=...`
  - `LLM_MODEL=gemini-2.5-flash`
  - `AI_TIMEOUT_SECONDS=25`
- Booking links:
  - `PREMIUM_BOOKING_LINK=...`
  - `STANDARD_BOOKING_LINK=...`
  - `BOOKING_BUDGET_THRESHOLD=7000`

## Debug API usage
Reset a conversation:
```bash
curl -s http://localhost:8000/debug/chat/reset \
  -H 'Content-Type: application/json' \
  -d '{"conversation_id":"+40700000123"}'
```

Send a message:
```bash
curl -s http://localhost:8000/debug/chat \
  -H 'Content-Type: application/json' \
  -d '{"conversation_id":"+40700000123","message":"Wedding on 20.07.2027 in Bucharest, 200 guests, budget 8000 EUR, The Mood. Can we schedule a call?","save_to_sheet":false,"calendar_check":false}' \
| python -m json.tool
```

Key fields to watch in the response:
- `lead_status`, `next_action`, `missing_fields`
- `ai_used`, `reply_source`
- `meeting_decision`, `booking_link`, `booking_readiness_score`, `booking_confidence`
- `lead_readiness_signals`, `blockers_for_booking`

## Local test scenarios (UI)
- Greeting only: “buna” → should ask for missing details (no link)
- Partial details: “Vrem The Mood, buget 4000 euro” → usually WAIT_FOR_MORE_INFO
- Qualified + ready: “Nunta 20.07.2027 București, 200 invitați, buget 8000 euro, The Mood. Putem stabili un apel?” → OFFER_LINK (+ booking link)

## Code map (agent-focused)
- `app/services/lead_parser.py` — rules extraction fallback
- `app/services/ai_extraction_service.py` — LLM call + strict JSON validation
- `app/services/agent_service.py` — state orchestration + next action + reply selection
- `app/services/calendar_service.py` — availability + alternatives
- `app/services/meeting_qualification_service.py` — booking decision scoring + link selection
- `app/services/debug_chat_service.py` — in-memory state + debug endpoints

## Current limitations

- Local-only debug environment (no production messaging channel yet)
- In-memory conversation state (no persistence yet)
- Rule-based fallback still dominates some extraction cases
- No CRM integration yet
- No production-grade human review dashboard yet

## Future work

- Safe WhatsApp integration (inbound + guarded outbound)
- Persistent conversation storage
- Human approval dashboard
- Better lead scoring and analytics
- CRM integration