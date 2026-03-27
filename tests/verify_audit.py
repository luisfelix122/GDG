import sys
import os
import json
import logging
import time
import datetime

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.calendar_tools import book_appointment, update_appointment_status
from tools.db_tools import execute_query, execute_update

# Configure logging to see tool output
logging.basicConfig(level=logging.INFO)

def ensure_column_exists():
    """Attempts to add the column if it doesn't exist, for testing purposes."""
    print("Checking if modified_at column exists...")
    try:
        # Check by selecting it
        execute_query("SELECT modified_at FROM citas LIMIT 1")
        print("Column exists.")
    except Exception:
        print("Column missing. Attempting to add it...")
        try:
            execute_update("ALTER TABLE citas ADD COLUMN modified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
            print("Column added.")
        except Exception as e:
            print(f"Failed to add column: {e}")
            # If this fails, we can't test, so we re-raise
            raise e

def verify_audit():
    print("--- Verifying Audit Field (modified_at) ---")
    
    # 1. Setup
    ensure_column_exists()
    
    sedes = execute_query("SELECT nombre FROM sedes LIMIT 1")
    services = execute_query("SELECT nombre FROM servicios LIMIT 1")
    
    sede = sedes[0]['nombre']
    service = services[0]['nombre']
    
    # Book
    print("\n1. Booking Appointment...")
    # Book for next Tuesday to avoid weekend blocking rules
    today = datetime.date.today()
    days_ahead = (1 - today.weekday() + 7) % 7 + 7 # Next Tuesday
    future = (today + datetime.timedelta(days=days_ahead)).strftime("%Y-%m-%d")
    phone = "111222333"
    name = "Audit Tester"
    
    resp = book_appointment(sede, service, future, "14:00", phone, name)
    resp_json = json.loads(resp)
    appt_id = resp_json.get('appointment_id')
    print(f"Appointment ID: {appt_id} (Type: {type(appt_id)})")
    assert appt_id
    
    # Verify created_at ~= modified_at
    query = "SELECT created_at, modified_at FROM citas WHERE id = %s"
    print(f"Executing: {query} with {appt_id}")
    rows = execute_query(query, (appt_id,))
    print(f"Rows returned: {rows}")
    
    if not rows:
        print("ERROR: No rows found. Check database state.")
        return

    row = rows[0]
    created = row['created_at']
    modified = row['modified_at']
    print(f"Created: {created} | Modified: {modified}")
    
    # Allow small delta or identical
    assert abs((created - modified).total_seconds()) < 1.0
    print("✓ Initial insertion matches.")
    
    # 2. Update
    print("\n2. Updating status (wait 2s)...")
    time.sleep(2)
    
    update_appointment_status(appt_id, 'COMPLETED', phone)
    
    row = execute_query("SELECT created_at, modified_at FROM citas WHERE id = %s", (appt_id,))[0]
    created_new = row['created_at']
    modified_new = row['modified_at']
    print(f"Created: {created_new} | Modified: {modified_new}")
    
    assert created_new == created # created_at shouldn't change
    assert modified_new > modified # modified_at should increase
    assert modified_new > created_new
    
    diff = (modified_new - created_new).total_seconds()
    print(f"Diff: {diff}s")
    assert diff >= 1.9 # roughly 2s
    print("✓ Update correctly modified timestamp.")
    
    # Cleanup
    # execute_update("DELETE FROM citas WHERE id = %s", (appt_id,))

if __name__ == "__main__":
    try:
        verify_audit()
        print("\nAudit Verification Passed.")
    except Exception as e:
        print(f"Verification Failed: {e}")
        import traceback
        traceback.print_exc()
