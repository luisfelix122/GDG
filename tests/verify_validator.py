import sys
import os
import json
import logging
from datetime import date, time, datetime, timedelta

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.calendar_tools import check_availability, book_appointment
from tools.db_tools import execute_update, execute_query

logging.basicConfig(level=logging.INFO)

def setup_db_schema():
    print("--- Applying Schema Updates (Safe) ---")
    try:
        # 1. Update Servicios Category
        try:
            execute_update("ALTER TABLE servicios ADD COLUMN categoria VARCHAR(50) DEFAULT 'GENERAL'")
            print("Added categoria to servicios.")
        except Exception as e:
            print(f"Skipping categoria add (exists?): {e}")

        # 1b. Fix Reglas Bloqueo (Legacy cleanup)
        try:
             # Try to add categoria_bloqueada if missing
             execute_update("ALTER TABLE reglas_bloqueo ADD COLUMN categoria_bloqueada VARCHAR(50)")
             print("Added categoria_bloqueada to reglas_bloqueo.")
        except Exception:
             pass 
             
        # 2. Add Sede Servicios
        execute_update("""
            CREATE TABLE IF NOT EXISTS sede_servicios (
                id SERIAL PRIMARY KEY,
                sede_id INT REFERENCES sedes(id),
                servicio_id INT REFERENCES servicios(id),
                permite_reserva BOOLEAN DEFAULT TRUE,
                capacidad_simultanea INT DEFAULT 1,
                UNIQUE(sede_id, servicio_id)
            )
        """)
        
        # 3. Add Horarios
        execute_update("""
            CREATE TABLE IF NOT EXISTS horarios_sede (
                id SERIAL PRIMARY KEY,
                sede_id INT REFERENCES sedes(id),
                dia_semana INT NOT NULL, 
                apertura TIME NOT NULL,
                cierre TIME NOT NULL,
                UNIQUE(sede_id, dia_semana)
            )
        """)
        print("Schema tables ensured.")
    except Exception as e:
        print(f"Schema Setup Error: {e}")

def setup_test_data():
    print("\n--- Setting up Test Data ---")
    
    # 1. Ensure Sede 'TestSede'
    execute_update("INSERT INTO sedes (nombre, admite_reservas) VALUES (%s, %s) ON CONFLICT DO NOTHING", ('TestSede', True))
    sede_id = execute_query("SELECT id FROM sedes WHERE nombre='TestSede'")[0]['id']
    
    # 2. Ensure Services
    execute_update("INSERT INTO servicios (nombre, precio_base, duracion_min, categoria) VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING", ('TestMakeup', 50, 60, 'MAQUILLAJE'))
    execute_update("INSERT INTO servicios (nombre, precio_base, duracion_min, categoria) VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING", ('TestNails', 30, 60, 'UÑAS'))
    
    mk_id = execute_query("SELECT id FROM servicios WHERE nombre='TestMakeup'")[0]['id']
    nl_id = execute_query("SELECT id FROM servicios WHERE nombre='TestNails'")[0]['id']
    
    # 3. Link Sede-Services
    execute_update("INSERT INTO sede_servicios (sede_id, servicio_id, capacidad_simultanea) VALUES (%s, %s, 1) ON CONFLICT (sede_id, servicio_id) DO UPDATE SET capacidad_simultanea=1", (sede_id, mk_id))
    execute_update("INSERT INTO sede_servicios (sede_id, servicio_id, capacidad_simultanea) VALUES (%s, %s, 2) ON CONFLICT (sede_id, servicio_id) DO UPDATE SET capacidad_simultanea=2", (sede_id, nl_id))
    
    # 4. Set Horarios (0=Sun to 6=Sat? Logic says 0=Sun/1=Mon in UserReq. Python weekday() is 0=Mon. 
    # Validator code maps: (date.weekday() + 1) % 7. 
    # So Monday(0) -> 1. Tuesday(1) -> 2. ... Sunday(6) -> 0.
    # We will invoke validation on a valid day.
    # Let's handle 'Tomorrow' which is safe? No, let's fix a day.
    # Let's say we test on a MONDAY (db=1).
    execute_update("INSERT INTO horarios_sede (sede_id, dia_semana, apertura, cierre) VALUES (%s, 1, '09:00', '18:00') ON CONFLICT (sede_id, dia_semana) DO UPDATE SET apertura='09:00', cierre='18:00'", (sede_id,))
    
    # 5. Clear Citas
    execute_update("DELETE FROM citas WHERE sede_id=%s", (sede_id,))
    
    return sede_id, mk_id, nl_id

def verify_rules(sede_id, mk_id, nl_id):
    print("\n--- Verifying Validator Rules ---")
    
    # helper: find next Monday
    today = date.today()
    days_ahead = (0 - today.weekday() + 7) % 7 # Next Mon
    if days_ahead == 0: days_ahead += 7
    test_date = (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
    print(f"Testing Date (Monday): {test_date}")
    
    # 1. Hours Check (Closed at 8am? Open 9-18)
    print("1. Testing Closed Hours (08:00)...")
    res = check_availability('TestSede', 'TestMakeup', test_date, "08:00")
    print(res)
    assert "horario de atención" in res or "unavailable" in res
    print("✓ Closed detected.")

    # 2. Valid Booking (10:00)
    print("2. Testing Open Hours (10:00)...")
    res = check_availability('TestSede', 'TestMakeup', test_date, "10:00")
    print(res)
    assert "available" in res
    print("✓ Open detected.")
    
    # 3. Conflict Check (Makeup vs Nails)
    # Book Makeup at 10:00
    print("3. Booking Makeup at 10:00...")
    book_resp = book_appointment('TestSede', 'TestMakeup', test_date, "10:00", "123", "User A")
    print(book_resp)
    assert "success" in book_resp
    
    # Try Availability for Nails at 10:00 (Should be Conflict)
    print("-> Checking Nails at 10:00 (Conflict expected)...")
    res = check_availability('TestSede', 'TestNails', test_date, "10:00")
    print(res)
    assert "Conflicto" in res or "No podemos agendar" in res or "unavailable" in res # My validator msg: "No podemos agendar ... y ... a la misma hora"
    print("✓ Conflict detected.")

    # 4. Capacity Check
    # Nails has capacity 2.
    # Book Nails at 12:00 (1/2) -> OK
    print("4. Testing Capacity (Nails Cap=2)...")
    res1 = book_appointment('TestSede', 'TestNails', test_date, "12:00", "123", "User B")
    print(f"Book 1: {res1}")
    
    # Check Avail -> OK
    res_chk = check_availability('TestSede', 'TestNails', test_date, "12:00")
    print(f"Check 1: {res_chk}")
    assert "available" in res_chk
    
    # Book Nails at 12:00 (2/2) -> OK
    res2 = book_appointment('TestSede', 'TestNails', test_date, "12:00", "456", "User C")
    print(f"Book 2: {res2}")
    
    # Check Avail -> Full
    res_chk2 = check_availability('TestSede', 'TestNails', test_date, "12:00")
    print(f"Check 2: {res_chk2}")
    assert "Cupo lleno" in res_chk2 or "No hay disponibilidad" in res_chk2
    print("✓ Capacity Limit detected.")

if __name__ == "__main__":
    setup_db_schema()
    try:
        sid, mid, nid = setup_test_data()
        verify_rules(sid, mid, nid)
        print("\nAll Validator tests passed.")
    except Exception as e:
        print(f"Test Failed: {e}")
        import traceback
        traceback.print_exc()
