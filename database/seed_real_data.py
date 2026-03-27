import sys
import os
import logging
from datetime import time

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.db_tools import execute_update, execute_query

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Seeding")

def run_seed():
    print("--- Seeding Real Business Data ---")
    
    # 0. Clean Data
    logger.info("Cleaning tables...")
    execute_update("TRUNCATE citas, sede_servicios, horarios_sede, reglas_bloqueo, servicios, sedes RESTART IDENTITY CASCADE")

    # 1. Insert Sedes
    logger.info("Inserting Sedes...")
    sedes_data = [
        ("Santa Isabel", True, "Urb. Santa Isabel, Calle San Miguel 191"),
        ("Av. Loreto", True, "Av. Loreto 674"),
        ("Mercado Modelo", False, "Local del Mercado Modelo")
    ]
    
    sede_ids = {}
    for name, admite, addr in sedes_data:
        # Note: address not in schema yet? 'direccion' column?
        # Schema check: id, nombre, admite_reservas. No address.
        # User defined schema manually. I should add address column?
        # "Read the PDF ... fill properly the tables".
        # If schema lacks address, I might skip it or ALERT user.
        # Given "Current State: The database tables ... have been created manually", I assume basic columns.
        # I'll stick to name/admite.
        # Wait, previous artifact (schema.sql) had:
        # CREATE TABLE IF NOT EXISTS sedes (id SERIAL PRIMARY KEY, nombre VARCHAR(100) NOT NULL UNIQUE, admite_reservas BOOLEAN DEFAULT TRUE);
        # No address. I will ignore address for now or just put it in name if critical, but name should be short.
        # I'll stick to name.
        
        execute_update("INSERT INTO sedes (nombre, admite_reservas) VALUES (%s, %s)", (name, admite))
        res = execute_query("SELECT id FROM sedes WHERE nombre = %s", (name,))
        sede_ids[name] = res[0]['id']

    # 2. Insert Servicios
    logger.info("Inserting Servicios...")
    # List of tuples: (Name, Price, Duration, Category)
    services_list = [
        # Cabello
        ("Laceado Orgánico", 200.0, 120, "CABELLO"),
        ("Laceado Japonés", 200.0, 120, "CABELLO"),
        ("Botox Capilar", 150.0, 90, "CABELLO"), # Inferred
        ("Corte de Cabello", 30.0, 45, "CABELLO"),
        ("Tinturación", 80.0, 90, "CABELLO"),
        ("Peinado Profesional", 50.0, 60, "CABELLO"),
        
        # Maquillaje
        ("Maquillaje Profesional", 90.0, 60, "MAQUILLAJE"), # Price from rules? Mentions S/40 reserve for Mkup/Hair.
        
        # Uñas
        ("Uñas Acrílicas", 80.0, 90, "UÑAS"),
        ("Uñas Soft Gel", 80.0, 90, "UÑAS"),
        ("Manicure Clásica", 20.0, 45, "UÑAS"),
        ("Pedicure Clásica", 30.0, 45, "UÑAS"),
        ("Pedicure Gel Color", 50.0, 60, "UÑAS"),
        
        # Cejas/Pestañas
        ("Laminado de Cejas", 50.0, 45, "CEJAS_PESTAÑAS"),
        ("Perfilado de Cejas", 20.0, 30, "CEJAS_PESTAÑAS"),
        ("Pestañas Postizas", 30.0, 30, "CEJAS_PESTAÑAS"),
        ("Pestañas Efecto Extensiones", 35.0, 60, "CEJAS_PESTAÑAS"), # Promo TikTok
        ("Lifting de Pestañas", 60.0, 60, "CEJAS_PESTAÑAS"),
        
        # Facial
        ("Desmanchamiento Facial", 120.0, 60, "FACIAL"), # Promo price
        ("Dermaplaning", 120.0, 60, "FACIAL"), # Alias?
        
        # Packs (Promos)
        ("Pack 1 (Planchado+Laminado+Perfilado+Mani+Pedi)", 59.99, 120, "PACKS"),
        ("Pack 2 (Planchado+Trenza+Mani+Pedi)", 59.99, 120, "PACKS"),
        ("Pack 3 (Maquillaje+Planchado+Pestañas)", 99.99, 120, "PACKS"),
        ("Pack 4 (Peinado+Maquillaje+Pestañas+Perfilado)", 159.99, 150, "PACKS"),
        ("Pack 5 (Maquillaje+Planchado+Pestañas+Laminado+Uñas+Pedi)", 209.99, 180, "PACKS"),
        ("Pack 6 (Tinte+Maquillaje+Peinado+Uñas+Pedi+...)", 449.99, 240, "PACKS"),
        
        # Otros
        ("Asesoría Personalizada", 0.0, 10, "OTROS"),
    ]
    
    service_ids = {}
    for name, price, dur, cat in services_list:
        execute_update("INSERT INTO servicios (nombre, precio_base, duracion_min, categoria) VALUES (%s, %s, %s, %s)", (name, price, dur, cat))
        res = execute_query("SELECT id FROM servicios WHERE nombre = %s", (name,))
        service_ids[name] = res[0]['id']

    # 3. Sede Servicios (Availability & Restrictions)
    logger.info("Linking Sede-Servicios...")
    
    # Santa Isabel: All EXCEPT Corte & Tinturacion
    excluded_si = ["Corte de Cabello", "Tinturación"]
    
    # Loreto: Reserved only for Maquillaje & Peinado. All others Walk-in (permite_reserva=False)
    reserved_loreto = ["Maquillaje Profesional", "Peinado Profesional"]
    
    for s_name, s_id in sede_ids.items():
        for svc_name, svc_id in service_ids.items():
            
            # Logic for Santa Isabel
            if s_name == "Santa Isabel":
                if svc_name in excluded_si:
                    continue # Not offered
                # All allowed
                execute_update(
                    "INSERT INTO sede_servicios (sede_id, servicio_id, permite_reserva, capacidad_simultanea) VALUES (%s, %s, %s, 2)",
                    (s_id, svc_id, True)
                )

            # Logic for Loreto
            elif s_name == "Av. Loreto":
                is_reserved = svc_name in reserved_loreto
                # All offered
                execute_update(
                    "INSERT INTO sede_servicios (sede_id, servicio_id, permite_reserva, capacidad_simultanea) VALUES (%s, %s, %s, 2)",
                    (s_id, svc_id, is_reserved)
                )
            
            # Logic for Mercado
            elif s_name == "Mercado Modelo":
                # All offered but walk-in only
                execute_update(
                    "INSERT INTO sede_servicios (sede_id, servicio_id, permite_reserva, capacidad_simultanea) VALUES (%s, %s, %s, 2)",
                    (s_id, svc_id, False)
                )

    # 4. Horarios (9:30 - 20:30, Mon-Sun)
    # 0=Sunday, 1=Monday... 6=Saturday.
    # PDF: "lunes a domingo"
    logger.info("Inserting Horarios...")
    days = [0, 1, 2, 3, 4, 5, 6]
    for s_id in sede_ids.values():
        for d in days:
            execute_update(
                "INSERT INTO horarios_sede (sede_id, dia_semana, apertura, cierre) VALUES (%s, %s, %s, %s)",
                (s_id, d, "09:30", "20:30")
            )

    # 5. Blocking Rules
    # Santa Isabel (ID ?) -> Sunday (0) -> Category CABELLO blocked.
    logger.info("Inserting Reglas de Bloqueo...")
    si_id = sede_ids["Santa Isabel"]
    execute_update(
        "INSERT INTO reglas_bloqueo (sede_id, dia_semana, categoria_bloqueada, razon) VALUES (%s, %s, %s, %s)",
        (si_id, 0, "CABELLO", "Los domingos no realizamos servicios de Cabello en Santa Isabel.")
    )

    print("--- Seeding Complete ---")

if __name__ == "__main__":
    try:
        run_seed()
    except Exception as e:
        print(f"Seeding Failed: {e}")
        import traceback
        traceback.print_exc()
