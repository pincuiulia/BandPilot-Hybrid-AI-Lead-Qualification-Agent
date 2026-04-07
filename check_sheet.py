
import asyncio
import os
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.sheets_service import sheets_service
from app.config import settings

def check_sheet():
    client = sheets_service._get_client()
    spreadsheet = client.open_by_key(settings.GOOGLE_SHEETS_SPREADSHEET_ID)
    try:
        worksheet = spreadsheet.worksheet("Bands")
        records = worksheet.get_all_records()
        print(f"Bands sheet records ({len(records)}):")
        for i, r in enumerate(records):
            print(f"Row {i+1}: {r}")
    except Exception as e:
        print(f"Error checking sheet: {e}")

if __name__ == "__main__":
    check_sheet()
