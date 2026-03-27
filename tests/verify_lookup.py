import sys
import os
import json
import logging

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.calendar_tools import book_appointment, get_user_appointments
from tools.db_tools import execute_query, execute_update

# Configure logging to see tool output
logging.basicConfig(level=logging.INFO)

def setup_data():
    print("--- Setting up test data for lookup ---")
    sedes = execute_query("SELECT nombre FROM sedes LIMIT 1")
    services = execute_query("SELECT nombre FROM servicios LIMIT 1")
    
    sede = sedes[0]['nombre']
    service = services[0]['nombre']
    
    # Create distinct test user
    phone = "999000111"
    name = "Lookup Tester"
    
    # Clear existing for clean test
    execute_update("DELETE FROM citas WHERE cliente_telefono = %s", (phone,))
    
    # Book future appointment
    import datetime
    future_date = (datetime.date.today() + datetime.timedelta(days=5)).strftime("%Y-%m-%d")
    
    resp = book_appointment(sede, service, future_date, "10:00", phone, name)
    print(f"Booking: {resp}")
    return phone, name

def test_lookup(phone, name):
    print("\n--- Testing Lookup ---")
    
    # 1. Lookup by Phone
    print(f"1. Search by Phone: {phone}")
    resp = get_user_appointments(phone_number=phone)
    print(f"Response: {resp}")
    data = json.loads(resp)
    
    assert data['status'] == 'success'
    assert data['count'] >= 1
    assert name in data['appointments'][0]
    print("✓ Phone lookup successful")

    # 2. Lookup by Name
    print(f"2. Search by Name: {name}")
    resp = get_user_appointments(customer_name=name)
    print(f"Response: {resp}")
    data = json.loads(resp)
    
    assert data['status'] == 'success'
    assert data['count'] >= 1
    assert str(phone) in str(data['appointments']) or name in str(data['appointments'])
    print("✓ Name lookup successful")

    # 3. Lookup Missing
    print("3. Search Missing")
    resp = get_user_appointments(phone_number="000000")
    data = json.loads(resp)
    assert data['status'] == 'success' # Should return success but empty list
    assert data['count'] == 0
    print("✓ Empty lookup handled correctly")

if __name__ == "__main__":
    try:
        phone, name = setup_data()
        test_lookup(phone, name)
        print("\nAll lookup verifications passed.")
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
