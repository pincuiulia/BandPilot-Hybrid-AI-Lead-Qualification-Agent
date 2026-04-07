
import asyncio
import os
import sys
from datetime import datetime, timezone

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.calendar_service import CalendarService

async def list_events():
    service = CalendarService()
    band_name = "Raluca Dan Music"
    calendar_id = await service.get_calendar_id_for_band(band_name)
    if not calendar_id:
        print(f"No calendar ID for {band_name}")
        return

    client = service._get_calendar_client()
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    print(f"Fetching events for {band_name} from {now}...")
    
    events_result = client.events().list(
        calendarId=calendar_id,
        timeMin=now,
        maxResults=10,
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    events = events_result.get('items', [])

    if not events:
        print('No upcoming events found.')
    for event in events:
        start = event['start'].get('dateTime', event['start'].get('date'))
        print(f"- {start}: {event.get('summary', 'No Title')}")

if __name__ == "__main__":
    asyncio.run(list_events())
