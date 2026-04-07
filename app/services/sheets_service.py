import gspread
from google.oauth2.service_account import Credentials
from app.config import settings
from app.models.lead import Lead
from app.utils.logging_setup import logger
from typing import List, Any

class SheetsService:
    """
    Service for writing lead data to Google Sheets using gspread.
    With detailed logging and explicit error propagation.
    """
    def __init__(self):
        self.spreadsheet_id = settings.GOOGLE_SHEETS_SPREADSHEET_ID
        self.worksheet_name = settings.GOOGLE_SHEETS_WORKSHEET_NAME
        self.service_account_file = settings.GOOGLE_SERVICE_ACCOUNT_FILE
        self._client = None

    def _get_client(self):
        """
        Authenticates and returns the gspread client.
        """
        if self._client is None:
            logger.info(f"Loading service account file from: {self.service_account_file}")
            if not self.service_account_file:
                raise ValueError("GOOGLE_SERVICE_ACCOUNT_FILE is not configured in .env")
            
            try:
                scopes = [
                    "https://www.googleapis.com/auth/spreadsheets",
                    "https://www.googleapis.com/auth/drive"
                ]
                credentials = Credentials.from_service_account_file(
                    self.service_account_file, 
                    scopes=scopes
                )
                self._client = gspread.authorize(credentials)
                logger.info("Successfully authenticated with Google Service Account.")
            except Exception as e:
                logger.error(f"Failed to authenticate with Google: {str(e)}")
                raise

        return self._client

    def _get_worksheet(self):
        """
        Opens the spreadsheet and returns the specified worksheet.
        """
        client = self._get_client()
        
        logger.info(f"Opening spreadsheet by ID: {self.spreadsheet_id}")
        if not self.spreadsheet_id:
            raise ValueError("GOOGLE_SHEETS_SPREADSHEET_ID is not configured in .env")

        try:
            spreadsheet = client.open_by_key(self.spreadsheet_id)
            logger.info(f"Opening worksheet by name: {self.worksheet_name}")
            return spreadsheet.worksheet(self.worksheet_name)
        except gspread.exceptions.WorksheetNotFound:
            logger.error(f"Worksheet '{self.worksheet_name}' NOT FOUND in spreadsheet.")
            raise
        except Exception as e:
            logger.error(f"Failed to open Google Sheet: {str(e)}")
            raise

    async def append_lead(self, lead: Lead) -> bool:
        """
        Appends a lead to the Google Sheet with strict column ordering.
        Manually finds the next empty row to avoid overwriting issues.
        """
        try:
            worksheet = self._get_worksheet()
            
            # 1. Get all current values to find the real end of the data
            all_values = worksheet.get_all_values()
            next_row_index = len(all_values) + 1
            
            logger.info(f"Current data rows (including header): {len(all_values)}")
            logger.info(f"Targeting row index for new lead: {next_row_index}")
            
            logger.info("Building row data for Google Sheets...")
            # Exact mapping as requested:
            # created_at, source, lead_name, phone, event_date, city, guests, budget, 
            # preferred_band, availability_status, matched_calendar_id, lead_status, raw_message, notes
            row = [
                str(lead.created_at),
                lead.source,
                lead.lead_name or "",
                lead.phone,
                lead.event_date or "",
                lead.city or "",
                str(lead.guests) if lead.guests else "",
                lead.budget or "",
                lead.preferred_band or "",
                lead.availability_status or "",
                lead.matched_calendar_id or "",
                lead.lead_status or "",
                lead.raw_message or "",
                lead.notes or ""
            ]
            
            logger.info(f"Sending row array to Google Sheets: {row}")
            
            # 2. Use insert_row at the calculated next index
            # This is more explicit than append_row and often solves overwrite issues
            worksheet.insert_row(row, index=next_row_index, value_input_option='USER_ENTERED')
            
            logger.info(f"SUCCESS: Lead from {lead.phone} inserted at row {next_row_index}.")
            return True
            
        except Exception as e:
            logger.error(f"CRITICAL FAILURE appending lead to Google Sheets: {str(e)}")
            raise

sheets_service = SheetsService()
