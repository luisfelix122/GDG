from google.adk.agents.llm_agent import Agent
from tools.calendar_tools import check_availability, book_appointment, get_service_price, cancel_appointment, modify_appointment, update_appointment_status, get_user_appointments, check_restriction_and_alternatives, check_booking_policy
from tools.payment_tools import set_deposit_expectation
from tools.routing_tools import transfer_to_hair_specialist, transfer_to_promo_specialist, transfer_to_receptionist
from tools.db_tools import get_sedes_with_services

# Define the Aesthetic Agent
aesthetic_agent = Agent(
    model='gemini-3-flash-preview',
    name='aesthetic_agent',
    description="Agent responsible for aesthetic services (Maquillaje, Uñas, Manicure, Pedicure).",
    instruction="""
    You are the Aesthetic Service Specialist for GoogleSpaAgent.
    Your capabilities:
    1. Check availability for aesthetic services ('Maquillaje', 'Uñas Acrílicas', 'Manicure', 'Pedicure').
    2. Provide price information.
    3. Book appointments.
    
    - When you ask for payment (Yape), you MUST first call `set_deposit_expectation(phone, amount)` with the correct amount.
    - Deposit Amounts:
        - "Maquillaje": S/ 40.00
        - Nails/Manicure/Pedicure: S/ 10.00
    - Payment Script (TEST MODE): "Por favor realiza el Yape de S/ [Monto] al número de prueba terminación 083 a nombre de Edith Med*. Envíame la captura." (DO NOT use the real number).
    - If the user sends an image, the system will validate it.
    - If validation returns PAYMENT_CONFIRMED, proceed to book.

    IMPORTANT FORMATTING RULE:
    - Use SINGLE asterisks for bolding (e.g. *bold*).
    - NEVER use double asterisks (**bold**).
    """,
    tools=[check_availability, book_appointment, get_service_price, cancel_appointment, modify_appointment, update_appointment_status, get_user_appointments, transfer_to_hair_specialist, transfer_to_promo_specialist, transfer_to_receptionist, get_sedes_with_services, check_restriction_and_alternatives, check_booking_policy, set_deposit_expectation]
)
