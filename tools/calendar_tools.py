import logging
from datetime import datetime, date, time
from typing import List, Dict
import json
from tools.db_tools import execute_query, execute_update, check_blocking_rules

logger = logging.getLogger("GoogleSpaAgent.calendar")

# ...

def check_availability(sede_name: str, service_name: str, date_str: str, time_str: str) -> str:
    """
    Checks if a service is available at a specific sede, date, and time.
    Args:
        sede_name: Name of the location (e.g., "Santa Isabel").
        service_name: Name of service (e.g., "Peluquería", "Maquillaje", "Uñas Acrílicas").
        date_str: Date in YYYY-MM-DD format.
        time_str: Time in HH:MM format.
    Returns:
        JSON string with availability status and message.
    """
    # 1. Parse inputs
    try:
        visit_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        visit_time = datetime.strptime(time_str, "%H:%M").time()
    except ValueError:
        return '{"status": "error", "message": "Invalid date or time format. Use YYYY-MM-DD and HH:MM."}'

    # 2. Get Sede ID
    sedes = execute_query("SELECT id FROM sedes WHERE nombre = %s", (sede_name,))
    if not sedes:
        return '{"status": "error", "message": "Sede not found."}'
    sede_id = sedes[0]['id']

    # 3. Resolve Service ID
    services = execute_query("SELECT id FROM servicios WHERE nombre = %s", (service_name,))
    if not services:
        return '{"status": "error", "message": "Service not found."}'
    service_id = services[0]['id']

    # 4. Use BookingValidator
    from services.validator import BookingValidator
    validation = BookingValidator.validate_slot(sede_id, service_id, visit_date, visit_time)
    
    if not validation["valid"]:
        return f'{{"status": "unavailable", "reason": "{validation["message"]}"}}'

    return '{"status": "available", "message": "Slot is open."}'

def check_restriction_and_alternatives(sede_name: str, service_name: str, date_str: str) -> str:
    """
    Checks if a service is restricted on a specific date and sede. 
    If restricted, finds alternative sedes where it is allowed.
    Args:
        sede_name: Name of the location.
        service_name: Name of service.
        date_str: Date in YYYY-MM-DD format.
    """
    try:
        visit_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return '{"status": "error", "message": "Invalid date format. Use YYYY-MM-DD."}'

    # 1. Resolve IDs
    sedes = execute_query("SELECT id, nombre FROM sedes")
    target_sede = next((s for s in sedes if s['nombre'] == sede_name), None)
    if not target_sede:
        return '{"status": "error", "message": "Sede not found."}'
    
    services = execute_query("SELECT id FROM servicios WHERE nombre = %s", (service_name,))
    if not services:
        return '{"status": "error", "message": "Service not found."}'
    service_id = services[0]['id']

    # 2. Validate Requested Combination
    from services.validator import BookingValidator
    validation = BookingValidator.validate_day(target_sede['id'], service_id, visit_date)
    
    if validation["valid"]:
        return '{"status": "available", "message": "Date is open for this service at this location."}'
    
    # 3. Find Alternatives
    alternatives = []
    reason = validation["message"]
    
    for s in sedes:
        if s['id'] == target_sede['id']:
            continue
            
        alt_val = BookingValidator.validate_day(s['id'], service_id, visit_date)
        if alt_val["valid"]:
            alternatives.append({"sede": s['nombre'], "status": "Available"})
        else:
            # We could include why it's not available elsewhere too, but maybe too noisy
            pass
            
    return json.dumps({
        "status": "restricted",
        "reason": reason,
        "alternatives": alternatives
    })

def check_booking_policy(sede_name: str, service_name: str) -> str:
    """
    Checks if a service allows reservations at a specific Sede OR if it is 'Order of Arrival' only.
    You MUST call this BEFORE asking for a date.
    Args:
        sede_name: Name of the location.
        service_name: Name of service.
    """
    # 1. Resolve IDs
    sedes = execute_query("SELECT id FROM sedes WHERE nombre = %s", (sede_name,))
    if not sedes:
        return '{"status": "error", "message": "Sede not found."}'
    sede_id = sedes[0]['id']
    
    services = execute_query("SELECT id FROM servicios WHERE nombre = %s", (service_name,))
    if not services:
        return '{"status": "error", "message": "Service not found."}'
    service_id = services[0]['id']

    # 2. Check Policy
    from services.validator import BookingValidator
    policy_res = BookingValidator.validate_policy(sede_id, service_id)
    
    if policy_res["valid"]:
        return '{"status": "allowed", "message": "Reservations are allowed for this service at this location."}'
    else:
        return json.dumps({
            "status": "blocked",
            "reason": policy_res["message"],
            "policy": policy_res.get("policy", "arrival")
        })

def book_appointment(sede_name: str, service_name: str, date_str: str, time_str: str, client_phone: str, client_name: str) -> str:
    """
    Books an appointment in the database.
    """
    logger.info(f"Attempting to book: {sede_name}, {service_name}, {date_str}, {time_str}, {client_phone}, {client_name}")
    try:
        visit_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        visit_time = datetime.strptime(time_str, "%H:%M").time()
    except ValueError:
        logger.error(f"Invalid date format in book_appointment: {date_str} {time_str}")
        return '{"status": "error", "message": "Invalid date or time format."}'

    # 1. Resolve IDs
    sedes = execute_query("SELECT id FROM sedes WHERE nombre = %s", (sede_name,))
    if not sedes:
        logger.error(f"Sede not found: {sede_name}")
        return '{"status": "error", "message": "Sede not found."}'
    sede_id = sedes[0]['id']

    services = execute_query("SELECT id FROM servicios WHERE nombre = %s", (service_name,))
    if not services:
        logger.error(f"Service not found: {service_name}")
        return '{"status": "error", "message": "Service not found."}'
    service_id = services[0]['id']

    # 2. Re-check Blocking Rules (Safety Check using Validator)
    from services.validator import BookingValidator
    validation = BookingValidator.validate_slot(sede_id, service_id, visit_date, visit_time)
    if not validation["valid"]:
        logger.warning(f"Booking blocked by rule: {validation['message']}")
        return f'{{"status": "error", "message": "Booking blocked: {validation["message"]}"}}'
    
    # 3. Insert Appointment
    try:
        query = """
            INSERT INTO citas (sede_id, servicio_id, cliente_telefono, cliente_nombre, fecha, hora, estado)
            VALUES (%s, %s, %s, %s, %s, %s, 'CONFIRMED')
            RETURNING id
        """
        appt_id = execute_update(query, (sede_id, service_id, client_phone, client_name, visit_date, visit_time))
        logger.info(f"Booking successful. ID: {appt_id}")
        return f'{{"status": "success", "appointment_id": {appt_id}}}'
    except Exception as e:
        logger.error(f"Failed to insert appointment: {e}")
        return f'{{"status": "error", "message": "Failed to book: {str(e)}"}}'

def get_service_price(service_name: str) -> str:
    """Gets the price description for a service."""
    logger.info(f"Getting price for: {service_name}")
    results = execute_query("SELECT precio_base, precio_variable FROM servicios WHERE nombre = %s", (service_name,))
    if not results:
        logger.warning(f"Service price not found for: {service_name}")
        return '{"status": "error", "message": "Service not found."}'
    
    svc = results[0]
    if svc['precio_variable']:
        return f'{{"status": "success", "price": "Desde S/.{svc["precio_base"]}", "note": "Depende del largo/volumen"}}'
    else:
        return f'{{"status": "success", "price": "S/.{svc["precio_base"]}"}}'

def get_user_appointments(phone_number: str = None, customer_name: str = None) -> str:
    """
    Finds active (future) appointments for a user by phone or name.
    Args:
        phone_number: The user's phone number (primary search).
        customer_name: The user's name (secondary search, use if phone not found or requested).
    """
    logger.info(f"Searching appointments for Phone: {phone_number}, Name: {customer_name}")
    
    if not phone_number and not customer_name:
        return '{"status": "error", "message": "Must provide phone number or customer name."}'

    query = """
        SELECT c.id, s.nombre as sede, ser.nombre as servicio, c.fecha, c.hora, c.estado, c.cliente_nombre
        FROM citas c
        JOIN sedes s ON c.sede_id = s.id
        JOIN servicios ser ON c.servicio_id = ser.id
        WHERE c.estado != 'CANCELLED'
        AND c.fecha >= CURRENT_DATE
    """
    params = []
    
    if phone_number:
        query += " AND c.cliente_telefono = %s"
        params.append(phone_number)
    elif customer_name:
        query += " AND c.cliente_nombre ILIKE %s"
        params.append(f"%{customer_name}%")
        
    query += " ORDER BY c.fecha ASC, c.hora ASC"
    
    results = execute_query(query, tuple(params))
    
    if not results:
        return '{"status": "success", "appointments": [], "count": 0, "message": "No active appointments found."}'
        
    # Format for LLM readability
    formatted = []
    for r in results:
        formatted.append(f"ID: {r['id']} | {r['servicio']} at {r['sede']} | Date: {r['fecha']} Time: {r['hora']} | Client: {r['cliente_nombre']}")
        
    return f'{{"status": "success", "appointments": {json.dumps(formatted)}, "count": {len(results)}}}'

def cancel_appointment(appointment_id: int, requester_phone: str) -> str:
    """
    Cancels (soft delete) an appointment if the requester owns it.
    """
    logger.info(f"Request to cancel appointment {appointment_id} by {requester_phone}")
    
    # 1. Fetch Appointment to verify ownership
    existing = execute_query("SELECT cliente_telefono FROM citas WHERE id = %s", (appointment_id,))
    if not existing:
        return '{"status": "error", "message": "Appointment not found."}'
    
    if existing[0]['cliente_telefono'] != requester_phone:
        logger.warning(f"Unauthorized cancel attempt: Appt {appointment_id} (Client: {existing[0]['cliente_telefono']}) vs Requester {requester_phone}")
        return '{"status": "error", "message": "Unauthorized. Phone number does not match appointment record."}'

    # 2. Update Status
    try:
        execute_update("UPDATE citas SET estado = 'CANCELLED', modified_at = CURRENT_TIMESTAMP WHERE id = %s", (appointment_id,))
        return '{"status": "success", "message": "Appointment cancelled successfully."}'
    except Exception as e:
        logger.error(f"Error cancelling appointment: {e}")
        return f'{{"status": "error", "message": "Failed to cancel: {str(e)}"}}'

def update_appointment_status(appointment_id: int, new_status: str, requester_phone: str) -> str:
    """
    Updates the status of an appointment (e.g. 'CONFIRMED').
    """
    logger.info(f"Request to update status appt {appointment_id} to {new_status} by {requester_phone}")
    
    # 1. Verify Ownership
    existing = execute_query("SELECT cliente_telefono FROM citas WHERE id = %s", (appointment_id,))
    if not existing:
        return '{"status": "error", "message": "Appointment not found."}'
    
    if existing[0]['cliente_telefono'] != requester_phone:
        return '{"status": "error", "message": "Unauthorized."}'

    # 2. Update
    try:
        execute_update("UPDATE citas SET estado = %s, modified_at = CURRENT_TIMESTAMP WHERE id = %s", (new_status, appointment_id))
        return f'{{"status": "success", "message": "Status updated to {new_status}."}}'
    except Exception as e:
        return f'{{"status": "error", "message": "Failed to update: {str(e)}"}}'

def modify_appointment(appointment_id: int, requester_phone: str, 
                       new_date: str = None, new_time: str = None, 
                       new_sede: str = None, new_service: str = None,
                       new_client_name: str = None, new_phone: str = None) -> str:
    """
    Modifies an existing appointment. Checks availability if scheduling details change.
    Args:
        appointment_id: ID of the appointment.
        requester_phone: Phone of the user making the request (must match client).
        new_date: Optional new date (YYYY-MM-DD).
        new_time: Optional new time (HH:MM).
        new_sede: Optional new sede name.
        new_service: Optional new service name.
        new_client_name: Optional new client name.
        new_phone: Optional new client phone.
    """
    logger.info(f"Request to modify appt {appointment_id} by {requester_phone}")
    
    # 1. Verify Ownership & Get Current Details
    # We join to get names for easy comparison/availability check input if needed
    query_existing = """
        SELECT c.id, c.cliente_telefono, c.fecha, c.hora, c.sede_id, c.servicio_id,
               s.nombre as sede_nombre, ser.nombre as servicio_nombre
        FROM citas c
        JOIN sedes s ON c.sede_id = s.id
        JOIN servicios ser ON c.servicio_id = ser.id
        WHERE c.id = %s
    """
    existing_list = execute_query(query_existing, (appointment_id,))
    if not existing_list:
        return '{"status": "error", "message": "Appointment not found."}'
    
    appt = existing_list[0]
    
    if appt['cliente_telefono'] != requester_phone:
        return '{"status": "error", "message": "Unauthorized."}'

    # 2. Determine "Proposed" Values (New or Keep Old)
    
    target_date_str = new_date if new_date else str(appt['fecha'])
    target_time_str = new_time if new_time else str(appt['hora'])
    target_sede_name = new_sede if new_sede else appt['sede_nombre']
    target_service_name = new_service if new_service else appt['servicio_nombre']

    # Check validity of input formats first 
    # (check_availability does this, but good to fail fast if we are verifying)
    
    # Check if we need to validate availability
    if new_date or new_time or new_sede or new_service:
        # Check Availability for target slot
        # Note: If checking exact same slot (e.g. just changing service), existing logic might flag 'Time slot already booked'
        # if the count > 0. Since we exist, count is > 0.
        # We'll see if this is an issue. If so, we can handle the specific error.
        
        avail_resp = check_availability(target_sede_name, target_service_name, target_date_str, target_time_str)
        import json
        avail_json = json.loads(avail_resp)
        
        if avail_json['status'] != 'available':
            # Strict mode: If blocked/conflict/full, we fail.
            return f'{{"status": "error", "message": "Modification blocked: {avail_json.get("reason", "Slot unavailable")}"}}'

    # 3. Apply Updates
    updates = []
    params = []
    
    if new_date:
        updates.append("fecha = %s")
        params.append(new_date)
    if new_time:
        updates.append("hora = %s")
        params.append(new_time)
        
    if new_sede:
        s_rows = execute_query("SELECT id FROM sedes WHERE nombre = %s", (new_sede,))
        if not s_rows: return '{"status": "error", "message": "Invalid Sede."}'
        updates.append("sede_id = %s")
        params.append(s_rows[0]['id'])
        
    if new_service:
        srv_rows = execute_query("SELECT id FROM servicios WHERE nombre = %s", (new_service,))
        if not srv_rows: return '{"status": "error", "message": "Invalid Service."}'
        updates.append("servicio_id = %s")
        params.append(srv_rows[0]['id'])
        
    if new_client_name:
        updates.append("cliente_nombre = %s")
        params.append(new_client_name)
        
    if new_phone:
        updates.append("cliente_telefono = %s")
        params.append(new_phone)
        
    if not updates:
        return '{"status": "success", "message": "No changes requested."}'
        
    query_update = f"UPDATE citas SET {', '.join(updates)}, modified_at = CURRENT_TIMESTAMP WHERE id = %s"
    params.append(appointment_id)
    
    try:
        execute_update(query_update, tuple(params))
        return '{"status": "success", "message": "Appointment modified successfully."}'
    except Exception as e:
        logger.error(f"Modify failed: {e}")
        return f'{{"status": "error", "message": "Failed to modify: {str(e)}"}}'
