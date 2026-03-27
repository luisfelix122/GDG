import sys
import os
import datetime
import json
from fastapi.testclient import TestClient

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from tools.calendar_tools import book_appointment
from tools.db_tools import execute_query

client = TestClient(app)

def setup_data():
    print("Setting up test data...")
    # Ensure we have a known appointment
    # We need a valid service and sede
    sedes = execute_query("SELECT nombre FROM sedes LIMIT 1")
    services = execute_query("SELECT nombre FROM servicios LIMIT 1")
    if not sedes or not services:
        print("Skipping data setup: No sedes or services found.")
        return None
    
    sede = sedes[0]['nombre']
    service = services[0]['nombre']
    today = datetime.date.today()
    tomorrow = today + datetime.timedelta(days=1)
    
    date_str = tomorrow.strftime("%Y-%m-%d")
    time_str = "10:00"
    phone = "999888777"
    name = "Test User"
    
    # Check if already booked to avoid dupes or errors (though our logic allows if strict rules pass)
    # But book_appointment handles collisions.
    
    result = book_appointment(sede, service, date_str, time_str, phone, name)
    print(f"Booking result: {result}")
    return date_str

def test_filters(test_date):
    print("\nTesting /api/appointments filters...")
    
    # 1. No filter
    print("1. Testing No Filter...")
    resp = client.get("/api/appointments")
    print(f"   Status: {resp.status_code}")
    assert resp.status_code == 200
    all_appts = resp.json()
    print(f"   Total appointments: {len(all_appts)}")
    if len(all_appts) > 0:
        print(f"   First appointment date: {all_appts[0]['fecha']}")
    
    if not test_date:
        print("No test date set, skipping specific valid date checks.")
        return

    # 2. Date filter
    print(f"\n2. Testing Date Filter: {test_date}")
    resp = client.get(f"/api/appointments?date={test_date}")
    print(f"   Status: {resp.status_code}")
    assert resp.status_code == 200
    date_appts = resp.json()
    print(f"   Appointments on {test_date}: {len(date_appts)}")
    for appt in date_appts:
        assert appt['fecha'] == test_date
        print(f"   - Verified appt date: {appt['fecha']}")

    # 3. Range filter
    start_str = f"{test_date}T00:00:00"
    end_str = f"{test_date}T23:59:59"
    print(f"\n3. Testing Range Filter: {start_str} to {end_str}")
    resp = client.get(f"/api/appointments?start={start_str}&end={end_str}")
    print(f"   Status: {resp.status_code}")
    assert resp.status_code == 200
    range_appts = resp.json()
    print(f"   Appointments in range: {len(range_appts)}")
    
    # Verify we found at least the one we booked
    found = False
    for appt in range_appts:
        if appt['fecha'] == test_date:
            found = True
    
    if len(range_appts) > 0 and found:
         print("   Filter functionality verified.")
    else:
         print("   WARNING: No appointments found in range despite booking.")

    print("\nVerification complete.")

if __name__ == "__main__":
    try:
        test_date = setup_data()
        test_filters(test_date)
    except Exception as e:
        print(f"An error occurred: {e}")
        import traceback
        traceback.print_exc()
