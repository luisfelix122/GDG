from typing import Dict, Any

# Global in-memory session state
# Format: session_id (phone) -> { "current_agent": str, "last_active": datetime, "expected_deposit": float }
session_state: Dict[str, Dict[str, Any]] = {}
