
import asyncio
import os
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.calendar_service import CalendarService
from app.config import settings

async def dump_bands():
    service = CalendarService()
    print("Fetching active bands from Sheets...")
    active_bands = await service.get_active_bands()
    print(f"Found {len(active_bands)} active bands:")
    for band in active_bands:
        print(f"- {band.get('band_name')} (ID: {band.get('calendar_id')}, Active: {band.get('active')})")

if __name__ == "__main__":
    asyncio.run(dump_bands())
