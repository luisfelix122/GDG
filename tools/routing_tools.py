
def transfer_to_hair_specialist(user_query: str) -> str:
    """Transfers the conversation to the Hair Service Specialist for queries about cuts, dyes, etc."""
    return "TRANSFER: HAIR_AGENT"

def transfer_to_aesthetic_specialist(user_query: str) -> str:
    """Transfers the conversation to the Aesthetic Specialist for makeup, nails, manicure, pedicure."""
    return "TRANSFER: AESTHETIC_AGENT"

def transfer_to_promo_specialist(user_query: str) -> str:
    """Transfers the conversation to the Promotions Specialist for special offers."""
    return "TRANSFER: PROMO_AGENT"

def transfer_to_receptionist(user_query: str) -> str:
    """
    Transfers the conversation back to the main Receptionist (Root Agent).
    Use this if the user wants to return to the main menu, asks a general question out of scope, 
    or if you cannot help them with their specific request and they need general routing.
    """
    return "TRANSFER: ROOT_AGENT"
