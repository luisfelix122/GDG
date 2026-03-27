import sys
import os
import json
from fastapi.testclient import TestClient

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
# Import to access session state for verification
from app import session_state

client = TestClient(app)

def verify_handoff_flow():
    print("--- Testing Agent Handoff Flow ---")
    session_id = "handoff_test_user_123"
    
    # Reset session if needed (though new ID ensures clean slate)
    if session_id in session_state:
        del session_state[session_id]

    # 1. Start: Intent -> Hair
    # Expected: Root -> Hair
    print("\n1. User asks for Haircut (Expect Root -> Hair)")
    resp = client.post("/chat", json={"user_message": "Quiero un corte de cabello", "session_id": session_id})
    print(f"Status: {resp.status_code}")
    assert resp.status_code == 200
    data = resp.json()
    print(f"Response: {data['response']}")
    print(f"Current Agent: {data['current_agent']}")
    
    # We verify that the system successfully transferred to 'hair_agent'
    # Note: process_user_message loop updates session_state['current_agent']
    assert data['current_agent'] == 'hair_agent'
    print("✓ Successfully transferred to Hair Agent")

    # 2. Switch: Hair -> Aesthetic
    # Expected: Hair -> Aesthetic
    print("\n2. User changes mind to Manicure (Expect Hair -> Aesthetic)")
    resp = client.post("/chat", json={"user_message": "Mejor prefiero una manicure", "session_id": session_id})
    assert resp.status_code == 200
    data = resp.json()
    print(f"Response: {data['response']}")
    print(f"Current Agent: {data['current_agent']}")
    
    assert data['current_agent'] == 'aesthetic_agent'
    print("✓ Successfully transferred to Aesthetic Agent")

    # 3. Switch: Aesthetic -> Root (or Promo)
    # Expected: Aesthetic -> Root/Receptionist
    print("\n3. User asks general question (Expect Aesthetic -> Root)")
    resp = client.post("/chat", json={"user_message": "Quiero volver al menú principal", "session_id": session_id})
    assert resp.status_code == 200
    data = resp.json()
    print(f"Response: {data['response']}")
    print(f"Current Agent: {data['current_agent']}")
    
    assert data['current_agent'] == 'root_agent'
    print("✓ Successfully transferred back to Root Agent")

    print("\n--- Handoff Verification Complete ---")

if __name__ == "__main__":
    try:
        verify_handoff_flow()
    except Exception as e:
        print(f"Verification Failed: {e}")
        import traceback
        traceback.print_exc()
