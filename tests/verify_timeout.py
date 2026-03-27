import sys
import os
import datetime
import asyncio
from unittest.mock import MagicMock

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import process_user_message, session_state, SESSION_TIMEOUT_MINUTES

async def verify_timeout():
    print("--- Verifying Session Timeout (TTL) ---")
    session_id = "timeout_test_user"
    
    # 1. Setup Session (Active recently)
    print("\n1. Setting up active session with 'hair_agent'...")
    session_state[session_id] = {
        "current_agent": "hair_agent",
        "last_active": datetime.datetime.now()
    }
    
    # Run message -> Should stay 'hair_agent' (unless handoff, but we assume simple 'hello')
    # We mock run_agent output to avoid actual LLM calls for this logic test if possible,
    # but since process_user_message calls run_agent directly, we'd need to mock it.
    # For now, let's just inspect session_state BEFORE the agent runs? 
    # Actually, process_user_message checks timeout AT THE START.
    
    # We can test the timeout logic by manually setting last_active to OLD.
    
    # 2. Simulate Timeout
    print(f"\n2. Simulating inactivity > {SESSION_TIMEOUT_MINUTES} mins...")
    past_time = datetime.datetime.now() - datetime.timedelta(minutes=SESSION_TIMEOUT_MINUTES + 5)
    session_state[session_id]["last_active"] = past_time
    
    # 3. Process Message
    # We expect the function to see the timeout and reset current_agent to 'root_agent' 
    # *before* calling run_agent.
    # To verify this without incurring LLM cost/latency or side effects, we can fail if it stays hair_agent.
    
    # However, since process_user_message runs the agent immediately after reset, 
    # we need to be careful. If reset works, it runs 'root_agent'.
    
    # Let's perform a trick: we rely on the log or just check the state *after* execution?
    # If it resets to root_agent, then runs root_agent, the final state will be root_agent
    # (assuming root agent doesn't immediately transfer back to hair agent based on "hello").
    
    print("Sending message 'Hola'...")
    # process_user_message is async
    try:
        # We invoke the logic.
        # NOTE: This will make a real LLM call unless we mock runners.
        # For this quick test, a real call is fine, or we can mock 'runners'.
        
        # Mocking runners to avoid API call
        from app import runners
        # Create a dummy runner that just echoes
        class DummyRunner:
            async def run_async(self, *args, **kwargs):
                yield MagicMock(content=MagicMock(parts=[MagicMock(text="Dummy response")]), get_function_responses=lambda: [])

        # backup
        real_runners = runners.copy()
        runners["root_agent"] = DummyRunner()
        runners["hair_agent"] = DummyRunner()
        
        response = await process_user_message(session_id, "Hola")
        
        # Restore (though script ends anyway)
        # runners.update(real_runners) 
        
        print(f"Response: {response}")
        
        # 4. Verify State
        final_agent = session_state[session_id]["current_agent"]
        print(f"Final Agent in Session: {final_agent}")
        
        # If it worked, it should have reset to root_agent before running.
        # If it didn't work, it would have stayed hair_agent and run hair_agent.
        assert final_agent == "root_agent"
        print("✓ Session correctly reset to root_agent.")
        
        # Check last_active updated
        new_active = session_state[session_id]["last_active"]
        print(f"New Last Active: {new_active}")
        assert new_active > past_time
        print("✓ Timestamp updated.")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(verify_timeout())
