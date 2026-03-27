from utils.shared_state import session_state
import logging

logger = logging.getLogger("GoogleSpaAgent.PaymentTools")

def set_deposit_expectation(phone_number: str, amount: float) -> str:
    """
    Sets the expected deposit amount for the user's upcoming payment.
    Args:
        phone_number: The user's phone number (session ID).
        amount: The expected amount (e.g., 10.0 or 40.0).
    """
    logger.info(f"Setting expected deposit for {phone_number} to S/. {amount}")
    
    if phone_number not in session_state:
        session_state[phone_number] = {}
        
    session_state[phone_number]["expected_deposit"] = amount
    
    return f'{{"status": "success", "message": "Expected deposit set to S/. {amount}"}}'
