
import asyncio
import os
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.sheets_service import sheets_service
from app.config import settings

def make_active():
    client = sheets_service._get_client()
    spreadsheet = client.open_by_key(settings.GOOGLE_SHEETS_SPREADSHEET_ID)
    try:
        worksheet = spreadsheet.worksheet("Bands")
        # Update column 'active' (column 3) for rows 2 and 3 (index 1 and 2)
        # Assuming header is row 1
        worksheet.update_cell(2, 3, "TRUE")
        worksheet.update_cell(3, 3, "TRUE")
        print("Updated Bands worksheet: 'The Mood' and 'Raluca Dan Music' are now active.")
    except Exception as e:
        print(f"Error updating sheet: {e}")

if __name__ == "__main__":
    make_active()
