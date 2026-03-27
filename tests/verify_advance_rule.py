import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date, time, timedelta, datetime
from services.validator import BookingValidator
from tools.db_tools import execute_query

def test_advance_booking():
    print("--- Debugging Advance Booking Rule ---")
    
    # 1. Setup Data
    sede_id = 1 # Santa Isabel
    svc_id = 9 # Manicure Clásica (implied ID from seed, usually 9 or 10, let's look it up)
    
    svc_res = execute_query("SELECT id FROM servicios WHERE nombre = 'Manicure Clásica'")
    if svc_res:
        svc_id = svc_res[0]['id']
    else:
        print("Service not found, using generic ID 1")
        svc_id = 1

    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    
    # 2. Test Today (Should Fail)
    print(f"Testing Today: {today}")
    res_today = BookingValidator.validate_slot(sede_id, svc_id, today, time(10, 0))
    if not res_today['valid']:
        print(f"SUCCESS: Blocked today. Message: {res_today['message']}")
    else:
        print("FAILURE: Allowed today!")

    # 3. Test Tomorrow (Should Pass - assuming no other blocks like Sunday)
    # Check if tomorrow is Sunday?
    if tomorrow.weekday() == 6 and sede_id == 1: # Sunday
         # Might fail due to "No Hair" if svc is Hair. "Manicure" is Uñas, safe?
         # Check blocking rules for Uñas? None.
         # But check if Sede allows reservations on Sunday? Yes.
         # Check Hours? Yes.
         pass
         
    print(f"Testing Tomorrow: {tomorrow}")
    res_tomorrow = BookingValidator.validate_slot(sede_id, svc_id, tomorrow, time(10, 0))
    if res_tomorrow['valid']:
        print("SUCCESS: Allowed tomorrow.")
    else:
        print(f"FAILURE: Blocked tomorrow! Message: {res_tomorrow['message']}")

if __name__ == "__main__":
    test_advance_booking()
