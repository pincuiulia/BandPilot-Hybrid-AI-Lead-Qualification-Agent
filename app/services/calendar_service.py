import datetime
from typing import Optional, Dict, Any, List
from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials
from dateutil import parser
from app.config import settings
from app.services.sheets_service import sheets_service
from app.utils.logging_setup import logger

class CalendarService:
    """
    Service for checking band availability in Google Calendar.
    """
    def __init__(self):
        self.service_account_file = settings.GOOGLE_SERVICE_ACCOUNT_FILE
        self._calendar_service = None
        self._band_calendars_cache = {}

    def _get_calendar_client(self):
        """
        Initializes and returns the Google Calendar API client.
        """
        if self._calendar_service is None:
            if not self.service_account_file:
                logger.error("GOOGLE_SERVICE_ACCOUNT_FILE not configured.")
                return None
            
            try:
                scopes = ['https://www.googleapis.com/auth/calendar.readonly']
                credentials = Credentials.from_service_account_file(
                    self.service_account_file, 
                    scopes=scopes
                )
                self._calendar_service = build('calendar', 'v3', credentials=credentials)
                logger.info("Successfully initialized Google Calendar client.")
            except Exception as e:
                logger.error(f"Failed to initialize Google Calendar client: {e}")
                return None
        return self._calendar_service

    async def get_calendar_id_for_band(self, band_name: str) -> Optional[str]:
        """
        Reads the calendar_id for a specific band from the 'Bands' worksheet.
        """
        # Simple cache to avoid reading the sheet every time
        if band_name in self._band_calendars_cache:
            return self._band_calendars_cache[band_name]

        logger.info(f"Looking up calendar_id for band: {band_name}")
        try:
            # We use sheets_service to get the client and then open the 'Bands' worksheet
            client = sheets_service._get_client()
            spreadsheet = client.open_by_key(settings.GOOGLE_SHEETS_SPREADSHEET_ID)
            
            try:
                worksheet = spreadsheet.worksheet("Bands")
            except Exception:
                logger.error("Worksheet 'Bands' not found in spreadsheet.")
                return None

            records = worksheet.get_all_records()
            for record in records:
                # Expecting columns 'band_name' and 'calendar_id'
                if str(record.get('band_name', '')).strip().lower() == band_name.lower():
                    calendar_id = record.get('calendar_id')
                    if calendar_id:
                        self._band_calendars_cache[band_name] = calendar_id
                        logger.info(f"Found calendar_id for {band_name}: {calendar_id}")
                        return calendar_id
            
            logger.warning(f"No calendar_id found for band: {band_name}")
            return None
        except Exception as e:
            logger.error(f"Error looking up band calendar: {e}")
            return None

    async def get_active_bands(self) -> List[Dict[str, Any]]:
        """
        Reads all active bands from the 'Bands' worksheet.
        """
        logger.info("Fetching all active bands from Sheets.")
        try:
            client = sheets_service._get_client()
            spreadsheet = client.open_by_key(settings.GOOGLE_SHEETS_SPREADSHEET_ID)
            worksheet = spreadsheet.worksheet("Bands")
            records = worksheet.get_all_records()
            
            active_bands = []
            for record in records:
                # Check 'active' column (expected to be TRUE/FALSE or 1/0)
                is_active = str(record.get('active', '')).strip().lower() in ['true', '1', 'yes']
                if is_active:
                    active_bands.append(record)
            
            logger.info(f"Found {len(active_bands)} active bands.")
            return active_bands
        except Exception as e:
            logger.error(f"Error fetching active bands: {e}")
            return []

    async def find_alternatives(self, excluded_band: str, event_date_str: str) -> List[str]:
        """
        Finds up to 3 available alternative bands for a given date.
        """
        logger.info(f"Finding alternatives for {event_date_str} (excluding {excluded_band})")
        active_bands = await self.get_active_bands()
        available_alternatives = []

        for band_record in active_bands:
            band_name = band_record.get('band_name')
            if not band_name or band_name.lower() == excluded_band.lower():
                continue
            
            logger.info(f"Checking candidate alternative: {band_name}")
            # Check availability for this candidate
            status_info = await self.check_band_availability(band_name, event_date_str)
            
            if status_info["status"] == "AVAILABLE":
                available_alternatives.append(band_name)
                logger.info(f"Alternative FOUND and AVAILABLE: {band_name}")
            else:
                logger.info(f"Candidate {band_name} is {status_info['status']}")
            
            if len(available_alternatives) >= 3:
                logger.info("Found 3 alternatives, stopping search.")
                break
        
        logger.info(f"Final alternative recommendation state: {available_alternatives}")
        return available_alternatives

    async def check_band_availability(self, band_name: str, event_date_str: str) -> Dict[str, Any]:
        """
        Checks if a band is available on a specific date.
        Returns a dict with status and details.
        """
        result = {
            "status": "UNKNOWN",
            "calendar_id": None,
            "event_count": 0
        }

        calendar_id = await self.get_calendar_id_for_band(band_name)
        if not calendar_id:
            return result
        
        result["calendar_id"] = calendar_id
        service = self._get_calendar_client()
        if not service:
            return result

        try:
            # 1. Prepare date string for parsing (Translate Romanian months)
            normalized_date = event_date_str.lower()
            months_map = {
                "ianuarie": "january", "februarie": "february", "martie": "march",
                "aprilie": "april", "mai": "may", "iunie": "june",
                "iulie": "july", "august": "august", "septembrie": "september",
                "octombrie": "october", "noiembrie": "november", "decembrie": "december"
            }
            for ro, en in months_map.items():
                normalized_date = normalized_date.replace(ro, en)

            # 2. Parse the date string
            try:
                dt = parser.parse(normalized_date, fuzzy=True)
            except Exception as pe:
                logger.warning(f"Could not parse date '{event_date_str}' (normalized: '{normalized_date}'): {pe}")
                return result

            # Define time range for the whole day (UTC)
            start_of_day = dt.replace(hour=0, minute=0, second=0, microsecond=0).isoformat() + 'Z'
            end_of_day = dt.replace(hour=23, minute=59, second=59, microsecond=999999).isoformat() + 'Z'

            logger.info(f"Checking events for {band_name} ({calendar_id}) between {start_of_day} and {end_of_day}")

            # Force re-initialization if needed
            if not service:
                service = self._get_calendar_client()
                if not service: return result

            events_result = service.events().list(
                calendarId=calendar_id,
                timeMin=start_of_day,
                timeMax=end_of_day,
                singleEvents=True,
                maxResults=10
            ).execute(num_retries=3) # Add retries for transient network errors

            events = events_result.get('items', [])
            result["event_count"] = len(events)
            
            if result["event_count"] > 0:
                result["status"] = "BUSY"
            else:
                result["status"] = "AVAILABLE"
            
            logger.info(
                f"Availability Check: band={band_name}, calendar={calendar_id}, "
                f"events={result['event_count']}, status={result['status']}"
            )

        except Exception as e:
            logger.error(f"Error during calendar API call or processing: {e}")
            result["status"] = "UNKNOWN"

        return result

calendar_service = CalendarService()
