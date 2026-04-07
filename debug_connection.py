import os
import sys
import datetime
from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials
from dotenv import load_dotenv

def test_connection():
    load_dotenv()
    service_account_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE")
    spreadsheet_id = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID")
    
    print(f"Testing with file: {service_account_file}")
    
    if not service_account_file or not os.path.exists(service_account_file):
        print(f"Error: File {service_account_file} not found.")
        return

    try:
        scopes = ['https://www.googleapis.com/auth/calendar.readonly']
        credentials = Credentials.from_service_account_file(
            service_account_file, 
            scopes=scopes
        )
        service = build('calendar', 'v3', credentials=credentials)
        
        print("Attempting to list calendars...")
        # This is a very basic call to test connectivity
        calendar_list = service.calendarList().list().execute()
        print("Successfully listed calendars!")
        for entry in calendar_list.get('items', []):
            print(f"- {entry.get('summary')} ({entry.get('id')})")
            
    except Exception as e:
        print(f"Connection test failed with error: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_connection()
