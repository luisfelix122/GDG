import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date, time
from services.validator import BookingValidator
from tools.db_tools import execute_query

def test_sunday_hair():
    print("--- Debugging Sunday Hair Rule ---")
    
    # 1. Identify "Santa Isabel" ID
    sede_res = execute_query("SELECT id FROM sedes WHERE nombre = 'Santa Isabel'")
    if not sede_res:
        print("CRITICAL: Santa Isabel not found")
        return
    sede_id = sede_res[0]['id']
    print(f"Sede ID: {sede_id}")

    # 2. Identify "Laceado Orgánico" ID (Hair)
    svc_res = execute_query("SELECT id, categoria FROM servicios WHERE nombre = 'Laceado Orgánico'")
    if not svc_res:
        print("CRITICAL: Service not found")
        return
    svc_id = svc_res[0]['id']
    cat = svc_res[0]['categoria']
    print(f"Service ID: {svc_id}, Cat: {cat}")

    # 3. Validation on Sunday (Dec 28 2025)
    test_date = date(2025, 12, 28) # Sunday
    print(f"Test Date: {test_date} (Weekday: {test_date.weekday()})") # Should be 6

    # 4. Check Validator
    res = BookingValidator.validate_slot(sede_id, svc_id, test_date, time(10, 0))
    print(f"Validator Result: {res}")
    
    if res['valid']:
        print("FAILURE: Validator allowed booking!")
    else:
        print("SUCCESS: Validator blocked booking.")

if __name__ == "__main__":
    test_sunday_hair()
