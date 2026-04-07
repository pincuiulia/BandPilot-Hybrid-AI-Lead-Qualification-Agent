from fastapi import APIRouter, HTTPException, Request, Response, Query
from app.config import settings
from app.services.lead_parser import lead_parser
from app.services.sheets_service import sheets_service
from app.services.calendar_service import calendar_service
from app.utils.logging_setup import logger
from app.models.lead import Lead
from typing import Dict, Any
from datetime import datetime

router = APIRouter()

@router.get("/webhook/")
async def verify_webhook(
    hub_mode: str = Query(..., alias="hub.mode"),
    hub_verify_token: str = Query(..., alias="hub.verify_token"),
    hub_challenge: str = Query(..., alias="hub.challenge")
):
    """
    Handles Meta's webhook verification request.
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.VERIFY_TOKEN:
        logger.info("Webhook verification successful.")
        return Response(content=hub_challenge, media_type="text/plain")
    else:
        logger.warning("Webhook verification failed. Invalid token.")
        raise HTTPException(status_code=403, detail="Verification failed")

@router.post("/webhook/")
async def receive_webhook(
    request: Request
):
    """
    Handles incoming WhatsApp webhook events and local test payloads.
    Checks calendar availability if band and date are provided.
    """
    try:
        payload = await request.json()
    except Exception as e:
        logger.error(f"Failed to parse JSON from request: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    logger.info("Received payload on /webhook/")
    
    leads = lead_parser.parse_from_payload(payload)
    
    if not leads:
        logger.warning("No leads extracted from payload.")
        return {"status": "success", "message": "No leads found in payload"}

    for lead in leads:
        # 1. Check Calendar Availability if possible
        if lead.preferred_band and lead.event_date:
            logger.info(f"Triggering availability check for {lead.preferred_band} on {lead.event_date}")
            try:
                availability = await calendar_service.check_band_availability(
                    lead.preferred_band, 
                    lead.event_date
                )
                lead.availability_status = availability["status"]
                lead.matched_calendar_id = availability["calendar_id"]
            except Exception as e:
                logger.error(f"Calendar check failed for lead: {e}")
                lead.availability_status = "UNKNOWN"

        # 2. Store lead in Google Sheets
        try:
            await sheets_service.append_lead(lead)
        except Exception as e:
            logger.error(f"Webhook failed due to Sheets error: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Google Sheets error: {str(e)}")
    
    return {"status": "success", "message": f"Processed {len(leads)} leads"}

@router.post("/debug/sheets-test")
async def debug_sheets_test():
    """
    Temporary debug endpoint to test Google Sheets append directly.
    """
    logger.info("Starting debug sheets-test...")
    test_lead = Lead(
        phone="+40700000000",
        raw_message=f"DEBUG TEST MESSAGE AT {str(datetime.utcnow())}",
        source="debug_test",
        lead_name="Debug Tester",
        lead_status="DEBUG",
        notes="Testing column order and connectivity"
    )
    
    try:
        await sheets_service.append_lead(test_lead)
        return {"status": "success", "message": "Debug lead appended successfully"}
    except Exception as e:
        logger.error(f"Debug sheets-test failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Debug test failed: {str(e)}")

@router.post("/debug/calendar-test")
async def debug_calendar_test(request: Request):
    """
    Temporary debug endpoint to test Google Calendar availability check.
    """
    try:
        data = await request.json()
        band_name = data.get("band_name")
        event_date = data.get("event_date")
        
        if not band_name or not event_date:
            raise HTTPException(status_code=400, detail="Missing band_name or event_date")
            
        logger.info(f"Starting debug calendar-test for {band_name} on {event_date}...")
        result = await calendar_service.check_band_availability(band_name, event_date)
        
        return {
            "status": "success",
            "data": result
        }
    except Exception as e:
        logger.error(f"Debug calendar-test failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Debug test failed: {str(e)}")
