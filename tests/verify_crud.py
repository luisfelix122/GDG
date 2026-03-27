import sys
import os
import datetime
import json
import logging

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.calendar_tools import book_appointment, cancel_appointment, update_appointment_status, modify_appointment
from tools.db_tools import execute_query

# Configure logging to see tool output
logging.basicConfig(level=logging.INFO)

def setup_appointment():
    print("--- Setting up test appointment ---")
    sedes = execute_query("SELECT nombre FROM sedes LIMIT 1")
    services = execute_query("SELECT nombre FROM servicios LIMIT 1")
    
    sede = sedes[0]['nombre']
    service = services[0]['nombre']
    
    # Use a far future date to avoid conflicts with real ops or previous tests
    today = datetime.date.today()
    future_date = today + datetime.timedelta(days=30)
    date_str = future_date.strftime("%Y-%m-%d")
    time_str = "12:00"
    client_phone = "5550001"
    client_name = "CRUD Tester"
    
    # Book it
    resp = book_appointment(sede, service, date_str, time_str, client_phone, client_name)
    print(f"Booking Response: {resp}")
    resp_json = json.loads(resp)
    
    if resp_json['status'] == 'success':
        return resp_json['appointment_id'], client_phone
    else:
        # If blocked or something, try another slot? Or just fail.
        raise Exception(f"Setup failed: {resp_json}")

def test_cancel(appt_id, owner_phone):
    print("\n--- Testing Cancel ---")
    
    # 1. Unauthorized Cancel
    wrong_phone = "000000000"
    print(f"Attempting unauthorized cancel with {wrong_phone}...")
    resp = cancel_appointment(appt_id, wrong_phone)
    print(f"Response: {resp}")
    assert 'Unauthorized' in resp or 'Match' in resp or 'error' in json.loads(resp)['status']
    
    # Verify status is still what it was before (COMPLETED or CONFIRMED)
    # Since we set it to COMPLETED in main, we expect COMPLETED.
    check = execute_query("SELECT estado FROM citas WHERE id = %s", (appt_id,))
    # assert check[0]['estado'] == 'CONFIRMED' 
    print(f"Current status: {check[0]['estado']}")
    assert check[0]['estado'] in ['CONFIRMED', 'COMPLETED']
    print("Unauthorized cancel blocked correctly.")
    
    # 2. Authorized Cancel
    print(f"Attempting authorized cancel with {owner_phone}...")
    resp = cancel_appointment(appt_id, owner_phone)
    print(f"Response: {resp}")
    assert 'success' in json.loads(resp)['status']
    
    # Verify status is CANCELLED
    check = execute_query("SELECT estado FROM citas WHERE id = %s", (appt_id,))
    assert check[0]['estado'] == 'CANCELLED'
    print("Authorized cancel succeeded.")

def test_modify(appt_id, owner_phone):
    print("\n--- Testing Modify ---")
    # Reset status to CONFIRMED for testing modify
    from tools.db_tools import execute_update
    execute_update("UPDATE citas SET estado = 'CONFIRMED' WHERE id = %s", (appt_id,))
    
    # 1. Successful Modification (Change Time)
    # Move to 13:00
    new_time = "13:00"
    print(f"Modifying time to {new_time}...")
    resp = modify_appointment(appt_id, owner_phone, new_time=new_time)
    print(f"Response: {resp}")
    assert 'success' in json.loads(resp)['status']
    
    # Verify
    check = execute_query("SELECT hora FROM citas WHERE id = %s", (appt_id,))
    # Time object handling:
    db_time = check[0]['hora'] # datetime.time
    assert str(db_time) == "13:00:00"
    print("Modification successful.")
    
    # 2. Blocked Modification (Simulate conflict? For now verify availability check runs)
    # We can try to modify to an invalid time or blocked rule if we knew one.
    # Or just modify client name strictly.
    print("Modifying client name...")
    resp = modify_appointment(appt_id, owner_phone, new_client_name="Updated Name")
    print(f"Response: {resp}")
    assert 'success' in json.loads(resp)['status']
    
    check = execute_query("SELECT cliente_nombre FROM citas WHERE id = %s", (appt_id,))
    assert check[0]['cliente_nombre'] == "Updated Name"
    print("Name update successful.")

if __name__ == "__main__":
    try:
        appt_id, phone = setup_appointment()
        
        test_modify(appt_id, phone)
        # Verify status update separately or implicitly via modify?
        # Let's test explicit status update
        print("\n--- Testing Status Update ---")
        resp = update_appointment_status(appt_id, 'COMPLETED', phone)
        print(f"Response: {resp}")
        assert 'success' in json.loads(resp)['status']
        
        # Test cancel
        test_cancel(appt_id, phone)
        
        print("\nAll CRUD verifications passed.")
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
